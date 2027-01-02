//! Giao diện KiiScan (FLTK: vẽ bằng GDI, không cần card đồ họa, chạy tốt qua Remote Desktop, rất ít RAM).
//! Mô hình thông điệp: mọi nút bấm gửi `Msg`, một vòng lặp duy nhất xử lý -> không có lỗi tranh chấp dữ liệu.
//! Việc lâu (quét, lập báo cáo, lịch) chạy ở luồng riêng với kết nối CSDL riêng; giao diện không bị treo.
pub mod dialogs;
pub mod table;
pub mod theme;

use crate::config::{data_dir, data_path, resolve, Config};
use crate::db::Db;
use crate::hoso::{is_done, vn, Store, Tt, TRANG_THAI};
use crate::report::human_size;
use crate::timeutil::{self as tu, DAY_KEYS, VN_DAYS};
use fltk::{app, browser, button, enums::*, frame, group, input, menu, misc, prelude::*, text, window};
use serde_json::json;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use table::DataTable;

#[derive(Clone, Debug)]
pub enum Done {
    Scan(String),
    Report { paths: Vec<String>, warnings: Vec<String>, md: String, status: String, open: bool, week: Option<(i32, u32)> },
    Plan(String),
    Info(String),
    Error(String),
}

#[derive(Clone, Debug)]
pub enum Msg {
    Tick,
    Close,
    DashRefresh, DashReport, Backup, OpenReports, TodoOpen, TileFilter(usize),
    HsAdd, HsEdit, HsStatus(usize), HsDelete, HsHistory, HsOpenFolder, HsImport, HsExport, HsSettings, HsFilter,
    AddFolder, RemoveFolder, AddDrive, ScanNow, Stop, ScanSelect, EventOpen, ScanOpts,
    ReportPeriod, ReportMake, ReportCols, OpenReportDir, OpenLastFile,
    PlanPrev, PlanNext, PlanThis, PlanAdd, PlanToggle, PlanDelete, PlanEdit, PlanSave, PlanRepeat, OpenPlanDir,
    SchedEnable, JobAdd, JobEdit, JobDelete, JobRunNow, TasksInstall, TasksUninstall,
    SettingsSave, OpenTemplates,
    ThemePick(usize), ColorPick(usize), ColorReset(usize), ColorsResetAll, FontSize,
    OpenLogFile,
    Done(Done),
}

pub fn open_path(p: &str) {
    let r = if cfg!(windows) {
        std::process::Command::new("explorer").arg(p).spawn().map(|_| ())
    } else if cfg!(target_os = "macos") {
        std::process::Command::new("open").arg(p).spawn().map(|_| ())
    } else {
        std::process::Command::new("xdg-open").arg(p).spawn().map(|_| ())
    };
    if let Err(e) = r {
        fltk::dialog::alert_default(&format!("Không mở được:\n{p}\n{e}"));
    }
}

fn open_dir(p: std::path::PathBuf) {
    let _ = std::fs::create_dir_all(&p);
    open_path(&p.to_string_lossy());
}

const W: i32 = 1200;
const H: i32 = 760;
const PERIOD_CHOICES: [(&str, &str); 7] = [("day", "Hôm nay"), ("yesterday", "Hôm qua"), ("week", "Tuần này"), ("last_week", "Tuần trước"),
    ("month", "Tháng này"), ("last_month", "Tháng trước"), ("range", "Tùy chọn (từ ngày → đến ngày)")];
const LD_PERIODS: [(&str, &str); 5] = [("week", "Tuần này"), ("last_week", "Tuần trước"), ("month", "Tháng này"), ("last_month", "Tháng trước"), ("year", "Từ đầu năm đến nay")];
const FORMATS: [(&str, &str); 7] = [("xlsx", "Excel (.xlsx)"), ("docx", "Word (.docx)"), ("pdf", "PDF"), ("html", "HTML"), ("md", "Markdown"), ("csv", "CSV"), ("txt", "TXT")];
const HS_FILTERS: [&str; 7] = ["Tất cả", "Đang giải quyết", "Quá hạn", "Đến hạn hôm nay / sắp đến hạn", "Chờ bổ sung", "Đã giải quyết", "Giấy phép sắp hết hiệu lực"];

fn btn(label: &str, s: &app::Sender<Msg>, m: Msg) -> button::Button {
    let mut b = button::Button::default().with_label(label);
    b.emit(s.clone(), m);
    b.clear_visible_focus();
    b
}

fn lbl(text: &str) -> frame::Frame {
    let mut f = frame::Frame::default().with_label(text);
    f.set_align(Align::Left | Align::Inside);
    f
}

pub struct Gui {
    pub cfg: Config,
    pub db: Db,
    s: app::Sender<Msg>,
    win: window::Window,
    tabs: group::Tabs,
    clock: frame::Frame,
    alert: button::Button,
    sched_lbl: frame::Frame,
    status: frame::Frame,
    accents: Vec<button::Button>,
    heads: Vec<frame::Frame>,
    worker: Option<std::thread::JoinHandle<()>>,
    stop: Arc<AtomicBool>,
    last_sched: f64,
    // tổng quan
    g_dash: group::Group,
    tiles: Vec<button::Button>,
    tile_caps: Vec<frame::Frame>,
    ld_period: menu::Choice,
    todo: DataTable,
    by_lv: DataTable,
    dash_upd: frame::Frame,
    // hồ sơ
    g_hoso: group::Group,
    hs: DataTable,
    hs_filter: menu::Choice,
    hs_lv: menu::Choice,
    hs_cb: menu::Choice,
    hs_q: input::Input,
    hs_sum: frame::Frame,
    hs_lv_vals: Vec<String>,
    hs_cb_vals: Vec<String>,
    // quét
    folders: browser::HoldBrowser,
    drives: menu::Choice,
    c_hash: button::CheckButton,
    c_hidden: button::CheckButton,
    c_groups: Vec<button::CheckButton>,
    extra_ext: input::Input,
    hist: DataTable,
    events: DataTable,
    // báo cáo
    g_report: group::Group,
    r_period: menu::Choice,
    r_from: input::Input,
    r_to: input::Input,
    r_fmts: Vec<button::CheckButton>,
    r_scan: button::CheckButton,
    r_sum: button::CheckButton,
    r_cols_info: frame::Frame,
    preview: text::TextBuffer,
    last_paths: Vec<String>,
    // kế hoạch
    plan: crate::planner::Plan,
    p_title: frame::Frame,
    p_tasks: DataTable,
    p_day: menu::Choice,
    p_new: input::Input,
    p_goals: input::MultilineInput,
    p_notes: input::MultilineInput,
    // lịch
    j_enable: button::CheckButton,
    jobs_t: DataTable,
    // cài đặt
    set_inputs: Vec<(String, input::Input)>,
    set_checks: Vec<(String, button::CheckButton)>,
    set_recurring: input::MultilineInput,
    // giao diện
    theme_btns: Vec<button::RadioRoundButton>,
    swatches: Vec<frame::Frame>,
    font_size: misc::Spinner,
    // nhật ký
    log_buf: text::TextBuffer,
    log_view: text::TextDisplay,
}

pub fn run() -> i32 {
    crate::log::enable_queue();
    let a = app::App::default().with_scheme(app::Scheme::Gleam);
    if cfg!(windows) {
        fltk::enums::Font::set_font(Font::Helvetica, "Segoe UI");
        fltk::enums::Font::set_font(Font::HelveticaBold, "Segoe UI Semibold");
    }
    let cfg = Config::load();
    let db = match Db::open_default() {
        Ok(d) => d,
        Err(e) => {
            fltk::dialog::alert_default(&format!("Không mở được dữ liệu KiiScan:\n{e}"));
            return 1;
        }
    };
    theme::apply(&cfg);
    let (s, r) = app::channel::<Msg>();
    let mut g = Gui::build(cfg, db, s.clone());
    g.refresh_all();
    g.tick();
    let s2 = s.clone();
    app::add_timeout3(1.0, move |h| {
        s2.send(Msg::Tick);
        app::repeat_timeout3(1.0, h);
    });
    if std::env::var("KIISCAN_GUI_TEST").is_ok() {
        dialogs::set_test_mode(true);
        let s3 = s.clone();
        app::add_timeout3(0.5, move |_| s3.send(Msg::Close));
    }
    while a.wait() {
        if let Some(m) = r.recv() {
            if let Msg::Close = m {
                if g.confirm_close() {
                    break;
                }
                continue;
            }
            g.handle(m);
        }
    }
    g.stop.store(true, Ordering::Relaxed);
    0
}

impl Gui {
    fn build(cfg: Config, db: Db, s: app::Sender<Msg>) -> Gui {
        let c = theme::cur();
        let mut win = window::Window::default().with_size(W, H).with_label(&format!("KiiScan {} — Quản lý hồ sơ, văn bản, báo cáo & kế hoạch (offline)", env!("CARGO_PKG_VERSION")));
        win.size_range(960, 600, 0, 0);
        let mut root = group::Flex::new(0, 0, W, H, None).column();
        root.set_margin(6);
        root.set_pad(4);
        // ---- thanh trên
        let mut top = group::Flex::default().row();
        let mut clock = frame::Frame::default();
        clock.set_align(Align::Left | Align::Inside);
        clock.set_label_font(Font::HelveticaBold);
        let mut alert = button::Button::default();
        alert.set_frame(FrameType::FlatBox);
        alert.set_label_color(c.bad);
        alert.set_label_font(Font::HelveticaBold);
        alert.emit(s.clone(), Msg::TileFilter(1));
        let mut sched_lbl = frame::Frame::default();
        sched_lbl.set_align(Align::Right | Align::Inside);
        sched_lbl.set_label_font(Font::HelveticaBold);
        top.fixed(&alert, 240);
        top.fixed(&sched_lbl, 200);
        top.end();
        root.fixed(&top, 28);
        let mut tabs = group::Tabs::default();
        let (tx, ty, tw, th) = (6, 38, W - 12, H - 38 - 32);
        tabs.resize(tx, ty, tw, th);
        let inner = (tx, ty + 30, tw, th - 30);
        let mk_group = |label: &str| {
            let mut g = group::Group::new(inner.0, inner.1, inner.2, inner.3, None).with_label(label);
            g.set_label_size(app::font_size());
            g
        };
        let col_in = |g: &group::Group| {
            let mut f = group::Flex::new(g.x() + 6, g.y() + 6, g.w() - 12, g.h() - 12, None).column();
            f.set_pad(6);
            f
        };
        let mut accents = vec![];
        let mut heads = vec![];

        // ================= TỔNG QUAN
        let mut g_dash = mk_group("  Tổng quan  ");
        let mut col = col_in(&g_dash);
        let mut bar = group::Flex::default().row();
        let mut h = lbl("TỔNG QUAN ĐIỀU HÀNH");
        h.set_label_font(Font::HelveticaBold);
        heads.push(h.clone());
        bar.fixed(&h, 210);
        let b = btn("⟳ Làm mới", &s, Msg::DashRefresh);
        bar.fixed(&b, 100);
        let dash_upd = lbl("");
        bar.fixed(&dash_upd, 150);
        frame::Frame::default();
        bar.fixed(&lbl("Kỳ:"), 30);
        let mut ld_period = menu::Choice::default();
        for (_, l) in LD_PERIODS { ld_period.add_choice(l); }
        ld_period.set_value(2);
        bar.fixed(&ld_period, 170);
        let b = btn("LẬP BÁO CÁO LÃNH ĐẠO", &s, Msg::DashReport);
        accents.push(b.clone());
        bar.fixed(&b, 220);
        let b = btn("Sao lưu dữ liệu", &s, Msg::Backup);
        bar.fixed(&b, 140);
        let b = btn("Mở thư mục báo cáo", &s, Msg::OpenReports);
        bar.fixed(&b, 160);
        bar.end();
        col.fixed(&bar, 32);
        let caps = ["Hồ sơ đang giải quyết", "Hồ sơ QUÁ HẠN", "Đến hạn hôm nay / sắp đến hạn", "Chờ doanh nghiệp bổ sung",
            "Đã giải quyết (tháng này)", "Tỷ lệ đúng hạn (tháng này)", "Giấy phép sắp / đã hết hiệu lực", "File mới / sửa hôm nay"];
        let mut tiles = vec![];
        let mut tile_caps = vec![];
        for rowi in 0..2 {
            let mut row = group::Flex::default().row();
            row.set_pad(8);
            for i in 0..4 {
                let idx = rowi * 4 + i;
                let mut cell = group::Flex::default().column();
                cell.set_frame(FrameType::BorderBox);
                cell.set_margin(6);
                let mut num = button::Button::default().with_label("–");
                num.set_frame(FrameType::FlatBox);
                num.set_label_size(app::font_size() + 14);
                num.set_label_font(Font::HelveticaBold);
                num.set_align(Align::Left | Align::Inside);
                num.emit(s.clone(), Msg::TileFilter(idx));
                num.clear_visible_focus();
                let mut cap = lbl(caps[idx]);
                cap.set_label_size(app::font_size() - 1);
                cell.fixed(&cap, 20);
                cell.end();
                tiles.push(num);
                tile_caps.push(cap);
            }
            row.end();
            col.fixed(&row, 76);
        }
        let mut split = group::Flex::default().row();
        split.set_pad(8);
        let mut left = group::Flex::default().column();
        let mut h1 = lbl("Việc cần chỉ đạo (nháy đúp để mở hồ sơ)");
        h1.set_label_font(Font::HelveticaBold);
        heads.push(h1.clone());
        left.fixed(&h1, 22);
        let mut todo = DataTable::new(&["Mức", "Mã hồ sơ", "Tổ chức / DN", "Thủ tục", "Cán bộ", "Hạn", "Tình trạng"], &[0.9, 1.3, 1.6, 2.0, 1.1, 0.9, 1.7]);
        let s2 = s.clone();
        todo.on_activate(move || s2.send(Msg::TodoOpen));
        left.end();
        let mut right = group::Flex::default().column();
        let mut h2 = lbl("Kết quả theo lĩnh vực — tháng này");
        h2.set_label_font(Font::HelveticaBold);
        heads.push(h2.clone());
        right.fixed(&h2, 22);
        let by_lv = DataTable::new(&["Lĩnh vực", "Nhận", "Đã GQ", "Đúng hạn", "Đang GQ", "Quá hạn"], &[2.6, 0.7, 0.7, 0.9, 0.8, 0.8]);
        right.end();
        split.fixed(&right, 470);
        split.end();
        col.end();
        g_dash.end();
        g_dash.resizable(&col);

        // ================= HỒ SƠ
        let mut g_hoso = mk_group("  Hồ sơ cấp phép  ");
        let mut col = col_in(&g_hoso);
        let mut bar = group::Flex::default().row();
        let b = btn("+ TIẾP NHẬN HỒ SƠ", &s, Msg::HsAdd);
        accents.push(b.clone());
        bar.fixed(&b, 170);
        bar.fixed(&btn("Sửa", &s, Msg::HsEdit), 60);
        let mut mb = menu::MenuButton::default().with_label("Chuyển trạng thái");
        for (i, st) in TRANG_THAI.iter().enumerate() {
            let s2 = s.clone();
            mb.add(st, Shortcut::None, menu::MenuFlag::Normal, move |_| s2.send(Msg::HsStatus(i)));
        }
        bar.fixed(&mb, 160);
        bar.fixed(&btn("Xóa", &s, Msg::HsDelete), 60);
        bar.fixed(&btn("Lịch sử", &s, Msg::HsHistory), 80);
        bar.fixed(&btn("Mở thư mục HS", &s, Msg::HsOpenFolder), 120);
        frame::Frame::default();
        bar.fixed(&btn("Nhập Excel/CSV…", &s, Msg::HsImport), 140);
        bar.fixed(&btn("Xuất danh sách…", &s, Msg::HsExport), 140);
        bar.fixed(&btn("Danh mục && ngày nghỉ…", &s, Msg::HsSettings), 180);
        bar.end();
        col.fixed(&bar, 32);
        let mut fl = group::Flex::default().row();
        fl.fixed(&lbl("Lọc:"), 36);
        let mut hs_filter = menu::Choice::default();
        for f in HS_FILTERS { hs_filter.add_choice(f); }
        hs_filter.set_value(0);
        hs_filter.emit(s.clone(), Msg::HsFilter);
        fl.fixed(&hs_filter, 240);
        fl.fixed(&lbl("Lĩnh vực:"), 70);
        let mut hs_lv = menu::Choice::default();
        hs_lv.emit(s.clone(), Msg::HsFilter);
        fl.fixed(&hs_lv, 220);
        fl.fixed(&lbl("Cán bộ:"), 60);
        let mut hs_cb = menu::Choice::default();
        hs_cb.emit(s.clone(), Msg::HsFilter);
        fl.fixed(&hs_cb, 170);
        fl.fixed(&lbl("Tìm:"), 36);
        let mut hs_q = input::Input::default();
        hs_q.set_trigger(CallbackTrigger::Changed);
        hs_q.emit(s.clone(), Msg::HsFilter);
        fl.end();
        col.fixed(&fl, 30);
        let mut hs = DataTable::new(&["Mã hồ sơ", "Tổ chức / DN", "Lĩnh vực", "Thủ tục", "Ngày nhận", "Hạn xử lý", "Trạng thái", "Tình trạng hạn", "Cán bộ", "Số GP"],
            &[1.2, 1.7, 1.2, 2.0, 0.85, 0.85, 1.0, 1.5, 1.0, 0.9]);
        let s2 = s.clone();
        hs.on_activate(move || s2.send(Msg::HsEdit));
        let hs_sum = lbl("");
        col.fixed(&hs_sum, 22);
        col.end();
        g_hoso.end();
        g_hoso.resizable(&col);

        // ================= QUÉT
        let mut g_scan = mk_group("  Thư mục && Quét  ");
        let mut row = group::Flex::new(g_scan.x() + 6, g_scan.y() + 6, g_scan.w() - 12, g_scan.h() - 12, None).row();
        row.set_pad(10);
        let mut left = group::Flex::default().column();
        let mut h3 = lbl("Thư mục / ổ đĩa theo dõi");
        h3.set_label_font(Font::HelveticaBold);
        heads.push(h3.clone());
        left.fixed(&h3, 22);
        let folders = browser::HoldBrowser::default();
        let mut r1 = group::Flex::default().row();
        r1.fixed(&btn("+ Thư mục…", &s, Msg::AddFolder), 110);
        r1.fixed(&btn("Bỏ chọn", &s, Msg::RemoveFolder), 90);
        r1.fixed(&lbl("Ổ đĩa:"), 46);
        let mut drives = menu::Choice::default();
        for d in crate::scanner::list_drives() { drives.add_choice(&d.replace('/', "\\/")); }
        drives.set_value(0);
        r1.fixed(&btn("+ Thêm ổ", &s, Msg::AddDrive), 80);
        r1.end();
        left.fixed(&r1, 30);
        let mut h4 = lbl("Tùy chọn quét");
        h4.set_label_font(Font::HelveticaBold);
        heads.push(h4.clone());
        left.fixed(&h4, 22);
        let mut c_hash = button::CheckButton::default().with_label("So sánh nội dung (hash) — chính xác hơn, chậm hơn");
        c_hash.emit(s.clone(), Msg::ScanOpts);
        left.fixed(&c_hash, 24);
        let mut c_hidden = button::CheckButton::default().with_label("Bỏ qua file/thư mục ẩn && hệ thống");
        c_hidden.emit(s.clone(), Msg::ScanOpts);
        left.fixed(&c_hidden, 24);
        left.fixed(&lbl("Loại file được quét:"), 22);
        let mut gr = group::Flex::default().row();
        let mut c_groups = vec![];
        for (_, l, _) in crate::scanner::FILE_GROUPS.iter() {
            let mut cb = button::CheckButton::default().with_label(l);
            cb.emit(s.clone(), Msg::ScanOpts);
            c_groups.push(cb);
        }
        gr.end();
        left.fixed(&gr, 24);
        left.fixed(&lbl("Đuôi bổ sung (tùy chọn, vd: .pptx .dwg):"), 22);
        let mut extra_ext = input::Input::default();
        extra_ext.set_trigger(CallbackTrigger::Changed);
        extra_ext.emit(s.clone(), Msg::ScanOpts);
        left.fixed(&extra_ext, 28);
        let mut r2 = group::Flex::default().row();
        let b = btn("▶ QUÉT NGAY", &s, Msg::ScanNow);
        accents.push(b.clone());
        r2.fixed(&btn("■ Dừng", &s, Msg::Stop), 90);
        r2.end();
        left.fixed(&r2, 36);
        let mut hint = lbl("Lần quét đầu của mỗi thư mục chỉ lập mốc; từ lần sau sẽ nhận diện file mới / đã sửa / đã xóa.");
        hint.set_label_size(app::font_size() - 2);
        left.fixed(&hint, 20);
        left.end();
        row.fixed(&left, 440);
        let mut right = group::Flex::default().column();
        let mut h5 = lbl("Lịch sử quét (chọn để xem chi tiết)");
        h5.set_label_font(Font::HelveticaBold);
        heads.push(h5.clone());
        right.fixed(&h5, 22);
        let mut hist = DataTable::new(&["Thời gian", "Tổng file", "Mới", "Đã sửa", "Đã xóa", "Nguồn"], &[1.4, 0.8, 0.6, 0.6, 0.6, 1.6]);
        hist.t.set_type(fltk::table::TableRowSelectMode::Single);
        let s2 = s.clone();
        hist.t.set_callback(move |_| s2.send(Msg::ScanSelect));
        right.fixed(&hist.t, 170);
        let mut h6 = lbl("File mới / thay đổi (nháy đúp để mở file)");
        h6.set_label_font(Font::HelveticaBold);
        heads.push(h6.clone());
        right.fixed(&h6, 22);
        let mut events = DataTable::new(&["Thay đổi", "Tên file", "Loại", "Dung lượng", "Đường dẫn"], &[0.7, 2.0, 0.7, 0.7, 3.0]);
        let s2 = s.clone();
        events.on_activate(move || s2.send(Msg::EventOpen));
        right.end();
        row.end();
        g_scan.end();
        g_scan.resizable(&row);

        // ================= BÁO CÁO
        let mut g_report = mk_group("  Báo cáo  ");
        let mut col = col_in(&g_report);
        let mut h7 = lbl("Kỳ báo cáo");
        h7.set_label_font(Font::HelveticaBold);
        heads.push(h7.clone());
        col.fixed(&h7, 22);
        let mut pr = group::Flex::default().row();
        let mut r_period = menu::Choice::default();
        for (_, l) in PERIOD_CHOICES { r_period.add_choice(l); }
        r_period.set_value(0);
        r_period.emit(s.clone(), Msg::ReportPeriod);
        pr.fixed(&r_period, 260);
        pr.fixed(&lbl("Ngày tham chiếu / Từ ngày:"), 190);
        let mut r_from = input::Input::default();
        r_from.set_value(&tu::fmt_date(tu::today()));
        pr.fixed(&r_from, 110);
        pr.fixed(&lbl("Đến ngày:"), 70);
        let mut r_to = input::Input::default();
        r_to.set_value(&tu::fmt_date(tu::today()));
        pr.fixed(&r_to, 110);
        frame::Frame::default();
        pr.end();
        col.fixed(&pr, 30);
        let mut h8 = lbl("Xuất file & nội dung báo cáo");
        h8.set_label_font(Font::HelveticaBold);
        heads.push(h8.clone());
        col.fixed(&h8, 22);
        let mut fr = group::Flex::default().row();
        fr.fixed(&lbl("Định dạng:"), 80);
        let mut r_fmts = vec![];
        for (_, l) in FORMATS {
            let cb = button::CheckButton::default().with_label(l);
            r_fmts.push(cb);
        }
        fr.end();
        col.fixed(&fr, 26);
        let mut or = group::Flex::default().row();
        let r_scan = button::CheckButton::default().with_label("Quét trước khi lập báo cáo");
        or.fixed(&r_scan, 260);
        let r_sum = button::CheckButton::default().with_label("Đọc && tóm tắt nội dung file");
        or.fixed(&r_sum, 260);
        or.fixed(&btn("Chọn cột && mục báo cáo…", &s, Msg::ReportCols), 200);
        let mut r_cols_info = lbl("");
        r_cols_info.set_label_size(app::font_size() - 2);
        or.end();
        col.fixed(&or, 30);
        let mut br = group::Flex::default().row();
        let b = btn("LẬP BÁO CÁO", &s, Msg::ReportMake);
        accents.push(b.clone());
        br.fixed(&b, 160);
        br.fixed(&btn("Mở thư mục báo cáo", &s, Msg::OpenReportDir), 170);
        br.fixed(&btn("Mở file vừa lập", &s, Msg::OpenLastFile), 140);
        frame::Frame::default();
        br.end();
        col.fixed(&br, 34);
        let preview = text::TextBuffer::default();
        let mut pv = text::TextDisplay::default();
        pv.set_buffer(preview.clone());
        pv.wrap_mode(text::WrapMode::AtBounds, 0);
        col.end();
        g_report.end();
        g_report.resizable(&col);

        // ================= KẾ HOẠCH
        let mut g_plan = mk_group("  Kế hoạch tuần  ");
        let mut col = col_in(&g_plan);
        let mut nav = group::Flex::default().row();
        nav.fixed(&btn("◀ Tuần trước", &s, Msg::PlanPrev), 110);
        nav.fixed(&btn("Tuần này", &s, Msg::PlanThis), 90);
        nav.fixed(&btn("Tuần sau ▶", &s, Msg::PlanNext), 100);
        let mut p_title = lbl("");
        p_title.set_label_font(Font::HelveticaBold);
        heads.push(p_title.clone());
        nav.fixed(&btn("Mở thư mục kế hoạch", &s, Msg::OpenPlanDir), 170);
        nav.end();
        col.fixed(&nav, 32);
        let mut p_tasks = DataTable::new(&["Thứ", "Ngày", "Công việc", "Trạng thái", "Nguồn", "Ưu tiên", "Ghi chú / kết quả"], &[0.8, 0.9, 3.0, 0.9, 0.9, 0.7, 2.2]);
        let s2 = s.clone();
        p_tasks.on_activate(move || s2.send(Msg::PlanEdit));
        let mut ar = group::Flex::default().row();
        ar.fixed(&lbl("Thêm việc:"), 76);
        let mut p_day = menu::Choice::default();
        p_day.add_choice("Cả tuần");
        for d in VN_DAYS { p_day.add_choice(d); }
        p_day.set_value(1);
        ar.fixed(&p_day, 120);
        let mut p_new = input::Input::default();
        p_new.set_trigger(CallbackTrigger::EnterKey);
        p_new.emit(s.clone(), Msg::PlanAdd);
        ar.fixed(&btn("Thêm", &s, Msg::PlanAdd), 70);
        ar.fixed(&btn("✓ Xong / chưa", &s, Msg::PlanToggle), 120);
        ar.fixed(&btn("Sửa…", &s, Msg::PlanEdit), 70);
        ar.fixed(&btn("Xóa việc", &s, Msg::PlanDelete), 90);
        ar.end();
        col.fixed(&ar, 30);
        let mut gn = group::Flex::default().row();
        let mut gcol = group::Flex::default().column();
        gcol.fixed(&lbl("Mục tiêu tuần:"), 20);
        let p_goals = input::MultilineInput::default();
        gcol.end();
        let mut ncol = group::Flex::default().column();
        ncol.fixed(&lbl("Ghi chú:"), 20);
        let p_notes = input::MultilineInput::default();
        ncol.end();
        gn.end();
        col.fixed(&gn, 90);
        let mut pb = group::Flex::default().row();
        pb.fixed(&btn("Lưu && xuất kế hoạch", &s, Msg::PlanSave), 180);
        let b = btn("LẶP KẾ HOẠCH SANG TUẦN SAU", &s, Msg::PlanRepeat);
        accents.push(b.clone());
        pb.fixed(&b, 260);
        frame::Frame::default();
        pb.end();
        col.fixed(&pb, 34);
        col.end();
        g_plan.end();
        g_plan.resizable(&col);

        // ================= LỊCH TRÌNH
        let mut g_sched = mk_group("  Lịch trình  ");
        let mut col = col_in(&g_sched);
        let mut j_enable = button::CheckButton::default().with_label("BẬT lịch tự động (khi KiiScan đang mở; lịch lỡ giờ trong ngày sẽ chạy bù)");
        j_enable.emit(s.clone(), Msg::SchedEnable);
        col.fixed(&j_enable, 26);
        let mut jobs_t = DataTable::new(&["Tên lịch", "Công việc", "Thời gian", "Ngày", "Kỳ", "Bật", "Lần tới"], &[1.3, 2.4, 0.9, 1.6, 0.7, 0.5, 1.6]);
        jobs_t.t.set_type(fltk::table::TableRowSelectMode::Single);
        let s2 = s.clone();
        jobs_t.on_activate(move || s2.send(Msg::JobEdit));
        let mut jb = group::Flex::default().row();
        jb.fixed(&btn("+ Thêm lịch", &s, Msg::JobAdd), 110);
        jb.fixed(&btn("Sửa…", &s, Msg::JobEdit), 70);
        jb.fixed(&btn("Xóa", &s, Msg::JobDelete), 70);
        jb.fixed(&btn("Chạy thử ngay", &s, Msg::JobRunNow), 130);
        frame::Frame::default();
        let b = btn("Cài vào Windows Task Scheduler", &s, Msg::TasksInstall);
        accents.push(b.clone());
        jb.fixed(&b, 260);
        jb.fixed(&btn("Gỡ khỏi Task Scheduler", &s, Msg::TasksUninstall), 200);
        jb.end();
        col.fixed(&jb, 34);
        let mut hint = lbl("Task Scheduler chạy lịch cả khi chưa mở KiiScan (lệnh: KiiScan.exe run-job <tên>). Bấm Cài lại sau khi sửa lịch.");
        hint.set_label_size(app::font_size() - 2);
        col.fixed(&hint, 22);
        col.end();
        g_sched.end();
        g_sched.resizable(&col);

        // ================= CÀI ĐẶT
        let mut g_set = mk_group("  Cài đặt && Mẫu  ");
        let mut scroll = group::Scroll::new(g_set.x() + 6, g_set.y() + 6, g_set.w() - 12, g_set.h() - 12, None);
        scroll.set_type(group::ScrollType::Vertical);
        let fields: [(&str, &str); 14] = [("report.title", "Tiêu đề báo cáo"), ("report.author", "Người lập"), ("report.department", "Đơn vị"),
            ("report.name_pattern", "Mẫu tên file báo cáo"), ("report.output_dir", "Thư mục báo cáo"), ("plan.name_pattern", "Mẫu tên file kế hoạch"),
            ("plan.output_dir", "Thư mục kế hoạch"), ("summary.max_sentences", "Số câu tóm tắt"), ("summary.max_keywords", "Số từ khóa"),
            ("report.pdf_font", "Phông PDF (.ttf, trống = tự tìm)"), ("report.pdf_font_size", "Cỡ chữ PDF"), ("report.docx_font", "Phông Word"),
            ("exclude_dirs", "Thư mục bỏ qua (cách nhau dấu phẩy)"), ("plan.formats", "Định dạng kế hoạch (xlsx,docx,pdf…)")];
        let (sx, sy, lw, iw) = (g_set.x() + 16, g_set.y() + 12, 300, 560);
        let mut set_inputs = vec![];
        for (i, (k, l)) in fields.iter().enumerate() {
            let y = sy + i as i32 * 34;
            frame::Frame::new(sx, y, lw, 28, None).with_label(l).with_align(Align::Left | Align::Inside);
            let inp = input::Input::new(sx + lw, y, iw, 28, None);
            set_inputs.push((k.to_string(), inp));
        }
        let mut y = sy + fields.len() as i32 * 34;
        let mut set_checks = vec![];
        for (k, l) in [("summary.enabled", "Đọc && tóm tắt nội dung file khi lập báo cáo"), ("report.overwrite", "Ghi đè báo cáo cùng tên"),
            ("report.include_deleted", "Đưa file đã xóa vào báo cáo"), ("plan.carry_over_unfinished", "Chuyển việc chưa xong sang tuần sau"),
            ("plan.repeat_all_tasks", "Lặp lại cả việc đã xong"), ("plan.include_week_review", "Ghi tổng kết tuần trước vào kế hoạch")] {
            let cb = button::CheckButton::new(sx, y, lw + iw, 26, None).with_label(l);
            set_checks.push((k.to_string(), cb));
            y += 28;
        }
        frame::Frame::new(sx, y + 4, lw + iw, 24, None).with_label("Việc định kỳ hằng tuần — mỗi dòng: thứ | việc  (thứ: mon..sun, * = T2–T6, week = cả tuần)").with_align(Align::Left | Align::Inside);
        let set_recurring = input::MultilineInput::new(sx, y + 30, lw + iw, 110, None);
        y += 150;
        let mut bsave = button::Button::new(sx, y, 160, 32, "Lưu cài đặt");
        bsave.emit(s.clone(), Msg::SettingsSave);
        accents.push(bsave.clone());
        let mut btpl = button::Button::new(sx + 170, y, 260, 32, "Mở thư mục mẫu báo cáo / tóm tắt");
        btpl.emit(s.clone(), Msg::OpenTemplates);
        frame::Frame::new(sx, y + 40, lw + iw, 60, None).with_label(&format!("Dữ liệu lưu tại: {}\nMẫu: data\\templates\\mau_bao_cao.md và mau_tom_tat.txt (dạng {{{{bien}}}}).", data_dir().display()))
            .with_align(Align::Left | Align::Inside | Align::Wrap);
        scroll.end();
        g_set.end();
        g_set.resizable(&scroll);

        // ================= GIAO DIỆN
        let g_theme = mk_group("  Giao diện && màu  ");
        let (gx, gy) = (g_theme.x() + 16, g_theme.y() + 12);
        let mut ht = frame::Frame::new(gx, gy, 300, 24, "Bảng màu có sẵn").with_align(Align::Left | Align::Inside);
        ht.set_label_font(Font::HelveticaBold);
        heads.push(ht);
        let mut theme_btns = vec![];
        for (i, (name, _)) in theme::THEMES.iter().enumerate() {
            let mut rb = button::RadioRoundButton::new(gx, gy + 28 + i as i32 * 28, 220, 26, None).with_label(name);
            rb.emit(s.clone(), Msg::ThemePick(i));
            theme_btns.push(rb);
        }
        let cx = gx + 300;
        let mut hc = frame::Frame::new(cx, gy, 400, 24, "Tự chọn từng màu").with_align(Align::Left | Align::Inside);
        hc.set_label_font(Font::HelveticaBold);
        heads.push(hc);
        let mut swatches = vec![];
        for (i, (_, l)) in theme::COLOR_KEYS.iter().enumerate() {
            let y = gy + 28 + i as i32 * 32;
            let mut sw = frame::Frame::new(cx, y, 90, 26, None);
            sw.set_frame(FrameType::BorderBox);
            swatches.push(sw);
            frame::Frame::new(cx + 100, y, 330, 26, None).with_label(l).with_align(Align::Left | Align::Inside);
            let mut b = button::Button::new(cx + 440, y, 80, 26, "Chọn…");
            b.emit(s.clone(), Msg::ColorPick(i));
            let mut b2 = button::Button::new(cx + 526, y, 90, 26, "Mặc định");
            b2.emit(s.clone(), Msg::ColorReset(i));
        }
        let yb = gy + 28 + theme::COLOR_KEYS.len() as i32 * 32 + 12;
        frame::Frame::new(cx, yb, 100, 28, "Cỡ chữ:").with_align(Align::Left | Align::Inside);
        let mut font_size = misc::Spinner::new(cx + 100, yb, 70, 28, None);
        font_size.set_range(8.0, 20.0);
        font_size.set_step(1.0);
        font_size.emit(s.clone(), Msg::FontSize);
        let mut br = button::Button::new(cx + 190, yb, 200, 28, "Xóa mọi màu tự chọn");
        br.emit(s.clone(), Msg::ColorsResetAll);
        g_theme.end();

        // ================= NHẬT KÝ
        let g_log = mk_group("  Nhật ký  ");
        let mut col = col_in(&g_log);
        let log_buf = text::TextBuffer::default();
        let mut log_view = text::TextDisplay::default();
        log_view.set_buffer(log_buf.clone());
        let mut lb = group::Flex::default().row();
        frame::Frame::default();
        lb.fixed(&btn("Mở file nhật ký đầy đủ", &s, Msg::OpenLogFile), 200);
        lb.end();
        col.fixed(&lb, 32);
        col.end();
        g_log.end();

        tabs.end();
        tabs.auto_layout();
        let mut status = frame::Frame::default();
        status.set_align(Align::Left | Align::Inside);
        status.set_frame(FrameType::FlatBox);
        root.fixed(&status, 24);
        root.end();
        win.end();
        win.resizable(&root);
        win.make_resizable(true);
        let s2 = s.clone();
        win.set_callback(move |_| {
            if app::event() == Event::Close {
                s2.send(Msg::Close);
            }
        });
        win.show();
        let _ = (&mut g_report, &mut g_hoso, &mut g_dash);
        let mut g = Gui {
            cfg, db, s, win, tabs, clock, alert, sched_lbl, status, accents, heads, worker: None, stop: Arc::new(AtomicBool::new(false)), last_sched: 0.0,
            g_dash, tiles, tile_caps, ld_period, todo, by_lv, dash_upd, g_hoso, hs, hs_filter, hs_lv, hs_cb, hs_q, hs_sum, hs_lv_vals: vec![], hs_cb_vals: vec![],
            folders, drives, c_hash, c_hidden, c_groups, extra_ext, hist, events, g_report, r_period, r_from, r_to, r_fmts, r_scan, r_sum, r_cols_info,
            preview, last_paths: vec![], plan: crate::planner::Plan::default(), p_title, p_tasks, p_day, p_new, p_goals, p_notes, j_enable, jobs_t,
            set_inputs, set_checks, set_recurring, theme_btns, swatches, font_size, log_buf, log_view,
        };
        g.load_widgets();
        g.recolor();
        g
    }

    fn set_status(&mut self, s: &str) {
        self.status.set_label(&format!(" {s}"));
    }

    fn busy(&self) -> bool {
        self.worker.as_ref().map(|w| !w.is_finished()).unwrap_or(false)
    }

    /// Chạy việc lâu ở luồng riêng (kết nối CSDL riêng); kết quả gửi về dạng Msg::Done.
    fn spawn<F: FnOnce(Config, Db, Arc<AtomicBool>, app::Sender<Msg>) -> Done + Send + 'static>(&mut self, busy_text: &str, f: F) {
        if self.busy() {
            fltk::dialog::message_default("Đang có tác vụ chạy, vui lòng đợi hoặc bấm Dừng.");
            return;
        }
        self.stop.store(false, Ordering::Relaxed);
        self.set_status(busy_text);
        let cfg = self.cfg.clone();
        let s = self.s.clone();
        let stop = self.stop.clone();
        self.worker = Some(std::thread::spawn(move || {
            let s2 = s.clone();
            let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || match Db::open_default() {
                Ok(db) => f(cfg, db, stop, s2),
                Err(e) => Done::Error(format!("Không mở được CSDL: {e}")),
            }));
            s.send(Msg::Done(res.unwrap_or_else(|_| Done::Error("Lỗi nội bộ khi xử lý (đã ghi nhật ký).".into()))));
            app::awake();
        }));
    }

    fn save_cfg(&mut self) {
        if let Err(e) = self.cfg.save() {
            fltk::dialog::alert_default(&format!("Không lưu được cấu hình: {e}"));
        }
    }

    fn confirm_close(&mut self) -> bool {
        if self.cfg.b("schedule.enabled") && !dialogs::test_mode() {
            return fltk::dialog::choice2_default("Lịch tự động đang bật. Đóng ứng dụng thì lịch trong ứng dụng sẽ dừng (lịch đã cài vào Windows Task Scheduler vẫn chạy).\n\nĐóng?", "Không", "Đóng", "") == Some(1);
        }
        true
    }

    // ------------------------------------------------------------------ nạp dữ liệu lên widget
    fn load_widgets(&mut self) {
        self.folders.clear();
        for f in self.cfg.strs("folders") { self.folders.add(&f.replace('@', "@@")); }
        self.c_hash.set_checked(self.cfg.b("use_hash"));
        self.c_hidden.set_checked(self.cfg.b_or("skip_hidden", true));
        let groups = self.cfg.strs("scan_groups");
        for (i, (k, _, _)) in crate::scanner::FILE_GROUPS.iter().enumerate() { self.c_groups[i].set_checked(groups.iter().any(|g| g == k)); }
        self.extra_ext.set_value(&self.cfg.strs("extra_ext").join(" "));
        let fm = self.cfg.strs("report.formats");
        for (i, (k, _)) in FORMATS.iter().enumerate() { self.r_fmts[i].set_checked(fm.iter().any(|f| f == k)); }
        self.r_scan.set_checked(self.cfg.b_or("report.scan_before_report", true));
        self.r_sum.set_checked(self.cfg.b_or("summary.enabled", true));
        self.update_cols_info();
        self.j_enable.set_checked(self.cfg.b("schedule.enabled"));
        for (k, inp) in self.set_inputs.iter_mut() {
            let v = match self.cfg.get(k) {
                Some(serde_json::Value::Array(a)) => a.iter().filter_map(|x| x.as_str()).collect::<Vec<_>>().join(", "),
                _ => self.cfg.s(k),
            };
            inp.set_value(&v);
        }
        for (k, cb) in self.set_checks.iter_mut() { cb.set_checked(self.cfg.b(k)); }
        let mut rec = vec![];
        for k in DAY_KEYS.iter().chain(["*", "week"].iter()) {
            for t in self.cfg.strs(&format!("plan.recurring.{k}")) { rec.push(format!("{k} | {t}")); }
        }
        self.set_recurring.set_value(&rec.join("\n"));
        let th = self.cfg.s_or("ui.theme", "Sáng");
        for (i, (n, _)) in theme::THEMES.iter().enumerate() { self.theme_btns[i].set_value(*n == th); }
        self.font_size.set_value(self.cfg.i("ui.font_size", 10) as f64);
        let w = tu::week_info(tu::today());
        self.plan = crate::planner::Plan::load_or_create(w.year, w.week);
    }

    fn update_cols_info(&mut self) {
        let cols: Vec<String> = crate::report::active_columns(&self.cfg).iter().map(|k| crate::report::column_label(&self.cfg, k)).collect();
        self.r_cols_info.set_label(&format!("Cột: {}", cols.join(", ")));
    }

    fn recolor(&mut self) {
        let c = theme::apply(&self.cfg);
        for b in self.accents.iter_mut() {
            b.set_color(c.accent);
            b.set_label_color(c.accent_fg);
            b.set_label_font(Font::HelveticaBold);
            b.set_selection_color(table::blend(c.accent, Color::Black, 0.25));
        }
        for h in self.heads.iter_mut() { h.set_label_color(c.accent); }
        self.tabs.set_selection_color(c.accent);
        self.status.set_color(c.header);
        self.alert.set_label_color(c.bad);
        self.sched_lbl.set_label_color(c.accent);
        let styles = [c.accent, c.bad, c.warn, c.accent, c.good, c.good, c.warn, c.accent];
        for (i, t) in self.tiles.iter_mut().enumerate() {
            t.set_label_color(styles[i]);
            t.set_color(c.bg);
        }
        for t in self.tile_caps.iter_mut() { t.set_label_color(c.muted); }
        for (i, sw) in self.swatches.iter_mut().enumerate() {
            let (r, g, b) = theme::parse_hex(&theme::hex_of(&self.cfg, theme::COLOR_KEYS[i].0)).unwrap_or((0, 0, 0));
            sw.set_color(Color::from_rgb(r, g, b));
            sw.set_label(&theme::hex((r, g, b)));
            sw.set_label_color(if (r as u32 * 299 + g as u32 * 587 + b as u32 * 114) / 1000 > 140 { Color::Black } else { Color::White });
        }
        self.log_view.set_color(c.panel);
        self.log_view.set_text_color(c.fg);
        app::redraw();
    }

    pub fn refresh_all(&mut self) {
        self.refresh_dash();
        self.refresh_hoso();
        self.refresh_history();
        self.refresh_plan();
        self.refresh_jobs();
    }

    // ------------------------------------------------------------------ Tổng quan
    fn refresh_dash(&mut self) {
        let today = tu::today();
        let store = Store::new(&self.db, &self.cfg);
        let cb = store.canh_bao(today);
        let (ms, me) = tu::period_range("month", Some(today), None, None);
        let tk = crate::lanhdao::thong_ke(&store, ms, me, today);
        let dang = store.all().iter().filter(|r| !is_done(r.g("trang_thai"))).count();
        let col = crate::report::collect(&self.cfg, &self.db, today, today);
        let vals = [dang.to_string(), cb.qua_han.len().to_string(), format!("{} / {}", cb.hom_nay.len(), cb.sap_han.len()), cb.cho_bo_sung.len().to_string(),
            tk.tong.da_gq.to_string(), tk.tong.rate(), cb.gp.len().to_string(), format!("{} / {}", col.created.len(), col.modified.len())];
        for (i, v) in vals.iter().enumerate() { self.tiles[i].set_label(v); }
        let c = theme::cur();
        let (mut rows, mut colors, mut ids) = (vec![], vec![], vec![]);
        for (list, lvl, color) in [(&cb.qua_han, "QUÁ HẠN", c.bad), (&cb.hom_nay, "Hôm nay", c.warn), (&cb.sap_han, "Sắp đến hạn", c.warn), (&cb.cho_bo_sung, "Chờ bổ sung", c.muted)] {
            for (r, l) in list.iter() {
                rows.push(vec![lvl.into(), r.g("ma_ho_so").into(), r.g("doanh_nghiep").into(), r.g("thu_tuc").into(), r.g("can_bo").into(), vn(r.g("han_xl")), l.clone()]);
                colors.push(Some(color));
                ids.push(r.id);
            }
        }
        for (r, d) in &cb.gp {
            rows.push(vec!["Giấy phép".into(), r.g("ma_ho_so").into(), r.g("doanh_nghiep").into(), format!("GP số {}", r.g("so_giay_phep")), r.g("can_bo").into(),
                vn(r.g("han_giay_phep")), if *d < 0 { format!("Hết hiệu lực {} ngày", -d) } else { format!("Còn {d} ngày hiệu lực") }]);
            colors.push(Some(if *d < 0 { c.bad } else { c.warn }));
            ids.push(r.id);
        }
        self.todo.set(rows, colors, ids);
        let mut lv_rows: Vec<Vec<String>> = tk.by_lv.iter().map(|(k, v)| vec![k.clone(), v.tong.to_string(), v.da_gq.to_string(), v.rate(), v.dang_gq.to_string(), v.dang_qua_han.to_string()]).collect();
        if !lv_rows.is_empty() {
            let t = tk.tong;
            lv_rows.push(vec!["TỔNG CỘNG".into(), t.tong.to_string(), t.da_gq.to_string(), t.rate(), t.dang_gq.to_string(), t.dang_qua_han.to_string()]);
        }
        let n = lv_rows.len();
        self.by_lv.set(lv_rows, vec![None; n], vec![0; n]);
        self.dash_upd.set_label(&format!("cập nhật lúc {}", chrono::Local::now().format("%H:%M")));
        self.alert.set_label(&if cb.qua_han.is_empty() { String::new() } else { format!("⚠ {} hồ sơ quá hạn", cb.qua_han.len()) });
    }

    // ------------------------------------------------------------------ Hồ sơ
    fn refresh_hoso(&mut self) {
        let today = tu::today();
        let store = Store::new(&self.db, &self.cfg);
        let all = store.all();
        let mut lvs: Vec<String> = all.iter().map(|r| r.g("linh_vuc").to_string()).filter(|x| !x.is_empty()).collect();
        lvs.sort();
        lvs.dedup();
        let mut cbs: Vec<String> = all.iter().map(|r| r.g("can_bo").to_string()).filter(|x| !x.is_empty()).chain(self.cfg.strs("hoso.can_bo")).collect();
        cbs.sort();
        cbs.dedup();
        let keep = |ch: &mut menu::Choice, vals: &Vec<String>, old: &Vec<String>| {
            let cur = if ch.value() > 0 { old.get(ch.value() as usize - 1).cloned() } else { None };
            if vals != old {
                ch.clear();
                ch.add_choice("Tất cả");
                for v in vals { ch.add_choice(&v.replace('/', "\\/").replace('&', "&&").replace('_', "\\_")); }
                ch.set_value(cur.and_then(|c| vals.iter().position(|v| *v == c)).map(|i| i as i32 + 1).unwrap_or(0));
            }
        };
        keep(&mut self.hs_lv, &lvs, &self.hs_lv_vals);
        keep(&mut self.hs_cb, &cbs, &self.hs_cb_vals);
        self.hs_lv_vals = lvs;
        self.hs_cb_vals = cbs;
        let lv = if self.hs_lv.value() > 0 { self.hs_lv_vals.get(self.hs_lv.value() as usize - 1).cloned() } else { None };
        let cb = if self.hs_cb.value() > 0 { self.hs_cb_vals.get(self.hs_cb.value() as usize - 1).cloned() } else { None };
        let q = self.hs_q.value().trim().to_lowercase();
        let f = self.hs_filter.value();
        let gp_days = self.cfg.i("hoso.canh_bao_gp_truoc_ngay", 60);
        let c = theme::cur();
        let (mut rows, mut colors, mut ids) = (vec![], vec![], vec![]);
        let (mut dang, mut qua, mut sap) = (0, 0, 0);
        for r in &all {
            let t = store.tinh_trang(r, today);
            let done = is_done(r.g("trang_thai"));
            if !done {
                dang += 1;
                if t.code == Tt::QuaHan { qua += 1; }
                if matches!(t.code, Tt::SapHan | Tt::HomNay) { sap += 1; }
            }
            let ok = match f {
                1 => !done,
                2 => t.code == Tt::QuaHan,
                3 => matches!(t.code, Tt::SapHan | Tt::HomNay),
                4 => r.g("trang_thai") == "Chờ bổ sung",
                5 => done,
                6 => r.d("han_giay_phep").map(|h| (h - today).num_days() <= gp_days).unwrap_or(false),
                _ => true,
            } && lv.as_ref().map(|l| r.g("linh_vuc") == l).unwrap_or(true) && cb.as_ref().map(|x| r.g("can_bo") == x).unwrap_or(true)
                && (q.is_empty() || ["ma_ho_so", "doanh_nghiep", "ma_so_dn", "thu_tuc", "so_giay_phep", "ghi_chu", "linh_vuc", "can_bo"].iter().any(|k| r.g(k).to_lowercase().contains(&q)));
            if !ok { continue; }
            rows.push(vec![r.g("ma_ho_so").into(), r.g("doanh_nghiep").into(), r.g("linh_vuc").into(), r.g("thu_tuc").into(), vn(r.g("ngay_nhan")), vn(r.g("han_xl")),
                r.g("trang_thai").into(), t.label.clone(), r.g("can_bo").into(), r.g("so_giay_phep").into()]);
            colors.push(match t.code { Tt::QuaHan | Tt::TreHan => Some(c.bad), Tt::SapHan | Tt::HomNay => Some(c.warn), Tt::TamDung => Some(c.muted), Tt::TruocHan | Tt::DungHan => Some(c.good), _ => None });
            ids.push(r.id);
        }
        let shown = rows.len();
        self.hs.set(rows, colors, ids);
        self.hs_sum.set_label(&format!("Hiển thị {shown}/{} hồ sơ — đang giải quyết {dang}, quá hạn {qua}, sắp đến hạn {sap}.  Hạn tính theo ngày làm việc (trừ T7, CN, lễ, Tết, nghỉ bù).", all.len()));
    }

    fn hs_changed(&mut self) {
        self.refresh_hoso();
        self.refresh_dash();
    }

    // ------------------------------------------------------------------ Quét
    fn sync_scan_opts(&mut self) {
        let mut f = vec![];
        for i in 1..=self.folders.size() { if let Some(t) = self.folders.text(i) { f.push(t.replace("@@", "@")); } }
        self.cfg.set("folders", json!(f));
        self.cfg.set("use_hash", json!(self.c_hash.is_checked()));
        self.cfg.set("skip_hidden", json!(self.c_hidden.is_checked()));
        let mut groups: Vec<&str> = crate::scanner::FILE_GROUPS.iter().enumerate().filter(|(i, _)| self.c_groups[*i].is_checked()).map(|(_, g)| g.0).collect();
        let exts: Vec<String> = self.extra_ext.value().replace(',', " ").split_whitespace().map(|e| { let e = e.to_lowercase(); if e.starts_with('.') { e } else { format!(".{e}") } }).collect();
        if groups.is_empty() && exts.is_empty() {
            groups = crate::scanner::FILE_GROUPS.iter().map(|g| g.0).collect();
            for c in self.c_groups.iter_mut() { c.set_checked(true); }
        }
        self.cfg.set("scan_groups", json!(groups));
        self.cfg.set("extra_ext", json!(exts));
        self.cfg.set("include_ext", json!([]));
        self.save_cfg();
    }

    fn refresh_history(&mut self) {
        let scans = self.db.recent_scans(30);
        let rows = scans.iter().map(|s| vec![tu::fmt_dt(s.started), s.n_total.to_string(), s.n_new.to_string(), s.n_modified.to_string(), s.n_deleted.to_string(),
            format!("{}{}", s.trigger, if s.baseline { " (có lập mốc)" } else { "" })]).collect();
        let ids = scans.iter().map(|s| s.id).collect();
        let n = scans.len();
        self.hist.set(rows, vec![None; n], ids);
        if n > 0 {
            let _ = self.hist.t.select_row(0, fltk::table::TableRowSelectFlag::Select);
            self.show_scan_events();
        }
    }

    fn show_scan_events(&mut self) {
        let Some(id) = self.hist.first_id() else { return };
        let c = theme::cur();
        let evs = self.db.scan_events(id);
        let rows = evs.iter().map(|e| vec![match e.kind.as_str() { "new" => "Mới", "modified" => "Đã sửa", _ => "Đã xóa" }.to_string(),
            if e.name.is_empty() { std::path::Path::new(&e.path).file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default() } else { e.name.clone() },
            crate::extract::file_type_label(&e.ext), human_size(e.size), e.path.clone()]).collect();
        let colors = evs.iter().map(|e| Some(match e.kind.as_str() { "new" => c.good, "modified" => c.warn, _ => c.bad })).collect();
        let n = evs.len();
        self.events.set(rows, colors, (0..n as i64).collect());
    }

    // ------------------------------------------------------------------ Kế hoạch
    fn refresh_plan(&mut self) {
        let p = &self.plan;
        let start = p.start_date();
        let total = p.tasks.len();
        let done = p.tasks.iter().filter(|t| t.done).count();
        self.p_title.set_label(&format!("KẾ HOẠCH TUẦN {:02}/{} — Thứ Hai {} → Chủ Nhật {}  ({done}/{total} việc xong)", p.week, p.year, tu::fmt_date(start),
            tu::fmt_date(start + chrono::Duration::days(6))));
        let mut idx: Vec<usize> = (0..total).collect();
        idx.sort_by_key(|i| DAY_KEYS.iter().position(|k| *k == p.tasks[*i].day).map(|x| x as i64).unwrap_or(-1));
        let c = theme::cur();
        let rows = idx.iter().map(|i| {
            let t = &p.tasks[*i];
            let di = DAY_KEYS.iter().position(|k| *k == t.day);
            vec![di.map(|d| VN_DAYS[d]).unwrap_or("Cả tuần").to_string(), p.task_date(&t.day).map(tu::fmt_date).unwrap_or_default(), t.title.clone(),
                if t.done { "✓ Đã xong" } else { "Chưa xong" }.into(), crate::planner::source_label(&t.source).into(), t.priority.clone(),
                [t.note.clone(), t.result.clone()].iter().filter(|x| !x.is_empty()).cloned().collect::<Vec<_>>().join(" — ")]
        }).collect();
        let colors = idx.iter().map(|i| if p.tasks[*i].done { Some(c.muted) } else { None }).collect();
        self.p_tasks.set(rows, colors, idx.iter().map(|i| *i as i64).collect());
        self.p_goals.set_value(&p.goals);
        self.p_notes.set_value(&p.notes);
    }

    fn plan_from_inputs(&mut self) {
        self.plan.goals = self.p_goals.value();
        self.plan.notes = self.p_notes.value();
    }

    fn plan_save(&mut self, export: bool) {
        self.plan_from_inputs();
        match crate::planner::save_plan(&self.cfg, &mut self.plan, export) {
            Ok(p) => self.set_status(&format!("Đã lưu kế hoạch tuần {:02}/{} ({} file)", self.plan.week, self.plan.year, p.len())),
            Err(e) => fltk::dialog::alert_default(&format!("Không lưu được kế hoạch: {e}")),
        }
    }

    fn plan_goto(&mut self, d: chrono::NaiveDate) {
        self.plan_save(false);
        let w = tu::week_info(d);
        self.plan = crate::planner::Plan::load_or_create(w.year, w.week);
        self.refresh_plan();
    }

    // ------------------------------------------------------------------ Lịch
    fn refresh_jobs(&mut self) {
        let jobs = self.cfg.arr("schedule.jobs");
        let next = crate::jobs::next_runs(&self.cfg);
        let rows = jobs.iter().map(|j| {
            let name = j["name"].as_str().unwrap_or("").to_string();
            let act = j["action"].as_str().unwrap_or("");
            let days: Vec<String> = j["days"].as_array().map(|a| a.iter().filter_map(|x| x.as_str()).filter_map(|d| DAY_KEYS.iter().position(|k| *k == d)).map(|i| tu::DAY_SHORT[i].to_string()).collect()).unwrap_or_default();
            let t = match j["every_minutes"].as_f64().filter(|v| *v > 0.0) { Some(m) => format!("mỗi {m:.0} phút"), None => j["time"].as_str().unwrap_or("").to_string() };
            vec![name.clone(), crate::jobs::ACTIONS.iter().find(|a| a.0 == act).map(|a| a.1).unwrap_or(act).to_string(), t,
                if days.is_empty() { "Mọi ngày".into() } else { days.join(", ") }, j["period"].as_str().unwrap_or("").into(),
                if j["enabled"].as_bool().unwrap_or(true) { "✓" } else { "—" }.into(), next.iter().find(|x| x.0 == name).map(|x| x.1.clone()).unwrap_or_default()]
        }).collect();
        let n = jobs.len();
        self.jobs_t.set(rows, vec![None; n], (0..n as i64).collect());
    }

    // ------------------------------------------------------------------ xử lý thông điệp
    fn handle(&mut self, m: Msg) {
        match m {
            Msg::Tick => self.tick(),
            Msg::Close => {}
            Msg::DashRefresh => self.refresh_dash(),
            Msg::TileFilter(i) => {
                let f = match i { 0 => 1, 1 => 2, 2 => 3, 3 => 4, 4 => 5, 6 => 6, _ => return };
                self.hs_filter.set_value(f);
                self.hs_lv.set_value(0);
                self.hs_cb.set_value(0);
                self.hs_q.set_value("");
                let _ = self.tabs.set_value(&self.g_hoso);
                self.refresh_hoso();
            }
            Msg::TodoOpen => {
                if let Some(id) = self.todo.first_id() {
                    let _ = self.tabs.set_value(&self.g_hoso);
                    self.edit_hoso(Some(id));
                }
            }
            Msg::DashReport => {
                let i = self.ld_period.value().max(0) as usize;
                let (mut kind, mut start, mut end) = (LD_PERIODS[i].0.to_string(), None, None);
                if kind == "year" {
                    let t = tu::today();
                    kind = "range".into();
                    start = Some(chrono::NaiveDate::from_ymd_opt(chrono::Datelike::year(&t), 1, 1).unwrap());
                    end = Some(t);
                }
                self.spawn("Đang lập báo cáo lãnh đạo…", move |cfg, db, _, _| match crate::lanhdao::build(&cfg, &db, &kind, start, end, None, tu::today()) {
                    Ok(r) => Done::Report { paths: r.paths.iter().map(|p| p.display().to_string()).collect(), warnings: r.warnings, md: r.markdown,
                        status: format!("Đã lập báo cáo lãnh đạo. {}", r.summary), open: true, week: None },
                    Err(e) => Done::Error(e),
                });
            }
            Msg::Backup => self.spawn("Đang sao lưu…", |cfg, _db, _, _| match crate::jobs::make_backup(&cfg, None) {
                Ok(p) => Done::Info(format!("Đã sao lưu dữ liệu: {}", p.display())),
                Err(e) => Done::Error(e),
            }),
            Msg::OpenReports => open_dir(resolve(&self.cfg.s_or("hoso.output_dir", "reports"))),
            Msg::HsAdd => self.edit_hoso(None),
            Msg::HsEdit => {
                match self.hs.first_id() { Some(id) => self.edit_hoso(Some(id)), None => fltk::dialog::message_default("Hãy chọn hồ sơ trong danh sách.") }
            }
            Msg::HsStatus(i) => self.set_hs_status(TRANG_THAI[i]),
            Msg::HsDelete => {
                let ids = self.hs.selected_ids();
                if ids.is_empty() { fltk::dialog::message_default("Hãy chọn hồ sơ trong danh sách."); return; }
                if dialogs::confirm(&format!("Xóa {} hồ sơ? (nội dung được lưu trong nhật ký thay đổi)", ids.len())) {
                    let store = Store::new(&self.db, &self.cfg);
                    for id in ids { store.delete(id); }
                    self.hs_changed();
                }
            }
            Msg::HsHistory => {
                let id = self.hs.first_id();
                dialogs::history_window(&self.db, &self.cfg, id);
            }
            Msg::HsOpenFolder => {
                let Some(id) = self.hs.first_id() else { fltk::dialog::message_default("Hãy chọn hồ sơ trong danh sách."); return };
                let p = Store::new(&self.db, &self.cfg).get(id).map(|r| r.g("thu_muc").to_string()).unwrap_or_default();
                if !p.is_empty() && std::path::Path::new(&p).exists() { open_path(&p) } else { fltk::dialog::message_default("Hồ sơ chưa gắn thư mục (bấm Sửa → Thư mục hồ sơ)."); }
            }
            Msg::HsImport => {
                if let Some(p) = dialogs::pick_file("Chọn file danh sách hồ sơ", "Excel / CSV\t*.{xlsx,xlsm,csv}") {
                    self.import_file(&p);
                }
            }
            Msg::HsExport => {
                if let Some(f) = dialogs::ask_formats() {
                    let ids = { let d = self.hs.d.borrow(); d.ids.clone() };
                    let store = Store::new(&self.db, &self.cfg);
                    let rows: Vec<_> = ids.iter().filter_map(|i| store.get(*i)).collect();
                    match crate::lanhdao::export_list(&self.cfg, &self.db, &rows, &f, tu::today()) {
                        Ok(p) => {
                            self.set_status(&format!("Đã xuất: {}", p.iter().map(|x| x.file_name().unwrap_or_default().to_string_lossy().to_string()).collect::<Vec<_>>().join(", ")));
                            if let Some(first) = p.first() { if !dialogs::test_mode() { open_path(&first.to_string_lossy()); } }
                        }
                        Err(e) => fltk::dialog::alert_default(&e),
                    }
                }
            }
            Msg::HsSettings => {
                match dialogs::hoso_settings(&mut self.cfg) {
                    dialogs::SettingsResult::Saved => { self.save_cfg(); self.hs_changed(); self.set_status("Đã lưu danh mục hồ sơ & ngày nghỉ."); }
                    dialogs::SettingsResult::Backup => self.handle(Msg::Backup),
                    dialogs::SettingsResult::Restore(p) => self.restore(&p),
                    dialogs::SettingsResult::None => {}
                }
            }
            Msg::HsFilter => self.refresh_hoso(),
            Msg::AddFolder => {
                if let Some(d) = dialogs::pick_dir("Chọn thư mục cần theo dõi") {
                    self.folders.add(&d.replace('@', "@@"));
                    self.sync_scan_opts();
                }
            }
            Msg::AddDrive => {
                if let Some(d) = self.drives.choice() {
                    self.folders.add(&d.replace("\\/", "/"));
                    self.sync_scan_opts();
                }
            }
            Msg::RemoveFolder => {
                let v = self.folders.value();
                if v > 0 { self.folders.remove(v); self.sync_scan_opts(); }
            }
            Msg::ScanOpts => self.sync_scan_opts(),
            Msg::ScanNow => {
                self.sync_scan_opts();
                if self.cfg.strs("folders").is_empty() { fltk::dialog::message_default("Hãy thêm ít nhất một thư mục hoặc ổ đĩa."); return; }
                self.spawn("Đang quét…", |cfg, db, stop, s| {
                    let s2 = std::sync::Mutex::new(s);
                    let r = crate::scanner::Scanner::new(&cfg, &db).scan(None, &|m| { if let Ok(x) = s2.lock() { x.send(Msg::Done(Done::Plan(m.to_string()))); } }, &stop, "manual");
                    Done::Scan(r.summary_text())
                });
            }
            Msg::Stop => { self.stop.store(true, Ordering::Relaxed); self.set_status("Đang dừng…"); }
            Msg::ScanSelect => self.show_scan_events(),
            Msg::EventOpen => {
                if let Some(i) = self.events.selected().first().copied() {
                    let p = self.events.row_text(i).get(4).cloned().unwrap_or_default();
                    if std::path::Path::new(&p).exists() { open_path(&p) } else { fltk::dialog::message_default("File không còn tồn tại."); }
                }
            }
            Msg::ReportPeriod => {}
            Msg::ReportCols => {
                if dialogs::columns_dialog(&mut self.cfg) { self.save_cfg(); self.update_cols_info(); }
            }
            Msg::ReportMake => self.make_report(),
            Msg::OpenReportDir => open_dir(resolve(&self.cfg.s_or("report.output_dir", "reports"))),
            Msg::OpenLastFile => {
                let p = [".xlsx", ".pdf", ".docx", ".html"].iter().find_map(|e| self.last_paths.iter().find(|p| p.ends_with(e))).or(self.last_paths.first()).cloned();
                match p { Some(p) => open_path(&p), None => fltk::dialog::message_default("Chưa lập báo cáo nào trong phiên này.") }
            }
            Msg::PlanPrev => { let d = self.plan.start_date() - chrono::Duration::days(7); self.plan_goto(d) }
            Msg::PlanNext => { let d = self.plan.start_date() + chrono::Duration::days(7); self.plan_goto(d) }
            Msg::PlanThis => self.plan_goto(tu::today()),
            Msg::PlanAdd => {
                let t = self.p_new.value();
                if t.trim().is_empty() { return; }
                let day = if self.p_day.value() <= 0 { "" } else { DAY_KEYS[(self.p_day.value() - 1) as usize] };
                self.plan_from_inputs();
                self.plan.add_task(&t, day, "manual", "");
                self.p_new.set_value("");
                self.plan_save(false);
                self.refresh_plan();
            }
            Msg::PlanToggle => {
                for i in self.p_tasks.selected_ids() { if let Some(t) = self.plan.tasks.get_mut(i as usize) { t.done = !t.done; } }
                self.plan_save(false);
                self.refresh_plan();
            }
            Msg::PlanDelete => {
                let mut ids = self.p_tasks.selected_ids();
                if ids.is_empty() || !dialogs::confirm(&format!("Xóa {} việc?", ids.len())) { return; }
                ids.sort();
                for i in ids.into_iter().rev() { if (i as usize) < self.plan.tasks.len() { self.plan.tasks.remove(i as usize); } }
                self.plan_save(false);
                self.refresh_plan();
            }
            Msg::PlanEdit => {
                if let Some(i) = self.p_tasks.first_id() {
                    if let Some(t) = self.plan.tasks.get_mut(i as usize) {
                        if dialogs::edit_task(t) { self.plan_save(false); self.refresh_plan(); }
                    }
                }
            }
            Msg::PlanSave => { self.plan_save(true); }
            Msg::PlanRepeat => {
                self.plan_save(false);
                let d = self.plan.start_date();
                self.spawn("Đang lập kế hoạch tuần sau…", move |cfg, db, _, _| match crate::planner::create_next_week_plan(&cfg, &db, d, None) {
                    Ok((p, paths)) => Done::Report { paths: paths.iter().skip(1).map(|x| x.display().to_string()).collect(), warnings: vec![], md: crate::planner::render_md(&p, &cfg),
                        status: format!("Đã lập kế hoạch tuần {:02}/{} ({} việc)", p.week, p.year, p.tasks.len()), open: false, week: Some((p.year, p.week)) },
                    Err(e) => Done::Error(e),
                });
            }
            Msg::OpenPlanDir => open_dir(resolve(&self.cfg.s_or("plan.output_dir", "plans"))),
            Msg::SchedEnable => { self.cfg.set("schedule.enabled", json!(self.j_enable.is_checked())); self.save_cfg(); }
            Msg::JobAdd => {
                let mut j = json!({"name": "LichMoi", "action": "scan_report", "period": "day", "time": "17:00", "days": ["mon", "tue", "wed", "thu", "fri"], "enabled": true});
                if dialogs::edit_job(&mut j) {
                    let mut jobs = self.cfg.arr("schedule.jobs");
                    jobs.push(j);
                    self.cfg.set("schedule.jobs", json!(jobs));
                    self.save_cfg();
                    self.refresh_jobs();
                }
            }
            Msg::JobEdit => {
                if let Some(i) = self.jobs_t.first_id() {
                    let mut jobs = self.cfg.arr("schedule.jobs");
                    if let Some(j) = jobs.get_mut(i as usize) {
                        if dialogs::edit_job(j) {
                            self.cfg.set("schedule.jobs", json!(jobs));
                            self.save_cfg();
                            self.refresh_jobs();
                        }
                    }
                }
            }
            Msg::JobDelete => {
                if let Some(i) = self.jobs_t.first_id() {
                    let mut jobs = self.cfg.arr("schedule.jobs");
                    if (i as usize) < jobs.len() && dialogs::confirm("Xóa lịch đã chọn?") {
                        jobs.remove(i as usize);
                        self.cfg.set("schedule.jobs", json!(jobs));
                        self.save_cfg();
                        self.refresh_jobs();
                    }
                }
            }
            Msg::JobRunNow => {
                if let Some(i) = self.jobs_t.first_id() {
                    if let Some(j) = self.cfg.arr("schedule.jobs").get(i as usize).cloned() {
                        self.spawn("Đang chạy lịch…", move |cfg, db, _, _| match crate::jobs::run_job(&cfg, &db, &j) { Ok(m) => Done::Info(m), Err(e) => Done::Error(e) });
                    }
                }
            }
            Msg::TasksInstall => { let m = crate::jobs::install_windows_tasks(&self.cfg); dialogs::info(&m); }
            Msg::TasksUninstall => { let m = crate::jobs::uninstall_windows_tasks(&self.cfg); dialogs::info(&m); }
            Msg::SettingsSave => self.save_settings(),
            Msg::OpenTemplates => { crate::config::ensure_templates(); open_dir(data_path("templates/x").parent().unwrap().to_path_buf()) }
            Msg::ThemePick(i) => {
                self.cfg.set("ui.theme", json!(theme::THEMES[i].0));
                self.save_cfg();
                self.recolor();
                self.refresh_all();
            }
            Msg::ColorPick(i) => {
                let key = theme::COLOR_KEYS[i].0;
                let cur = theme::parse_hex(&theme::hex_of(&self.cfg, key)).unwrap_or((0, 0, 0));
                if let Some(c) = dialogs::pick_color(theme::COLOR_KEYS[i].1, cur) {
                    self.cfg.set(&format!("ui.colors.{key}"), json!(theme::hex(c)));
                    self.save_cfg();
                    self.recolor();
                    self.refresh_all();
                }
            }
            Msg::ColorReset(i) => {
                if let Some(serde_json::Value::Object(m)) = self.cfg.0.pointer_mut("/ui/colors") { m.remove(theme::COLOR_KEYS[i].0); }
                self.save_cfg();
                self.recolor();
                self.refresh_all();
            }
            Msg::ColorsResetAll => { self.cfg.set("ui.colors", json!({})); self.save_cfg(); self.recolor(); self.refresh_all(); }
            Msg::FontSize => {
                self.cfg.set("ui.font_size", json!(self.font_size.value() as i64));
                self.save_cfg();
                self.recolor();
                self.todo.redraw(); self.by_lv.redraw(); self.hs.redraw(); self.hist.redraw(); self.events.redraw(); self.p_tasks.redraw(); self.jobs_t.redraw();
                self.refresh_all();
            }
            Msg::OpenLogFile => open_path(&data_path("kiiscan.log").to_string_lossy()),
            Msg::Done(d) => self.done(d),
        }
    }

    fn tick(&mut self) {
        let now = chrono::Local::now();
        self.clock.set_label(&format!("{}  —  {}", tu::vn_full(now.date_naive()), now.format("%H:%M:%S")));
        self.sched_lbl.set_label(if self.cfg.b("schedule.enabled") { "Lịch tự động: BẬT" } else { "Lịch tự động: TẮT" });
        let lines = crate::log::drain();
        if !lines.is_empty() {
            for l in lines { self.log_buf.append(&format!("{l}\n")); }
            let n = self.log_buf.length();
            if n > 400_000 { self.log_buf.remove(0, n - 300_000); }
            let lc = self.log_view.count_lines(0, self.log_buf.length(), true);
            self.log_view.scroll(lc, 0);
        }
        let t = tu::now_ts();
        if self.cfg.b("schedule.enabled") && t - self.last_sched >= 30.0 && !self.busy() {
            self.last_sched = t;
            let cfg = self.cfg.clone();
            let s = self.s.clone();
            self.worker = Some(std::thread::spawn(move || {
                let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| Db::open_default().map(|db| crate::jobs::tick(&cfg, &db)).unwrap_or_default()));
                if let Ok(msgs) = r {
                    if !msgs.is_empty() { s.send(Msg::Done(Done::Info(msgs.join(" | ")))); app::awake(); }
                }
            }));
        }
        if now.second() == 0 && now.minute() % 5 == 0 {
            self.refresh_dash();
        }
    }

    fn done(&mut self, d: Done) {
        match d {
            Done::Plan(p) => { self.set_status(&p); return; } // tiến độ
            Done::Scan(s) => { self.set_status(&s); self.refresh_history(); self.refresh_dash(); }
            Done::Report { paths, warnings, md, status, open, week } => {
                self.set_status(&format!("{status} → {}", paths.iter().map(|p| std::path::Path::new(p).file_name().unwrap_or_default().to_string_lossy().to_string()).collect::<Vec<_>>().join(", ")));
                self.preview.set_text(&md);
                self.last_paths = paths.clone();
                if !warnings.is_empty() { dialogs::info(&format!("Đã lập, nhưng:\n\n{}", warnings.join("\n"))); }
                if open && !dialogs::test_mode() {
                    if let Some(p) = [".xlsx", ".pdf", ".docx"].iter().find_map(|e| paths.iter().find(|p| p.ends_with(e))) { open_path(p); }
                }
                let (y, wk) = week.unwrap_or_else(|| { let w = tu::week_info(self.plan.start_date()); (w.year, w.week) });
                self.plan = crate::planner::Plan::load_or_create(y, wk);
                self.refresh_all();
            }
            Done::Info(m) => { self.set_status(&m); self.refresh_all(); }
            Done::Error(e) => { self.set_status(&format!("Lỗi: {e}")); dialogs::error(&e); }
        }
        self.worker = None;
    }

    fn make_report(&mut self) {
        let i = self.r_period.value().max(0) as usize;
        let kind = PERIOD_CHOICES[i].0.to_string();
        let from = tu::parse_date(&self.r_from.value());
        let to = tu::parse_date(&self.r_to.value());
        if from.is_none() || (kind == "range" && to.is_none()) { dialogs::error("Ngày không hợp lệ (dùng dd/mm/yyyy)."); return; }
        let fmts: Vec<String> = FORMATS.iter().enumerate().filter(|(i, _)| self.r_fmts[*i].is_checked()).map(|(_, f)| f.0.to_string()).collect();
        let fmts = if fmts.is_empty() { vec!["xlsx".to_string()] } else { fmts };
        self.cfg.set("report.formats", json!(fmts));
        self.cfg.set("report.scan_before_report", json!(self.r_scan.is_checked()));
        self.cfg.set("summary.enabled", json!(self.r_sum.is_checked()));
        self.save_cfg();
        let scan_first = self.r_scan.is_checked();
        self.spawn("Đang lập báo cáo…", move |cfg, db, stop, s| {
            if scan_first && !cfg.strs("folders").is_empty() {
                crate::scanner::Scanner::new(&cfg, &db).scan(None, &|_| {}, &stop, "trước báo cáo");
            }
            let s2 = std::sync::Mutex::new(s);
            match crate::report::build_report(&cfg, &db, &kind, from, if kind == "range" { to } else { None }, Some(fmts), &|m| { if let Ok(x) = s2.lock() { x.send(Msg::Done(Done::Plan(m.to_string()))); } }) {
                Ok(r) => Done::Report { paths: r.paths.iter().map(|p| p.display().to_string()).collect(), warnings: r.warnings, md: r.markdown,
                    status: format!("Đã lập báo cáo {}: {} mới, {} sửa, {} xóa", r.label, r.counts.0, r.counts.1, r.counts.2), open: false, week: None },
                Err(e) => Done::Error(e),
            }
        });
    }

    fn edit_hoso(&mut self, id: Option<i64>) {
        if let Some(msg) = dialogs::hoso_form(&self.db, &self.cfg, id) {
            self.set_status(&msg);
            self.hs_changed();
        }
    }

    fn set_hs_status(&mut self, st: &str) {
        let ids = self.hs.selected_ids();
        if ids.is_empty() { fltk::dialog::message_default("Hãy chọn hồ sơ trong danh sách."); return; }
        let store = Store::new(&self.db, &self.cfg);
        for id in &ids {
            let mut data = std::collections::BTreeMap::new();
            data.insert("trang_thai".to_string(), st.to_string());
            if st == "Đã cấp phép" {
                if let Some(r) = store.get(*id) {
                    if r.g("so_giay_phep").is_empty() {
                        if let Some(so) = dialogs::ask_text(&format!("Số giấy phép / GCN cho {} (có thể để trống):", r.g("ma_ho_so")), "") {
                            if !so.trim().is_empty() { data.insert("so_giay_phep".into(), so); }
                        }
                    }
                }
            }
            if let Err(e) = store.save(&data, Some(*id), Some(&format!("Chuyển trạng thái: {st}"))) { dialogs::error(&e); }
        }
        self.set_status(&format!("Đã chuyển {} hồ sơ sang “{st}”.", ids.len()));
        self.hs_changed();
    }

    pub fn import_file(&mut self, p: &str) {
        let store = Store::new(&self.db, &self.cfg);
        match crate::tabular::read_table(std::path::Path::new(p)).and_then(|rows| store.import_rows(&rows)) {
            Ok(r) => {
                let mut msg = format!("Thêm mới {}, cập nhật {}, bỏ qua {} dòng.\nCột nhận ra: {}", r.them, r.cap_nhat, r.bo_qua, r.cot.join(", "));
                if !r.loi.is_empty() { msg += &format!("\n\nLỗi:\n{}", r.loi.iter().take(10).cloned().collect::<Vec<_>>().join("\n")); }
                self.set_status(&format!("Nhập hồ sơ: {}", msg.lines().next().unwrap_or("")));
                dialogs::info(&msg);
                self.hs_changed();
            }
            Err(e) => dialogs::error(&format!("Không nhập được:\n{e}")),
        }
    }

    fn restore(&mut self, p: &str) {
        if !dialogs::confirm("Khôi phục sẽ GHI ĐÈ dữ liệu hiện tại (một bản sao lưu an toàn sẽ được tạo trước). Ứng dụng sẽ đóng sau khi khôi phục. Tiếp tục?") { return; }
        if let Err(e) = crate::jobs::make_backup(&self.cfg, None) { dialogs::error(&format!("Không tạo được bản sao lưu an toàn: {e}")); return; }
        // đóng CSDL trước khi ghi đè
        let tmp = std::env::temp_dir().join("kiiscan_tmp_restore.db");
        let old = std::mem::replace(&mut self.db, match Db::open(&tmp) { Ok(d) => d, Err(e) => { dialogs::error(&e.to_string()); return; } });
        drop(old);
        match crate::jobs::restore_backup(std::path::Path::new(p)) {
            Ok(n) => { dialogs::info(&format!("Đã khôi phục {n} file. Hãy mở lại KiiScan.")); std::process::exit(0); }
            Err(e) => dialogs::error(&format!("Khôi phục lỗi: {e}")),
        }
    }

    fn save_settings(&mut self) {
        for (k, inp) in &self.set_inputs {
            let v = inp.value();
            let val = if matches!(self.cfg.get(k), Some(serde_json::Value::Array(_))) || k == "exclude_dirs" || k == "plan.formats" {
                json!(v.split(',').map(|x| x.trim()).filter(|x| !x.is_empty()).collect::<Vec<_>>())
            } else if matches!(self.cfg.get(k), Some(serde_json::Value::Number(_))) {
                match v.trim().parse::<i64>() { Ok(n) => json!(n), Err(_) => { dialogs::error(&format!("Giá trị số không hợp lệ: {v}")); return; } }
            } else { json!(v) };
            self.cfg.set(k, val);
        }
        for (k, cb) in &self.set_checks { self.cfg.set(k, json!(cb.is_checked())); }
        let mut rec = serde_json::Map::new();
        for k in DAY_KEYS.iter().chain(["*", "week"].iter()) { rec.insert(k.to_string(), json!([])); }
        for line in self.set_recurring.value().lines() {
            if let Some((k, t)) = line.split_once('|') {
                let k = k.trim().to_lowercase();
                if let Some(serde_json::Value::Array(a)) = rec.get_mut(&k) { if !t.trim().is_empty() { a.push(json!(t.trim())); } }
            }
        }
        self.cfg.set("plan.recurring", serde_json::Value::Object(rec));
        self.save_cfg();
        self.set_status("Đã lưu cài đặt.");
    }
}

use chrono::Timelike;

// ------------------------------------------------------------------ tự kiểm thử giao diện (dùng cho CI / kiểm tra máy)
fn pump(g: &mut Gui, r: &app::Receiver<Msg>, secs: f64) {
    let t = std::time::Instant::now();
    while t.elapsed().as_secs_f64() < secs {
        let _ = app::wait_for(0.02);
        while let Some(m) = r.recv() {
            if !matches!(m, Msg::Close) {
                g.handle(m);
            }
        }
    }
}

fn wait_worker(g: &mut Gui, r: &app::Receiver<Msg>) {
    let t = std::time::Instant::now();
    while g.busy() && t.elapsed().as_secs() < 120 {
        pump(g, r, 0.05);
    }
    pump(g, r, 0.3);
}

fn save_bmp(path: &std::path::Path, w: i32, h: i32, rgb: &[u8]) -> std::io::Result<()> {
    let row = ((w * 3 + 3) / 4 * 4) as usize;
    let size = 54 + row * h as usize;
    let mut out = Vec::with_capacity(size);
    out.extend(b"BM");
    out.extend((size as u32).to_le_bytes());
    out.extend([0u8; 4]);
    out.extend(54u32.to_le_bytes());
    out.extend(40u32.to_le_bytes());
    out.extend(w.to_le_bytes());
    out.extend(h.to_le_bytes());
    out.extend(1u16.to_le_bytes());
    out.extend(24u16.to_le_bytes());
    out.extend([0u8; 24]);
    for y in (0..h as usize).rev() {
        let line = &rgb[y * w as usize * 3..(y + 1) * w as usize * 3];
        for px in line.chunks(3) {
            out.extend([px[2], px[1], px[0]]);
        }
        out.extend(vec![0u8; row - w as usize * 3]);
    }
    std::fs::write(path, out)
}

fn shot(g: &mut Gui, r: &app::Receiver<Msg>, out: &std::path::Path, name: &str, log: &mut Vec<String>) {
    pump(g, r, 0.4);
    g.win.make_current();
    match fltk::draw::capture_window(&mut g.win) {
        Ok(img) => {
            let p = out.join(format!("{name}.bmp"));
            let _ = save_bmp(&p, img.data_w(), img.data_h(), &img.to_rgb_data());
            log.push(format!("ảnh {name}: {}", g.status.label()));
        }
        Err(e) => log.push(format!("không chụp được {name}: {e}")),
    }
}

/// Mở giao diện, lần lượt chạy các chức năng chính, chụp ảnh từng tab rồi thoát. Mã thoát 0 = đạt.
pub fn selftest(out_dir: &str) -> i32 {
    crate::log::enable_queue();
    dialogs::set_test_mode(true);
    let _a = app::App::default().with_scheme(app::Scheme::Gleam);
    if cfg!(windows) {
        Font::set_font(Font::Helvetica, "Segoe UI");
        Font::set_font(Font::HelveticaBold, "Segoe UI Semibold");
    }
    let out = std::path::PathBuf::from(out_dir);
    let _ = std::fs::create_dir_all(&out);
    let cfg = Config::load();
    let Ok(db) = Db::open_default() else { return 3 };
    theme::apply(&cfg);
    let (s, r) = app::channel::<Msg>();
    let mut g = Gui::build(cfg, db, s);
    g.refresh_all();
    g.tick();
    let mut log = vec![];
    let mut errors = vec![];
    let mut check = |g: &Gui, what: &str, errors: &mut Vec<String>| {
        let st = g.status.label();
        if st.contains("Lỗi") { errors.push(format!("{what}: {st}")); }
    };
    shot(&mut g, &r, &out, "00_tong_quan", &mut log);
    let tabs: Vec<group::Group> = (0..g.tabs.children()).filter_map(|i| g.tabs.child(i)).map(|w| unsafe { w.into_widget::<group::Group>() }).collect();
    let _ = g.tabs.set_value(&tabs[1]);
    let before = Store::new(&g.db, &g.cfg).all().len();
    g.handle(Msg::HsAdd);
    let after = Store::new(&g.db, &g.cfg).all().len();
    if after != before + 1 { errors.push(format!("Tiếp nhận hồ sơ từ giao diện không lưu được ({before} -> {after})")); }
    shot(&mut g, &r, &out, "01_ho_so", &mut log);
    g.handle(Msg::TileFilter(1));
    shot(&mut g, &r, &out, "02_ho_so_loc_qua_han", &mut log);
    g.hs_filter.set_value(0);
    g.refresh_hoso();
    let _ = g.tabs.set_value(&tabs[2]);
    if !g.cfg.strs("folders").is_empty() {
        g.handle(Msg::ScanNow);
        wait_worker(&mut g, &r);
        check(&g, "Quét", &mut errors);
    }
    shot(&mut g, &r, &out, "03_quet", &mut log);
    let _ = g.tabs.set_value(&tabs[3]);
    g.handle(Msg::ReportMake);
    wait_worker(&mut g, &r);
    check(&g, "Báo cáo", &mut errors);
    if g.last_paths.is_empty() { errors.push("Lập báo cáo từ giao diện không tạo file".into()); }
    shot(&mut g, &r, &out, "04_bao_cao", &mut log);
    let _ = g.tabs.set_value(&tabs[4]);
    g.handle(Msg::PlanRepeat);
    wait_worker(&mut g, &r);
    check(&g, "Kế hoạch", &mut errors);
    shot(&mut g, &r, &out, "05_ke_hoach", &mut log);
    for (i, name) in [(5, "06_lich_trinh"), (6, "07_cai_dat"), (7, "08_giao_dien"), (8, "09_nhat_ky")] {
        let _ = g.tabs.set_value(&tabs[i]);
        shot(&mut g, &r, &out, name, &mut log);
    }
    let _ = g.tabs.set_value(&tabs[0]);
    g.handle(Msg::DashReport);
    wait_worker(&mut g, &r);
    check(&g, "Báo cáo lãnh đạo", &mut errors);
    let old_theme = g.cfg.s_or("ui.theme", "Sáng");
    for (i, (name, _)) in theme::THEMES.iter().enumerate() {
        if ["Tối", "Xanh lá", "Tương phản cao"].contains(name) {
            g.handle(Msg::ThemePick(i));
            let _ = g.tabs.set_value(&tabs[if *name == "Xanh lá" { 1 } else { 0 }]);
            shot(&mut g, &r, &out, &format!("10_mau_{}", crate::hanhchinh::fold(name).replace(' ', "_")), &mut log);
        }
    }
    if let Some(i) = theme::THEMES.iter().position(|t| t.0 == old_theme) { g.handle(Msg::ThemePick(i)); }
    let _ = dialogs::columns_dialog(&mut g.cfg.clone());
    let _ = dialogs::hoso_settings(&mut g.cfg.clone());
    let mut res = log.clone();
    res.extend(errors.iter().map(|e| format!("LỖI: {e}")));
    let _ = std::fs::write(out.join("gui_selftest.txt"), res.join("\n"));
    for l in &res { println!("{l}"); }
    if errors.is_empty() { println!("GUI SELFTEST OK"); 0 } else { 1 }
}
