//! Cửa sổ, tab và vòng lặp sự kiện.
//!
//! Hai loại WebView, tách biệt hoàn toàn:
//! - **giao diện** (`ui/`): phủ cả cửa sổ, chỉ nạp file đóng sẵn trong Kii, có kênh gửi lệnh về Rust;
//! - **trang web**: mỗi tab một WebView nằm đè lên vùng nội dung, KHÔNG có kênh nào gọi vào Kii.
//!
//! Mọi hàm gọi lại của WebView2 chỉ gửi `Ev` vào hàng đợi, không bao giờ đụng trực tiếp vào `App`.
use crate::{auth::{self, Fail, Google, Session}, ext, feed, import, net, store::{self, Account, Data, Page}, sync};
use interprocess::local_socket::{prelude::*, GenericNamespaced, ListenerOptions, Stream};
use serde::Deserialize;
use serde_json::json;
use std::{
    result::Result, cell::{Cell, RefCell}, collections::VecDeque, io::{BufRead, BufReader, Write}, rc::Rc, thread,
    time::{Duration, Instant},
};
use tao::{
    dpi::{LogicalPosition, LogicalSize},
    event::{Event, StartCause, WindowEvent},
    event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy},
    platform::windows::IconExtWindows,
    window::{Fullscreen, Icon, Window, WindowBuilder},
};
use webview2_com::{Microsoft::Web::WebView2::Win32::*, *};
use windows::{
    core::{w, Interface, HSTRING, PCWSTR, PWSTR},
    Win32::UI::{
        Input::KeyboardAndMouse::{GetKeyState, VK_CONTROL, VK_MENU, VK_SHIFT},
        Shell::ShellExecuteW,
        WindowsAndMessaging::SW_SHOWNORMAL,
    },
};
use wry::{
    http::{header::CONTENT_TYPE, Response},
    MemoryUsageLevel, NewWindowResponse, Rect, WebContext, WebView, WebViewBuilder, WebViewBuilderExtWindows,
    WebViewExtWindows,
};

/// SmartScreen GIỮ BẬT (wry mặc định tắt): đây là trình duyệt, cần cảnh báo trang lừa đảo.
const BROWSER_ARGS: &str = "--disable-features=msWebOOUI,msPdfOOUI";
const UI: &str = "http://kii.localhost/";

enum Ev {
    Cmd(Cmd),
    Changed(u32),
    Loading(u32, bool),
    Loaded(u32),
    OpenTab(String, bool),
    PopupBlocked(String),
    Key(u32, bool, bool),
    FullScreen(u32),
    Crashed(u32, bool),
    Close(u32),
    Background(String, String),
    News(Vec<feed::News>),
    Imported(import::Found),
    SignedIn(Box<Result<(Session, Account), Fail>>),
    Synced(u64, Box<Session>, Box<Result<sync::Done, Fail>>),
    ExtReady(Result<ext::Info, String>),
    ExtAdded(Result<(String, String), String>),
    ExtChanged(Result<(), String>),
    Exts(Vec<(String, bool)>),
}

#[derive(Deserialize, Debug)]
#[serde(tag = "cmd", rename_all = "snake_case")]
enum Cmd {
    Ready,
    /// Vùng dành cho trang web, tính bằng pixel logic trong cửa sổ.
    Layout { x: f64, y: f64, w: f64, h: f64 },
    Go { text: String },
    Open { url: String, #[serde(default)] new: bool },
    NewTab { #[serde(default)] private: bool },
    Select { id: u32 },
    CloseTab { id: u32 },
    CloseOthers { id: u32 },
    Duplicate { id: u32 },
    Move { id: u32, to: usize },
    Pin { id: u32 },
    Reopen,
    Back,
    Forward,
    Reload,
    Stop,
    Home,
    Find,
    Print,
    Translate,
    Downloads,
    DevTools,
    Zoom { by: f64 },
    FocusPage,
    Favorite,
    RemoveFavorite { url: String },
    RemoveHistory { url: String },
    ClearData,
    AddLink { title: String, url: String },
    RemoveLink { url: String },
    Set { key: String, value: serde_json::Value },
    Suggest { q: String },
    Import,
    ImportLater,
    DefaultBrowser,
    News,
    SignIn,
    SignOut,
    SyncNow,
    SendTab { to: String },
    ExtList,
    ExtGet { link: String },
    ExtInstall { id: String },
    ExtCancel { id: String },
    ExtToggle { id: String, on: bool },
    ExtRemove { id: String },
    ExtOpen { id: String, options: bool },
}

struct Tab {
    id: u32,
    url: String,
    title: String,
    icon: String,
    private: bool,
    pinned: bool,
    loading: bool,
    back: bool,
    forward: bool,
    crashed: bool,
    zoom: f64,
    used: Instant,
    /// None = trang chủ hoặc tab đang ngủ.
    view: Option<WebView>,
}

struct App {
    window: Window,
    ui: WebView,
    proxy: EventLoopProxy<Ev>,
    data: Data,
    tabs: Vec<Tab>,
    active: u32,
    next_id: u32,
    closed: Vec<(String, String)>,
    area: (f64, f64, f64, f64),
    fullscreen: bool,
    ads: Rc<Cell<bool>>,
    dirty: bool,
    sources: Vec<String>,
    background: Option<(String, String)>,
    session: Option<Session>,
    signing_in: bool,
    syncing: bool,
    /// Tăng mỗi khi dữ liệu đồng bộ đổi; kết quả đồng bộ tính trên bản cũ sẽ không ghi đè thay đổi mới.
    rev: u64,
    sync_at: Instant,
    sync_error: String,
    outbox: Vec<serde_json::Value>,
    devices: Vec<sync::Device>,
    exts: Vec<ext::Info>,
    ext_pending: Option<ext::Info>,
    ext_busy: bool,
    ext_error: String,
    /// WebView ẩn để quản lý tiện ích khi chưa mở trang nào.
    helper: Option<WebView>,
}

fn socket_name() -> String {
    format!("kii-rust-{}", std::env::var("USERNAME").unwrap_or_default())
}

/// Kii đã mở sẵn -> chuyển địa chỉ sang cửa sổ đó rồi thoát.
fn hand_over(urls: &[String]) -> bool {
    let Ok(name) = socket_name().to_ns_name::<GenericNamespaced>() else { return false };
    let Ok(mut s) = Stream::connect(name) else { return false };
    s.write_all(format!("{}\n", urls.join("\t")).as_bytes()).is_ok()
}

fn listen(proxy: EventLoopProxy<Ev>) {
    let Ok(name) = socket_name().to_ns_name::<GenericNamespaced>() else { return };
    let Ok(l) = ListenerOptions::new().name(name).create_sync() else { return };
    thread::spawn(move || {
        for c in l.incoming().flatten() {
            let mut line = String::new();
            if BufReader::new(c).read_line(&mut line).is_err() {
                continue;
            }
            let urls: Vec<&str> = line.trim().split('\t').filter(|u| net::is_web(u)).collect();
            if urls.is_empty() {
                let _ = proxy.send_event(Ev::OpenTab(String::new(), false));
            }
            for u in urls {
                let _ = proxy.send_event(Ev::OpenTab(u.into(), false));
            }
        }
    });
}

fn asset(path: &str) -> Response<std::borrow::Cow<'static, [u8]>> {
    let (mime, body): (&str, &'static [u8]) = match path {
        "/" | "/index.html" => ("text/html; charset=utf-8", include_bytes!("../ui/index.html")),
        "/app.js" => ("text/javascript; charset=utf-8", include_bytes!("../ui/app.js")),
        "/style.css" => ("text/css; charset=utf-8", include_bytes!("../ui/style.css")),
        "/icon.svg" => ("image/svg+xml", include_bytes!("../../assets/icon/app_icon_source.svg")),
        _ => ("text/plain", b""),
    };
    let mut r = Response::new(body.into());
    if let Ok(v) = mime.parse() {
        r.headers_mut().insert(CONTENT_TYPE, v);
    }
    r
}

fn fatal(msg: &str) -> ! {
    // Hộp thoại hệ thống, không cần WebView2.
    #[link(name = "user32")]
    extern "system" {
        fn MessageBoxW(h: isize, t: *const u16, c: *const u16, f: u32) -> i32;
    }
    let (t, c) = (HSTRING::from(msg), HSTRING::from("Kii"));
    unsafe { MessageBoxW(0, t.as_ptr(), c.as_ptr(), 0x10) };
    std::process::exit(1)
}

pub fn run() {
    let urls: Vec<String> = std::env::args().skip(1).filter_map(|a| {
        if net::is_web(&a) {
            return Some(a);
        }
        // Mở file .html từ Explorer.
        let p = std::path::Path::new(&a);
        (!a.starts_with('-') && p.is_file()).then(|| url::Url::from_file_path(p.canonicalize().ok()?).ok().map(Into::into))?
    }).collect();
    if hand_over(&urls) {
        return;
    }
    let event_loop = EventLoopBuilder::<Ev>::with_user_event().build();
    let proxy = event_loop.create_proxy();
    listen(proxy.clone());
    let data = Data::load();

    let window = WindowBuilder::new()
        .with_title("Kii")
        .with_inner_size(LogicalSize::new(1280.0, 820.0))
        .with_min_inner_size(LogicalSize::new(520.0, 400.0))
        .with_maximized(true)
        .with_window_icon(Icon::from_resource(1, None).ok())
        .build(&event_loop)
        .unwrap_or_else(|e| fatal(&format!("Không tạo được cửa sổ: {e}")));

    let mut ctx = WebContext::new(Some(crate::store::dir().join("WebView2")));
    let p = proxy.clone();
    let ui = WebViewBuilder::new_with_web_context(&mut ctx)
        .with_bounds(full(&window))
        .with_custom_protocol("kii".into(), |_, req| asset(req.uri().path()))
        .with_url("kii://localhost/")
        .with_navigation_handler(|u| u.starts_with(UI) || u.starts_with("kii://localhost"))
        .with_new_window_req_handler(|_, _| NewWindowResponse::Deny)
        .with_ipc_handler(move |r| {
            if r.uri().to_string().starts_with(UI) {
                match serde_json::from_str::<Cmd>(r.body()) {
                    Ok(c) => drop(p.send_event(Ev::Cmd(c))),
                    Err(e) => eprintln!("lệnh lạ: {e}"),
                }
            }
        })
        .with_additional_browser_args(BROWSER_ARGS)
        // Hồ sơ riêng: tiện ích người dùng cài không chạy được trong giao diện của Kii.
        .with_profile_name("giao-dien")
        .with_browser_extensions_enabled(true)
        .with_browser_accelerator_keys(false)
        .with_default_context_menus(false)
        .with_devtools(false)
        .build_as_child(&window)
        .unwrap_or_else(|e| fatal(&format!(
            "Không khởi động được Microsoft Edge WebView2.\n\nHãy cài WebView2 Runtime từ trang của Microsoft \
             (hoặc cài lại Kii bằng bộ cài) rồi mở lại.\n\nChi tiết: {e}")));
    let _ = hook_keys(&ui, &proxy);

    let sources = if data.import_offered { vec![] } else { import::sources() };
    let ads = Rc::new(Cell::new(data.block_ads));
    let mut app = App {
        window, ui, proxy: proxy.clone(), tabs: vec![], active: 0, next_id: 1, closed: vec![],
        area: (0.0, 0.0, 0.0, 0.0), fullscreen: false, ads, dirty: false, sources, background: None, session: None, signing_in: false, syncing: false,
        rev: 0, sync_at: Instant::now() + Duration::from_secs(3), sync_error: String::new(), outbox: vec![], devices: vec![],
        exts: vec![], ext_pending: None, ext_busy: false, ext_error: String::new(), helper: None, data,
    };
    app.resume_session();
    app.restore();
    for u in urls {
        app.new_tab(&u, false, true);
    }
    thread::spawn({
        let p = proxy.clone();
        move || {
            if let Some((u, c)) = feed::bing() {
                let _ = p.send_event(Ev::Background(u, c));
            }
        }
    });

    event_loop.run(move |ev, _, flow| {
        let _keep = &ctx;
        match ev {
            Event::NewEvents(StartCause::Init) | Event::NewEvents(StartCause::ResumeTimeReached { .. }) => {
                app.tick();
                *flow = ControlFlow::WaitUntil(Instant::now() + Duration::from_secs(5));
            }
            Event::UserEvent(e) => app.handle(e),
            Event::WindowEvent { event, .. } => match event {
                WindowEvent::CloseRequested => {
                    app.save();
                    *flow = ControlFlow::Exit;
                }
                WindowEvent::Resized(_) | WindowEvent::ScaleFactorChanged { .. } => {
                    let _ = app.ui.set_bounds(full(&app.window));
                    app.place();
                }
                WindowEvent::Focused(true) => app.focus_page(),
                _ => {}
            },
            _ => {}
        }
    });
}

fn full(w: &Window) -> Rect {
    Rect { position: LogicalPosition::new(0.0, 0.0).into(), size: w.inner_size().into() }
}

/// Phím tắt: WebView2 giữ bàn phím nên phải bắt tại đây, cho cả giao diện lẫn trang web.
fn hook_keys(v: &WebView, proxy: &EventLoopProxy<Ev>) -> windows::core::Result<()> {
    let p = proxy.clone();
    let mut tok = Default::default();
    unsafe {
        v.controller().add_AcceleratorKeyPressed(&AcceleratorKeyPressedEventHandler::create(Box::new(move |_, a| {
            let Some(a) = a else { return Ok(()) };
            let (mut kind, mut vk) = (Default::default(), 0u32);
            a.KeyEventKind(&mut kind)?;
            a.VirtualKey(&mut vk)?;
            if kind != COREWEBVIEW2_KEY_EVENT_KIND_KEY_DOWN && kind != COREWEBVIEW2_KEY_EVENT_KIND_SYSTEM_KEY_DOWN {
                return Ok(());
            }
            let down = |k: windows::Win32::UI::Input::KeyboardAndMouse::VIRTUAL_KEY| GetKeyState(k.0 as i32) < 0;
            let (ctrl, shift, alt) = (down(VK_CONTROL), down(VK_SHIFT), down(VK_MENU));
            let c = char::from_u32(vk).unwrap_or(' ');
            let ours = (ctrl && !alt && (matches!(c, 'T' | 'W' | 'L' | 'D' | 'H' | 'B' | 'N' | '1'..='9') || vk == 9))
                || (ctrl && shift && !alt && matches!(c, 'T' | 'N' | 'O' | 'B'))
                || (alt && !ctrl && matches!(c, 'D' | 'F'))
                || (alt && vk == 0x24);
            if ours {
                a.SetHandled(true)?;
                let _ = p.send_event(Ev::Key(vk | if alt { 0x1000 } else { 0 }, ctrl, shift));
            }
            Ok(())
        })), &mut tok)
    }
}

fn read(f: impl FnOnce(*mut PWSTR) -> windows::core::Result<()>) -> String {
    let mut s = PWSTR::null();
    if f(&mut s).is_ok() && !s.is_null() { take_pwstr(s) } else { String::new() }
}

impl App {
    fn restore(&mut self) {
        let (tabs, pinned, active) = (std::mem::take(&mut self.data.tabs), self.data.pinned.clone(), self.data.active);
        for (i, t) in tabs.into_iter().enumerate() {
            let url = if net::is_web(&t.url) { t.url } else { String::new() };
            let id = self.add(&url, &t.title, false);
            if let Some(t) = self.tab(id) {
                t.pinned = pinned.contains(&i);
            }
            if i == active {
                self.active = id;
            }
        }
        if self.tabs.is_empty() {
            self.active = self.add("", "", false);
        } else if !self.tabs.iter().any(|t| t.id == self.active) {
            self.active = self.tabs[0].id;
        }
    }

    fn tab(&mut self, id: u32) -> Option<&mut Tab> {
        self.tabs.iter_mut().find(|t| t.id == id)
    }
    fn cur(&mut self) -> Option<&mut Tab> {
        self.tab(self.active)
    }
    fn core(&mut self) -> Option<ICoreWebView2> {
        self.cur()?.view.as_ref().map(|v| v.webview())
    }

    fn add(&mut self, url: &str, title: &str, private: bool) -> u32 {
        let id = self.next_id;
        self.next_id += 1;
        let t = Tab {
            id, url: url.into(), title: title.into(), icon: String::new(), private, pinned: false, loading: false,
            back: false, forward: false, crashed: false, zoom: 1.0, used: Instant::now(), view: None,
        };
        // Tab mới nằm ngay bên phải tab đang xem.
        let at = self.tabs.iter().position(|t| t.id == self.active).map_or(self.tabs.len(), |i| i + 1);
        let at = if self.data.tabs.is_empty() && self.area.2 == 0.0 { self.tabs.len() } else { at };
        self.tabs.insert(at, t);
        id
    }

    fn new_tab(&mut self, url: &str, private: bool, show: bool) {
        let id = self.add(url, "", private);
        if show {
            self.select(id);
        }
        self.push();
    }

    fn select(&mut self, id: u32) {
        if !self.tabs.iter().any(|t| t.id == id) {
            return;
        }
        let old = self.active;
        self.active = id;
        if old != id {
            if let Some(t) = self.tab(old) {
                t.used = Instant::now();
                if let Some(v) = &t.view {
                    let _ = v.set_visible(false);
                    let _ = v.set_memory_usage_level(MemoryUsageLevel::Low);
                }
            }
        }
        self.show();
    }

    /// Bảo đảm tab đang xem có WebView (nếu có địa chỉ) và nằm đúng chỗ.
    fn show(&mut self) {
        let Some(t) = self.cur() else { return };
        t.used = Instant::now();
        if t.view.is_none() && !t.url.is_empty() && !t.crashed {
            let (id, url, private, zoom) = (t.id, t.url.clone(), t.private, t.zoom);
            match self.build(id, &url, private) {
                Ok(v) => {
                    let _ = v.zoom(zoom);
                    if let Some(t) = self.tab(id) {
                        t.view = Some(v);
                        t.loading = true;
                    }
                }
                Err(e) => {
                    self.toast(&format!("Không mở được trang: {e}"));
                    if let Some(t) = self.tab(id) {
                        t.crashed = true;
                    }
                }
            }
        }
        if let Some(v) = self.cur().and_then(|t| t.view.as_ref()) {
            let _ = v.set_memory_usage_level(MemoryUsageLevel::Normal);
        }
        self.place();
        self.focus_page();
    }

    fn place(&mut self) {
        let (x, y, w, h) = self.area;
        let b = if self.fullscreen {
            full(&self.window)
        } else {
            Rect { position: LogicalPosition::new(x, y).into(), size: LogicalSize::new(w.max(1.0), h.max(1.0)).into() }
        };
        let ready = self.fullscreen || (w > 0.0 && h > 0.0);
        if let Some(v) = self.cur().and_then(|t| t.view.as_ref()) {
            let _ = v.set_bounds(b);
            let _ = v.set_visible(ready);
        }
    }

    fn focus_page(&mut self) {
        match self.cur().and_then(|t| t.view.as_ref()) {
            Some(v) => drop(v.focus()),
            None => drop(self.ui.focus()),
        }
    }

    fn build(&self, id: u32, url: &str, private: bool) -> std::result::Result<WebView, Box<dyn std::error::Error>> {
        let (p1, p2) = (self.proxy.clone(), self.proxy.clone());
        // WebView2 cho biết cửa sổ bật lên có do người dùng bấm hay không; wry thì không.
        let by_user: Rc<RefCell<VecDeque<bool>>> = Default::default();
        let q = by_user.clone();
        let v = WebViewBuilder::new()
            .with_environment(self.ui.environment())
            .with_additional_browser_args(BROWSER_ARGS)
            .with_incognito(private)
            .with_visible(false)
            .with_hotkeys_zoom(true)
            .with_devtools(true)
            .with_general_autofill_enabled(!private)
            .with_new_window_req_handler(move |u, f| {
                let user = q.borrow_mut().pop_front().unwrap_or(true);
                if !user {
                    let _ = p1.send_event(Ev::PopupBlocked(u));
                    NewWindowResponse::Deny
                } else if f.size.is_some() || f.position.is_some() {
                    // Cửa sổ nhỏ (đăng nhập Google, Microsoft, thanh toán…): cần liên kết với trang gốc.
                    NewWindowResponse::Allow
                } else {
                    let _ = p1.send_event(Ev::OpenTab(u, private));
                    NewWindowResponse::Deny
                }
            })
            .build_as_child(&self.window)?;
        hook_keys(&v, &p2)?;
        self.hook_page(&v, id, private, by_user)?;
        v.load_url(url)?;
        Ok(v)
    }

    fn hook_page(&self, v: &WebView, id: u32, private: bool, by_user: Rc<RefCell<VecDeque<bool>>>) -> windows::core::Result<()> {
        let c = v.webview();
        let p = &self.proxy;
        let send = |e: fn(u32) -> Ev| {
            let p = p.clone();
            move || drop(p.send_event(e(id)))
        };
        let mut t = Default::default();
        unsafe {
            if let Ok(s) = c.Settings()?.cast::<ICoreWebView2Settings4>() {
                // Kho mật khẩu có sẵn của WebView2 (mã hóa theo tài khoản Windows, giống Edge).
                s.SetIsPasswordAutosaveEnabled(!private)?;
            }
            c.Settings()?.SetIsStatusBarEnabled(true)?;
            let f = send(Ev::Changed);
            c.add_SourceChanged(&SourceChangedEventHandler::create(Box::new(move |_, _| { f(); Ok(()) })), &mut t)?;
            let f = send(Ev::Changed);
            c.add_HistoryChanged(&HistoryChangedEventHandler::create(Box::new(move |_, _| { f(); Ok(()) })), &mut t)?;
            let f = send(Ev::Changed);
            c.add_DocumentTitleChanged(&DocumentTitleChangedEventHandler::create(Box::new(move |_, _| { f(); Ok(()) })), &mut t)?;
            let f = send(|i| Ev::Loading(i, true));
            c.add_NavigationStarting(&NavigationStartingEventHandler::create(Box::new(move |_, _| { f(); Ok(()) })), &mut t)?;
            let f = send(Ev::Loaded);
            c.add_NavigationCompleted(&NavigationCompletedEventHandler::create(Box::new(move |_, _| { f(); Ok(()) })), &mut t)?;
            let f = send(Ev::FullScreen);
            c.add_ContainsFullScreenElementChanged(
                &ContainsFullScreenElementChangedEventHandler::create(Box::new(move |_, _| { f(); Ok(()) })), &mut t)?;
            let f = send(Ev::Close);
            c.add_WindowCloseRequested(&WindowCloseRequestedEventHandler::create(Box::new(move |_, _| { f(); Ok(()) })), &mut t)?;
            if let Ok(c15) = c.cast::<ICoreWebView2_15>() {
                let f = send(Ev::Changed);
                c15.add_FaviconChanged(&FaviconChangedEventHandler::create(Box::new(move |_, _| { f(); Ok(()) })), &mut t)?;
            }
            c.add_NewWindowRequested(&NewWindowRequestedEventHandler::create(Box::new(move |_, a| {
                let mut u = Default::default();
                let ok = a.is_some_and(|a| a.IsUserInitiated(&mut u).is_ok());
                by_user.borrow_mut().push_back(!ok || u.as_bool());
                Ok(())
            })), &mut t)?;
            let q = p.clone();
            c.add_ProcessFailed(&ProcessFailedEventHandler::create(Box::new(move |_, a| {
                let mut k = Default::default();
                if let Some(a) = a {
                    a.ProcessFailedKind(&mut k)?;
                }
                let all = k == COREWEBVIEW2_PROCESS_FAILED_KIND_BROWSER_PROCESS_EXITED;
                if all || k == COREWEBVIEW2_PROCESS_FAILED_KIND_RENDER_PROCESS_EXITED {
                    let _ = q.send_event(Ev::Crashed(id, all));
                }
                Ok(())
            })), &mut t)?;
            // Chặn quảng cáo: chỉ đăng ký đúng các tên miền quảng cáo nên trang thường không bị chậm.
            for h in net::AD_HOSTS {
                for f in [format!("*://{h}/*"), format!("*://*.{h}/*")] {
                    c.AddWebResourceRequestedFilter(&HSTRING::from(f), COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL)?;
                }
            }
            let (on, env) = (self.ads.clone(), v.environment());
            c.add_WebResourceRequested(&WebResourceRequestedEventHandler::create(Box::new(move |_, a| {
                let Some(a) = a.filter(|_| on.get()) else { return Ok(()) };
                let mut kind = Default::default();
                a.ResourceContext(&mut kind)?;
                if kind != COREWEBVIEW2_WEB_RESOURCE_CONTEXT_DOCUMENT {
                    a.SetResponse(&env.CreateWebResourceResponse(None, 403, w!("Blocked"), w!(""))?)?;
                }
                Ok(())
            })), &mut t)?;
        }
        Ok(())
    }

    fn refresh(&mut self, id: u32) {
        let Some(t) = self.tab(id) else { return };
        let Some(v) = &t.view else { return };
        let c = v.webview();
        unsafe {
            let url = read(|s| c.Source(s));
            if !url.is_empty() && url != "about:blank" {
                t.url = url;
            }
            t.title = read(|s| c.DocumentTitle(s));
            if let Ok(c) = c.cast::<ICoreWebView2_15>() {
                t.icon = read(|s| c.FaviconUri(s));
            }
            let (mut b, mut f) = Default::default();
            let _ = c.CanGoBack(&mut b);
            let _ = c.CanGoForward(&mut f);
            (t.back, t.forward) = (b.as_bool(), f.as_bool());
        }
    }

    fn close(&mut self, id: u32) {
        let Some(i) = self.tabs.iter().position(|t| t.id == id) else { return };
        let t = self.tabs.remove(i);
        if !t.private && !t.url.is_empty() {
            self.closed.push((t.url.clone(), t.title.clone()));
            if self.closed.len() > 25 {
                self.closed.remove(0);
            }
        }
        drop(t);
        if self.tabs.is_empty() {
            let n = self.add("", "", false);
            self.select(n);
        } else if self.active == id {
            let n = self.tabs[i.min(self.tabs.len() - 1)].id;
            self.select(n);
        }
        self.fullscreen = false;
        self.window.set_fullscreen(None);
        self.place();
        self.push();
    }

    /// Mở `url` trong tab đang xem.
    fn go(&mut self, url: &str) {
        let Some(t) = self.cur() else { return };
        t.crashed = false;
        t.url = url.into();
        t.title.clear();
        t.icon.clear();
        t.loading = true;
        if let Some(v) = &t.view {
            let _ = v.load_url(url);
            self.place();
            self.focus_page();
        } else {
            self.show();
        }
        self.push();
    }

    fn js(&self, code: String) {
        let _ = self.ui.evaluate_script(&code);
    }
    fn toast(&self, m: &str) {
        self.js(format!("kii.toast({})", json!(m)));
    }

    /// Gửi trạng thái thanh tab + thanh địa chỉ cho giao diện.
    fn push(&mut self) {
        self.dirty = true;
        let tabs: Vec<_> = self.tabs.iter().map(|t| json!({
            "id": t.id, "url": t.url, "title": t.title, "icon": t.icon, "private": t.private, "pinned": t.pinned,
            "loading": t.loading, "back": t.back, "forward": t.forward, "crashed": t.crashed,
            "asleep": t.view.is_none() && !t.url.is_empty(),
            "fav": self.data.favorites.iter().any(|f| f.url == t.url),
        })).collect();
        self.js(format!("kii.tabs({})", json!({ "tabs": tabs, "active": self.active })));
        let name = self.cur().map(|t| if t.title.is_empty() { t.url.clone() } else { t.title.clone() }).unwrap_or_default();
        self.window.set_title(&if name.is_empty() { "Kii".into() } else { format!("{name} – Kii") });
    }

    fn push_data(&mut self) {
        self.dirty = true;
        let d = &self.data;
        self.js(format!("kii.data({})", json!({
            "favorites": d.favorites, "history": d.history.iter().take(500).collect::<Vec<_>>(), "links": d.links,
            "engine": d.engine, "theme": d.theme, "block_ads": d.block_ads, "favbar": d.favbar, "news": d.news,
            "background": d.background, "sleep_min": d.sleep_min,
            "engines": net::ENGINES.map(|e| [e.0, e.1]), "sources": self.sources,
            "version": format!("{} (build {})", env!("CARGO_PKG_VERSION"), option_env!("KII_BUILD").unwrap_or("dev")),
        })));
    }

    fn push_background(&self) {
        if let Some((u, c)) = &self.background {
            self.js(format!("kii.background({},{})", json!(u), json!(c)));
        }
    }

    fn save(&mut self) {
        let keep: Vec<&Tab> = self.tabs.iter().filter(|t| !t.private).collect();
        self.data.tabs = keep.iter().map(|t| Page { title: t.title.clone(), url: t.url.clone(), time: 0 }).collect();
        self.data.pinned = keep.iter().enumerate().filter(|(_, t)| t.pinned).map(|(i, _)| i).collect();
        self.data.active = keep.iter().position(|t| t.id == self.active).unwrap_or(0);
        self.data.save();
        self.dirty = false;
    }

    /// 5 giây một lần: lưu nếu có thay đổi; cho tab lâu không dùng đi ngủ.
    fn tick(&mut self) {
        let (limit, active) = (Duration::from_secs(self.data.sleep_min * 60), self.active);
        let mut slept = false;
        if self.data.sleep_min > 0 {
            for t in &mut self.tabs {
                if t.id != active && !t.pinned && !t.private && t.view.is_some() && t.used.elapsed() > limit && !playing(t) {
                    t.view = None;
                    t.loading = false;
                    slept = true;
                }
            }
        }
        if slept {
            self.push();
        }
        if self.dirty {
            self.save();
        }
        if Instant::now() >= self.sync_at {
            self.start_sync();
        }
    }

    fn handle(&mut self, e: Ev) {
        match e {
            Ev::Cmd(c) => self.command(c),
            Ev::Changed(id) => {
                self.refresh(id);
                self.push();
            }
            Ev::Loading(id, on) => {
                if let Some(t) = self.tab(id) {
                    t.loading = on;
                }
                self.push();
            }
            Ev::Loaded(id) => {
                self.refresh(id);
                let Some(t) = self.tab(id) else { return };
                t.loading = false;
                let (url, title, private) = (t.url.clone(), t.title.clone(), t.private);
                if !private {
                    self.data.visit(&url, &title);
                }
                self.push();
                self.push_data();
            }
            Ev::OpenTab(u, private) => {
                self.window.set_minimized(false);
                self.window.set_focus();
                if !u.is_empty() {
                    self.new_tab(&u, private, true);
                }
            }
            Ev::PopupBlocked(u) => self.js(format!("kii.popup({})", json!(u))),
            Ev::FullScreen(id) => {
                let mut on = Default::default();
                if let Some(c) = (id == self.active).then(|| self.core()).flatten() {
                    unsafe { drop(c.ContainsFullScreenElement(&mut on)) };
                }
                self.fullscreen = on.as_bool();
                self.window.set_fullscreen(self.fullscreen.then_some(Fullscreen::Borderless(None)));
                self.place();
            }
            Ev::Crashed(_, true) => {
                // Tiến trình WebView2 chung đã tắt: lưu lại rồi mở Kii mới với các tab cũ.
                self.save();
                if let Ok(me) = std::env::current_exe() {
                    let _ = std::process::Command::new("cmd")
                        .args(["/c", "ping -n 3 127.0.0.1 >nul & start \"\""]).arg(me).spawn();
                }
                std::process::exit(0);
            }
            Ev::Crashed(id, false) => {
                if let Some(t) = self.tab(id) {
                    t.view = None;
                    t.crashed = true;
                    t.loading = false;
                }
                self.push();
            }
            Ev::Close(id) => self.close(id),
            Ev::Background(u, c) => {
                // Ảnh có thể về trước khi giao diện sẵn sàng -> nhớ lại, gửi lần nữa ở `Ready`.
                self.background = Some((u, c));
                self.push_background();
            }
            Ev::News(n) => self.js(format!("kii.news({})", json!(n))),
            Ev::Imported(f) => {
                let a = Data::merge(&mut self.data.favorites, f.favorites);
                let b = Data::merge(&mut self.data.history, f.history);
                self.data.history.sort_by_key(|p| std::cmp::Reverse(p.time));
                self.touch();
                self.toast(&format!("Đã nhập {a} trang yêu thích, {b} mục lịch sử từ: {}", f.sources.join(", ")));
                self.push_data();
            }
            Ev::Key(vk, ctrl, shift) => self.key(vk, ctrl, shift),
            Ev::SignedIn(r) => self.signed_in(*r),
            Ev::Synced(rev, s, r) => self.synced(rev, *s, *r),
            Ev::ExtReady(r) => {
                self.ext_busy = false;
                match r {
                    Ok(i) => self.ext_pending = Some(i),
                    Err(e) => self.ext_error = e,
                }
                self.push_exts();
            }
            Ev::ExtAdded(r) => {
                self.ext_busy = false;
                match r {
                    Ok((id, store_id)) => {
                        self.data.exts.insert(id, store_id);
                        self.toast("Đã cài tiện ích. Tải lại các trang đang mở để áp dụng");
                    }
                    Err(e) => self.ext_error = format!("WebView2 không nạp được tiện ích: {e}"),
                }
                self.list_exts();
            }
            Ev::ExtChanged(r) => {
                if let Err(e) = r {
                    self.toast(&e);
                }
                self.list_exts();
            }
            Ev::Exts(list) => {
                self.exts = list.into_iter().filter_map(|(id, on)| {
                    let mut i = ext::info(&ext::dir().join(self.data.exts.get(&id)?), &id).ok()?;
                    i.enabled = on;
                    Some(i)
                }).collect();
                self.helper = None;
                self.push_exts();
            }
        }
    }

    fn key(&mut self, vk: u32, ctrl: bool, shift: bool) {
        let c = char::from_u32(vk & 0xFFF).unwrap_or(' ');
        if vk & 0x1000 != 0 {
            match c {
                'D' => self.address(),
                'F' => self.panel("menu"),
                _ => self.command(Cmd::Home),
            }
        } else if ctrl && vk == 9 {
            let n = self.tabs.len();
            if let Some(i) = self.tabs.iter().position(|t| t.id == self.active) {
                let id = self.tabs[if shift { i + n - 1 } else { i + 1 } % n].id;
                self.command(Cmd::Select { id });
            }
        } else {
            match (c, shift) {
                ('T', true) => self.command(Cmd::Reopen),
                ('T', _) => self.command(Cmd::NewTab { private: false }),
                ('N', _) => self.command(Cmd::NewTab { private: shift }),
                ('W', _) => self.close(self.active),
                ('L', _) => self.address(),
                ('D', _) => self.command(Cmd::Favorite),
                ('H', _) => self.panel("history"),
                ('O', true) => self.panel("favorites"),
                ('B', _) => self.command(Cmd::Set { key: "favbar".into(), value: json!(!self.data.favbar) }),
                ('1'..='9', _) => {
                    let k = vk as usize - '1' as usize;
                    let i = if k == 8 { self.tabs.len() - 1 } else { k };
                    if let Some(id) = self.tabs.get(i).map(|t| t.id) {
                        self.command(Cmd::Select { id });
                    }
                }
                _ => {}
            }
        }
    }

    fn address(&mut self) {
        let _ = self.ui.focus();
        self.js("kii.address()".into());
    }
    fn panel(&mut self, name: &str) {
        let _ = self.ui.focus();
        self.js(format!("kii.panel({})", json!(name)));
    }

    fn command(&mut self, c: Cmd) {
        match c {
            Cmd::Ready => {
                self.push_data();
                self.push_background();
                self.push_account();
                self.list_exts();
                self.push();
                self.show();
                self.push();
            }
            Cmd::Layout { x, y, w, h } => {
                self.area = (x, y, w, h);
                self.place();
            }
            Cmd::Go { text } => {
                if let Some(u) = net::resolve(&text, &self.data.engine) {
                    self.go(&u);
                }
            }
            Cmd::Open { url, new } => {
                if !net::is_web(&url) {
                } else if new {
                    self.new_tab(&url, false, true);
                } else {
                    self.go(&url);
                }
            }
            Cmd::NewTab { private } => {
                self.new_tab("", private, true);
                self.address();
            }
            Cmd::Select { id } => {
                self.select(id);
                self.push();
            }
            Cmd::CloseTab { id } => self.close(id),
            Cmd::CloseOthers { id } => {
                let ids: Vec<u32> = self.tabs.iter().filter(|t| t.id != id && !t.pinned).map(|t| t.id).collect();
                self.select(id);
                ids.into_iter().for_each(|i| self.close(i));
            }
            Cmd::Duplicate { id } => {
                if let Some((u, p)) = self.tab(id).map(|t| (t.url.clone(), t.private)) {
                    self.new_tab(&u, p, true);
                }
            }
            Cmd::Move { id, to } => {
                if let Some(i) = self.tabs.iter().position(|t| t.id == id) {
                    let t = self.tabs.remove(i);
                    self.tabs.insert(to.min(self.tabs.len()), t);
                    self.tabs.sort_by_key(|t| !t.pinned);
                    self.push();
                }
            }
            Cmd::Pin { id } => {
                if let Some(t) = self.tab(id) {
                    t.pinned = !t.pinned;
                    self.tabs.sort_by_key(|t| !t.pinned);
                    self.push();
                }
            }
            Cmd::Reopen => {
                if let Some((u, _)) = self.closed.pop() {
                    self.new_tab(&u, false, true);
                }
            }
            Cmd::Back => self.with_core(|c| unsafe { c.GoBack() }),
            Cmd::Forward => self.with_core(|c| unsafe { c.GoForward() }),
            Cmd::Stop => self.with_core(|c| unsafe { c.Stop() }),
            Cmd::Reload => {
                if let Some(t) = self.cur() {
                    if t.view.is_some() {
                        self.with_core(|c| unsafe { c.Reload() });
                    } else {
                        t.crashed = false;
                        self.show();
                        self.push();
                    }
                }
            }
            Cmd::Home => {
                if let Some(t) = self.cur() {
                    t.view = None;
                    t.url.clear();
                    t.title.clear();
                    t.icon.clear();
                    (t.loading, t.crashed, t.back, t.forward) = (false, false, false, false);
                }
                let _ = self.ui.focus();
                self.push();
            }
            Cmd::Find => self.with_core(|c| unsafe {
                let c: ICoreWebView2_28 = c.cast()?;
                let env: ICoreWebView2Environment15 = c.Environment()?.cast()?;
                c.Find()?.Start(&env.CreateFindOptions()?, &FindStartCompletedHandler::create(Box::new(|_| Ok(()))))
            }),
            Cmd::Print => self.with_core(|c| unsafe {
                c.cast::<ICoreWebView2_16>()?.ShowPrintUI(COREWEBVIEW2_PRINT_DIALOG_KIND_BROWSER)
            }),
            Cmd::Downloads => self.with_core(|c| unsafe { c.cast::<ICoreWebView2_9>()?.OpenDefaultDownloadDialog() }),
            Cmd::DevTools => self.with_core(|c| unsafe { c.OpenDevToolsWindow() }),
            Cmd::Zoom { by } => {
                if let Some(t) = self.cur() {
                    t.zoom = if by == 0.0 { 1.0 } else { (t.zoom + by).clamp(0.3, 3.0) };
                    if let Some(v) = &t.view {
                        let _ = v.zoom(t.zoom);
                    }
                }
            }
            Cmd::Translate => {
                if let Some(u) = self.cur().map(|t| t.url.clone()).filter(|u| u.starts_with("http")) {
                    let q: String = url::form_urlencoded::byte_serialize(u.as_bytes()).collect();
                    self.new_tab(&format!("https://translate.google.com/translate?sl=auto&tl=vi&u={q}"), false, true);
                }
            }
            Cmd::FocusPage => self.focus_page(),
            Cmd::Favorite => {
                let Some((url, title)) = self.cur().map(|t| (t.url.clone(), t.title.clone())) else { return };
                if url.is_empty() {
                    return;
                }
                let n = self.data.favorites.len();
                self.data.favorites.retain(|f| f.url != url);
                if self.data.favorites.len() == n {
                    let title = if title.is_empty() { url.clone() } else { title };
                    self.data.favorites.insert(0, Page { title, url, time: crate::store::now() });
                }
                self.touch();
                self.push_data();
                self.push();
            }
            Cmd::RemoveFavorite { url } => {
                self.data.favorites.retain(|f| f.url != url);
                self.push_data();
                self.touch();
                self.push();
            }
            Cmd::RemoveHistory { url } => {
                self.data.history.retain(|f| f.url != url);
                self.push_data();
            }
            Cmd::ClearData => {
                self.data.history.clear();
                self.closed.clear();
                // KHÔNG xóa mật khẩu và thông tin tự điền đã lưu.
                let kinds = COREWEBVIEW2_BROWSING_DATA_KINDS_ALL_SITE | COREWEBVIEW2_BROWSING_DATA_KINDS_DISK_CACHE
                    | COREWEBVIEW2_BROWSING_DATA_KINDS_DOWNLOAD_HISTORY | COREWEBVIEW2_BROWSING_DATA_KINDS_BROWSING_HISTORY;
                let done = self.profile().and_then(|p| unsafe {
                    p.cast::<ICoreWebView2Profile2>()?.ClearBrowsingData(kinds, &ClearBrowsingDataCompletedHandler::create(Box::new(|_| Ok(()))))?;
                    Ok(())
                });
                match done {
                    Ok(()) => self.toast("Đã xóa lịch sử, cookie và bộ nhớ đệm. Mật khẩu đã lưu được giữ lại"),
                    Err(e) => self.toast(&format!("Chưa xóa được hết dữ liệu: {e}")),
                }
                self.push_data();
            }
            Cmd::AddLink { title, url } => {
                if let Some(u) = net::resolve(&url, &self.data.engine) {
                    self.data.links.push(Page { title: if title.trim().is_empty() { url } else { title }, url: u, time: 0 });
                    self.push_data();
                    self.touch();
                }
            }
            Cmd::RemoveLink { url } => {
                self.data.links.retain(|l| l.url != url);
                self.push_data();
                self.touch();
            }
            Cmd::Set { key, value } => {
                let d = &mut self.data;
                let b = value.as_bool();
                match key.as_str() {
                    "engine" => d.engine = value.as_str().unwrap_or("google").into(),
                    "theme" => d.theme = value.as_str().unwrap_or("system").into(),
                    "block_ads" => {
                        d.block_ads = b.unwrap_or(true);
                        self.ads.set(d.block_ads);
                    }
                    "favbar" => d.favbar = b.unwrap_or(true),
                    "news" => d.news = b.unwrap_or(true),
                    "background" => d.background = b.unwrap_or(true),
                    "sleep_min" => d.sleep_min = value.as_u64().unwrap_or(30),
                    _ => {}
                }
                self.push_data();
                self.touch();
            }
            Cmd::Suggest { q } => {
                let s = self.data.suggest(&q);
                self.js(format!("kii.suggest({},{})", json!(q), json!(s)));
            }
            Cmd::Import => {
                self.data.import_offered = true;
                self.sources.clear();
                let p = self.proxy.clone();
                thread::spawn(move || drop(p.send_event(Ev::Imported(import::run()))));
            }
            Cmd::ImportLater => {
                self.data.import_offered = true;
                self.sources.clear();
                self.push_data();
            }
            Cmd::DefaultBrowser => {
                let _ = std::process::Command::new("explorer.exe").arg("ms-settings:defaultapps").spawn();
            }
            Cmd::SignIn => self.sign_in(),
            Cmd::SignOut => {
                self.sign_out();
                self.toast("Đã đăng xuất. Dữ liệu trên máy này và trên Google Drive vẫn còn");
            }
            Cmd::SyncNow => {
                self.sync_at = Instant::now();
                self.start_sync();
            }
            Cmd::SendTab { to } => {
                let Some(t) = self.cur().filter(|t| !t.private && t.url.starts_with("http")) else { return };
                let page = Page { title: t.title.clone(), url: t.url.clone(), time: 0 };
                self.outbox.push(sync::outgoing(&to, &device_name(), &page));
                self.toast("Đang gửi tab. Máy kia nhận ở lần đồng bộ tới");
                self.sync_at = Instant::now();
                self.start_sync();
            }
            Cmd::ExtList => {
                self.push_exts();
                self.list_exts();
            }
            Cmd::ExtGet { link } => {
                if !self.ext_busy {
                    self.ext_busy = true;
                    self.ext_error.clear();
                    self.ext_pending = None;
                    self.push_exts();
                    let p = self.proxy.clone();
                    thread::spawn(move || drop(p.send_event(Ev::ExtReady(ext::download(&link)))));
                }
            }
            Cmd::ExtInstall { id } => {
                if self.ext_pending.take_if(|i| i.id == id).is_some() {
                    self.ext_busy = true;
                    self.push_exts();
                    self.add_ext(id);
                }
            }
            Cmd::ExtCancel { id } => {
                // Đang cài sẵn bản cũ của chính tiện ích này thì giữ thư mục.
                if self.ext_pending.take_if(|i| i.id == id).is_some() && !self.data.exts.values().any(|x| *x == id) {
                    ext::forget(&id);
                }
                self.push_exts();
            }
            Cmd::ExtToggle { id, on } => self.with_ext(id, move |e, h| unsafe {
                e.Enable(on, &BrowserExtensionEnableCompletedHandler::create(Box::new(move |r| { h(r); Ok(()) })))
            }),
            Cmd::ExtRemove { id } => {
                self.with_ext(id.clone(), |e, h| unsafe {
                    e.Remove(&BrowserExtensionRemoveCompletedHandler::create(Box::new(move |r| { h(r); Ok(()) })))
                });
                if let Some(s) = self.data.exts.remove(&id) {
                    ext::forget(&s);
                }
                self.dirty = true;
            }
            Cmd::ExtOpen { id, options } => {
                let page = self.exts.iter().find(|e| e.id == id).and_then(|e| ext::page(&e.id, if options { &e.options } else { &e.popup }));
                if let Some(u) = page {
                    self.new_tab(&u, false, true);
                }
            }
            Cmd::News => {
                let p = self.proxy.clone();
                thread::spawn(move || drop(p.send_event(Ev::News(feed::news()))));
            }
        }
    }

    // ---------------------------------------------------------- tài khoản và đồng bộ
    fn resume_session(&mut self) {
        if self.data.sync.device_id.is_empty() {
            self.data.sync.device_id = auth::random(9).unwrap_or_else(|_| store::now().to_string());
            self.dirty = true;
        }
        if self.data.sync.account.is_some() {
            self.session = Google::real().zip(auth::load()).map(|(g, r)| Session::resume(g, r));
            if self.session.is_none() {
                self.sync_error = "Phiên đăng nhập không còn dùng được, hãy đăng nhập lại".into();
                self.data.sync.account = None;
            }
        }
    }

    fn sign_in(&mut self) {
        let Some(g) = Google::real() else {
            self.toast("Bản Kii này chưa được cấu hình mã đăng nhập Google (xem HUONG_DAN_DANG_NHAP.md)");
            return;
        };
        if self.signing_in {
            return;
        }
        self.signing_in = true;
        self.push_account();
        let p = self.proxy.clone();
        thread::spawn(move || {
            let r = Session::sign_in(g, open_default_browser, Duration::from_secs(300));
            let _ = p.send_event(Ev::SignedIn(Box::new(r)));
        });
    }

    fn signed_in(&mut self, r: Result<(Session, Account), Fail>) {
        self.signing_in = false;
        self.window.set_focus();
        match r.and_then(|(s, a)| auth::save(&s.refresh).map(|()| (s, a)).map_err(Fail::Msg)) {
            Ok((s, a)) => {
                self.toast(&format!("Đã đăng nhập {}", a.email));
                self.data.sync.account = Some(a);
                self.session = Some(s);
                self.rev += 1;
                self.sync_error.clear();
                self.sync_at = Instant::now();
                self.save();
                self.start_sync();
            }
            Err(e) => self.toast(&format!("Chưa đăng nhập được. {}", why(e))),
        }
        self.push_account();
    }

    fn sign_out(&mut self) {
        auth::forget();
        self.session = None;
        self.data.sync.account = None;
        self.rev += 1;
        self.devices.clear();
        self.outbox.clear();
        self.sync_error.clear();
        self.save();
        self.push_account();
    }

    /// Gọi sau mỗi thay đổi cần đồng bộ (yêu thích, liên kết trang chủ, cài đặt).
    fn touch(&mut self) {
        self.data.sync.dirty = true;
        self.rev += 1;
        self.sync_at = Instant::now() + Duration::from_secs(4);
    }

    fn start_sync(&mut self) {
        let Some(mut s) = self.session.clone().filter(|_| !self.syncing) else { return };
        self.syncing = true;
        self.push_account();
        let tabs = self.tabs.iter().filter(|t| !t.private && !t.url.is_empty())
            .map(|t| Page { title: t.title.clone(), url: t.url.clone(), time: 0 }).collect();
        let job = sync::Job { data: self.data.clone(), tabs, device_name: device_name(), outbox: self.outbox.clone() };
        let (p, rev) = (self.proxy.clone(), self.rev);
        thread::spawn(move || {
            let r = sync::run(&mut s, job);
            let _ = p.send_event(Ev::Synced(rev, Box::new(s), Box::new(r)));
        });
    }

    fn synced(&mut self, rev: u64, s: Session, r: Result<sync::Done, Fail>) {
        self.syncing = false;
        self.sync_at = Instant::now() + Duration::from_secs(600);
        if self.session.is_none() {
            return; // đã đăng xuất trong lúc đồng bộ
        }
        if s.refresh != auth::load().unwrap_or_default() {
            let _ = auth::save(&s.refresh);
        }
        self.session = Some(s);
        match r {
            Ok(d) => {
                self.sync_error.clear();
                self.outbox.drain(..d.sent.min(self.outbox.len()));
                self.devices = d.devices;
                for r in d.received {
                    self.js(format!("kii.received({})", json!(r)));
                }
                if rev == self.rev {
                    let (n, o) = (d.data, &mut self.data);
                    (o.favorites, o.links, o.engine, o.theme) = (n.favorites, n.links, n.engine, n.theme);
                    (o.block_ads, o.favbar, o.news, o.background, o.sleep_min) = (n.block_ads, n.favbar, n.news, n.background, n.sleep_min);
                    o.sync = n.sync;
                    self.ads.set(o.block_ads);
                    self.push_data();
                    self.push();
                } else {
                    // Người dùng vừa sửa trong lúc đồng bộ: giữ thay đổi đó, đồng bộ lại ngay để gộp.
                    self.data.sync.sent_seen = d.data.sync.sent_seen;
                    self.sync_at = Instant::now();
                }
            }
            Err(Fail::SignedOut) => {
                self.sign_out();
                self.sync_error = "Phiên đăng nhập đã hết hạn, hãy đăng nhập lại".into();
            }
            Err(Fail::Msg(m)) => {
                self.sync_error = m;
                self.sync_at = Instant::now() + Duration::from_secs(120);
            }
        }
        self.dirty = true;
        self.push_account();
    }

    fn push_account(&self) {
        let m = &self.data.sync;
        self.js(format!("kii.account({})", json!({
            "account": m.account, "last": m.last, "syncing": self.syncing, "signing_in": self.signing_in,
            "error": self.sync_error, "devices": self.devices, "ready": Google::real().is_some(),
        })));
    }

    // ---------------------------------------------------------- tiện ích
    /// Hồ sơ dùng chung của các tab thường (không phải hồ sơ riêng của giao diện hay tab riêng tư).
    fn profile(&mut self) -> windows::core::Result<ICoreWebView2Profile> {
        if !self.tabs.iter().any(|t| !t.private && t.view.is_some()) && self.helper.is_none() {
            self.helper = WebViewBuilder::new().with_environment(self.ui.environment()).with_additional_browser_args(BROWSER_ARGS)
                .with_visible(false).build_as_child(&self.window).ok();
        }
        let v = self.tabs.iter().filter(|t| !t.private).find_map(|t| t.view.as_ref()).or(self.helper.as_ref());
        let v = v.ok_or(windows::core::Error::from(windows::Win32::Foundation::E_FAIL))?;
        unsafe { v.webview().cast::<ICoreWebView2_13>()?.Profile() }
    }

    fn push_exts(&self) {
        self.js(format!("kii.exts({})", json!({ "items": self.exts, "pending": self.ext_pending, "busy": self.ext_busy, "error": self.ext_error })));
    }

    fn list_exts(&mut self) {
        let p = self.proxy.clone();
        let r = self.profile().and_then(|f| unsafe {
            f.cast::<ICoreWebView2Profile7>()?.GetBrowserExtensions(&ProfileGetBrowserExtensionsCompletedHandler::create(Box::new(move |_, l| {
                let _ = p.send_event(Ev::Exts(each(l)?.into_iter().map(|(id, on, _)| (id, on)).collect()));
                Ok(())
            })))
        });
        if r.is_err() {
            self.toast("WebView2 trên máy chưa hỗ trợ tiện ích. Hãy cập nhật Microsoft Edge");
        }
    }

    fn add_ext(&mut self, store_id: String) {
        let (p, p2) = (self.proxy.clone(), self.proxy.clone());
        let path = HSTRING::from(ext::dir().join(&store_id).as_os_str());
        let r = self.profile().and_then(|f| unsafe {
            f.cast::<ICoreWebView2Profile7>()?.AddBrowserExtension(&path, &ProfileAddBrowserExtensionCompletedHandler::create(Box::new(move |r, e| {
                let id = r.and_then(|()| e.map(|e| read(|s| e.Id(s))).ok_or(windows::Win32::Foundation::E_FAIL.into()));
                let _ = p.send_event(Ev::ExtAdded(id.map(|i| (i, store_id)).map_err(|e| e.message())));
                Ok(())
            })))
        });
        if let Err(e) = r {
            let _ = p2.send_event(Ev::ExtAdded(Err(e.message())));
        }
    }

    /// Tìm tiện ích `id` rồi chạy `f`; `f` phải gọi hàm thứ hai khi xong.
    fn with_ext(&mut self, id: String, f: impl FnOnce(ICoreWebView2BrowserExtension, Box<dyn FnOnce(windows::core::Result<()>)>) -> windows::core::Result<()> + 'static) {
        let p = self.proxy.clone();
        let r = self.profile().and_then(|x| unsafe {
            x.cast::<ICoreWebView2Profile7>()?.GetBrowserExtensions(&ProfileGetBrowserExtensionsCompletedHandler::create(Box::new(move |_, l| {
                if let Some((_, _, e)) = each(l)?.into_iter().find(|x| x.0 == id) {
                    f(e, Box::new(move |r| drop(p.send_event(Ev::ExtChanged(r.map_err(|e| e.message()))))))?;
                }
                Ok(())
            })))
        });
        if let Err(e) = r {
            self.toast(&e.message());
        }
    }

    fn with_core(&mut self, f: impl FnOnce(ICoreWebView2) -> windows::core::Result<()>) {
        if let Some(c) = self.core() {
            if f(c).is_err() {
                self.toast("WebView2 trên máy chưa hỗ trợ lệnh này");
            }
        }
    }
}

fn each(l: Option<ICoreWebView2BrowserExtensionList>) -> windows::core::Result<Vec<(String, bool, ICoreWebView2BrowserExtension)>> {
    let Some(l) = l else { return Ok(vec![]) };
    let (mut n, mut out) = (0, vec![]);
    unsafe {
        l.Count(&mut n)?;
        for i in 0..n {
            let e = l.GetValueAtIndex(i)?;
            let mut on = Default::default();
            e.IsEnabled(&mut on)?;
            out.push((read(|s| e.Id(s)), on.as_bool(), e));
        }
    }
    Ok(out)
}

fn why(f: Fail) -> String {
    match f {
        Fail::SignedOut => "Google không chấp nhận phiên này".into(),
        Fail::Msg(m) => m,
    }
}

fn device_name() -> String {
    format!("Windows – {}", std::env::var("COMPUTERNAME").unwrap_or_else(|_| "máy tính".into()))
}

/// Google cấm đăng nhập trong khung nhúng, nên luôn mở bằng trình duyệt mặc định của máy.
fn open_default_browser(u: &str) {
    unsafe { ShellExecuteW(None, w!("open"), &HSTRING::from(u), PCWSTR::null(), PCWSTR::null(), SW_SHOWNORMAL) };
}

fn playing(t: &Tab) -> bool {
    let mut on = Default::default();
    t.view.as_ref().and_then(|v| v.webview().cast::<ICoreWebView2_8>().ok())
        .is_some_and(|c| unsafe { c.IsDocumentPlayingAudio(&mut on).is_ok() } && on.as_bool())
}
