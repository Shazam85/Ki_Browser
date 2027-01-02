//! Hộp thoại: hồ sơ (tiếp nhận / sửa), danh mục & ngày nghỉ, chọn cột báo cáo, sửa việc, sửa lịch, lịch sử, chọn file / màu.
use super::table::DataTable;
use crate::config::Config;
use crate::db::Db;
use crate::hoso::{label, to_iso, vn, Store, KENH, THU_TUC_MAU, TRANG_THAI, UU_TIEN};
use crate::timeutil as tu;
use fltk::{app, button, dialog, enums::*, frame, group, input, menu, prelude::*, window};
use serde_json::{json, Value};
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, Ordering};

static TEST: AtomicBool = AtomicBool::new(false);

pub fn set_test_mode(on: bool) {
    TEST.store(on, Ordering::Relaxed);
}

pub fn test_mode() -> bool {
    TEST.load(Ordering::Relaxed)
}

pub fn info(msg: &str) {
    crate::log::info(msg);
    if !test_mode() {
        dialog::message_default(msg);
    }
}

pub fn error(msg: &str) {
    crate::log::warn(msg);
    if !test_mode() {
        dialog::alert_default(msg);
    }
}

pub fn confirm(msg: &str) -> bool {
    test_mode() || dialog::choice2_default(msg, "Không", "Đồng ý", "") == Some(1)
}

pub fn ask_text(msg: &str, def: &str) -> Option<String> {
    if test_mode() { return None; }
    dialog::input_default(msg, def)
}

pub fn pick_file(title: &str, filter: &str) -> Option<String> {
    let mut d = dialog::NativeFileChooser::new(dialog::NativeFileChooserType::BrowseFile);
    d.set_title(title);
    d.set_filter(filter);
    d.show();
    let p = d.filename();
    if p.as_os_str().is_empty() { None } else { Some(p.to_string_lossy().to_string()) }
}

pub fn pick_dir(title: &str) -> Option<String> {
    let mut d = dialog::NativeFileChooser::new(dialog::NativeFileChooserType::BrowseDir);
    d.set_title(title);
    d.show();
    let p = d.filename();
    if p.as_os_str().is_empty() { None } else { Some(crate::db::normpath(&p.to_string_lossy())) }
}

pub fn pick_color(name: &str, cur: (u8, u8, u8)) -> Option<(u8, u8, u8)> {
    let c = dialog::color_chooser_with_default(name, dialog::ColorMode::Byte, cur);
    if c == cur { None } else { Some(c) }
}

fn modal(w: i32, h: i32, title: &str) -> window::Window {
    let mut win = window::Window::default().with_size(w, h).with_label(title);
    win.make_modal(true);
    win
}

fn run_modal(win: &mut window::Window) {
    win.end();
    win.show();
    if test_mode() {
        app::wait_for(0.05).ok();
        return;
    }
    while win.shown() {
        app::wait();
    }
}

fn accent(b: &mut button::Button) {
    let c = super::theme::cur();
    b.set_color(c.accent);
    b.set_label_color(c.accent_fg);
    b.set_label_font(Font::HelveticaBold);
}

pub fn ask_formats() -> Option<Vec<String>> {
    if test_mode() { return Some(vec!["xlsx".into()]); }
    let mut win = modal(320, 180, "Xuất danh sách hồ sơ");
    frame::Frame::new(12, 8, 300, 26, "Xuất danh sách đang hiển thị ra:").with_align(Align::Left | Align::Inside);
    let checks: Vec<button::CheckButton> = ["Excel (.xlsx)", "Word (.docx)", "PDF"].iter().enumerate()
        .map(|(i, l)| { let mut c = button::CheckButton::new(24, 38 + i as i32 * 28, 200, 26, None).with_label(l); c.set_checked(i == 0); c }).collect();
    let res = Rc::new(RefCell::new(None));
    let mut ok = button::Button::new(110, 136, 100, 32, "Xuất");
    accent(&mut ok);
    let (r, cs, mut w) = (res.clone(), checks.clone(), win.clone());
    ok.set_callback(move |_| {
        let f: Vec<String> = ["xlsx", "docx", "pdf"].iter().zip(cs.iter()).filter(|(_, c)| c.is_checked()).map(|(f, _)| f.to_string()).collect();
        *r.borrow_mut() = Some(f);
        w.hide();
    });
    run_modal(&mut win);
    let out = res.borrow().clone().filter(|f| !f.is_empty());
    out
}

// ------------------------------------------------------------------ hồ sơ
pub fn hoso_form(db: &Db, cfg: &Config, id: Option<i64>) -> Option<String> {
    let store = Store::new(db, cfg);
    let old = id.and_then(|i| store.get(i));
    let title = match &old { Some(r) => format!("Sửa hồ sơ {}", r.g("ma_ho_so")), None => "Tiếp nhận hồ sơ mới".into() };
    let mut win = modal(980, 560, &title);
    let thu_tuc: Vec<String> = store.thu_tuc_list().into_iter().map(|t| t.0).collect();
    let mut can_bo: Vec<String> = cfg.strs("hoso.can_bo");
    can_bo.extend(store.all().iter().map(|r| r.g("can_bo").to_string()).filter(|x| !x.is_empty()));
    can_bo.sort();
    can_bo.dedup();
    let mut lvs: Vec<String> = crate::hanhchinh::LINH_VUC.iter().map(|x| x.0.to_string()).chain(store.thu_tuc_list().into_iter().map(|t| t.1).filter(|x| !x.is_empty())).collect();
    lvs.sort();
    lvs.dedup();
    let layout: [(&str, u8); 18] = [("ma_ho_so", 0), ("doanh_nghiep", 0), ("ma_so_dn", 0), ("thu_tuc", 1), ("linh_vuc", 2), ("kenh", 3), ("uu_tien", 4),
        ("ngay_nhan", 5), ("so_ngay", 0), ("han_xl", 5), ("trang_thai", 6), ("can_bo", 7), ("ngay_hoan_thanh", 5), ("so_giay_phep", 0), ("ngay_cap", 5),
        ("han_giay_phep", 5), ("thu_muc", 8), ("ghi_chu", 0)];
    let today = tu::iso(tu::today());
    let mut inputs: BTreeMap<&'static str, input::Input> = BTreeMap::new();
    for (i, (k, kind)) in layout.iter().enumerate() {
        let (cx, cy) = (12 + (i as i32 % 2) * 480, 12 + (i as i32 / 2) * 44);
        frame::Frame::new(cx, cy, 160, 30, None).with_label(&format!("{}:", label(k))).with_align(Align::Left | Align::Inside);
        let iw = if *kind == 8 { 220 } else { 290 };
        let mut inp = input::Input::new(cx + 165, cy, iw, 30, None);
        let mut v = old.as_ref().map(|r| r.g(k).to_string()).unwrap_or_default();
        if old.is_none() {
            v = match *k { "ngay_nhan" => today.clone(), "kenh" => KENH[0].into(), "uu_tien" => UU_TIEN[0].into(), "trang_thai" => TRANG_THAI[0].into(), "ma_ho_so" => store.new_code(&today), _ => v };
        }
        if crate::hoso::DATE_FIELDS.contains(k) { v = vn(&v); }
        inp.set_value(&v);
        let opts: Vec<String> = match kind {
            1 => thu_tuc.clone(), 2 => lvs.clone(), 3 => KENH.iter().map(|s| s.to_string()).collect(), 4 => UU_TIEN.iter().map(|s| s.to_string()).collect(),
            6 => TRANG_THAI.iter().map(|s| s.to_string()).collect(), 7 => can_bo.clone(), _ => vec![],
        };
        if !opts.is_empty() {
            let mut mb = menu::MenuButton::new(cx + 165 + iw + 2, cy, 26, 30, "▾");
            for o in opts {
                let mut tgt = inp.clone();
                let val = o.clone();
                mb.add(&o.replace('/', "\\/").replace('&', "&&").replace('_', "\\_"), Shortcut::None, menu::MenuFlag::Normal, move |_| {
                    tgt.set_value(&val);
                    tgt.do_callback();
                });
            }
        }
        if *kind == 5 {
            frame::Frame::new(cx + 165 + iw + 2, cy, 90, 30, "dd/mm/yyyy").with_align(Align::Left | Align::Inside).set_label_size(app::font_size() - 3);
        }
        if *kind == 8 {
            let mut b = button::Button::new(cx + 165 + iw + 4, cy, 70, 30, "Chọn…");
            let mut tgt = inp.clone();
            b.set_callback(move |_| if let Some(d) = pick_dir("Thư mục hồ sơ") { tgt.set_value(&d) });
        }
        inputs.insert(k, inp);
    }
    let mut info = frame::Frame::new(12, 410, 950, 30, None).with_align(Align::Left | Align::Inside);
    info.set_label_color(super::theme::cur().accent);
    info.set_label_font(Font::HelveticaBold);
    let cal = std::rc::Rc::new(crate::calendar::Calendar::new(cfg));
    let thu_list: Vec<(String, String, i64)> = store.thu_tuc_list();
    let recalc = {
        let (nhan, so, han0, info0, cal) = (inputs["ngay_nhan"].clone(), inputs["so_ngay"].clone(), inputs["han_xl"].clone(), info.clone(), cal.clone());
        move |set: bool| {
            let (mut han, mut info) = (han0.clone(), info0.clone());
            let n = so.value().trim().parse::<i64>().ok();
            match (tu::parse_date(&nhan.value()), n) {
                (Some(d), Some(n)) => {
                    let h = cal.add_working_days(d, n);
                    if set { han.set_value(&tu::fmt_date(h)); }
                    let shown = tu::parse_date(&han.value()).unwrap_or(h);
                    info.set_label(&format!("Hạn xử lý: {} — {n} ngày làm việc kể từ ngày sau ngày nhận (đã trừ T7, CN, lễ, Tết).", tu::vn_full(shown)));
                }
                _ => info.set_label("Nhập ngày nhận và thời hạn (ngày làm việc) để tự tính hạn xử lý."),
            }
        }
    };
    let recalc = Rc::new(recalc);
    {
        let r = recalc.clone();
        let mut a = inputs["ngay_nhan"].clone();
        a.set_trigger(CallbackTrigger::Changed);
        a.set_callback(move |_| r(true));
        let r = recalc.clone();
        let mut b = inputs["so_ngay"].clone();
        b.set_trigger(CallbackTrigger::Changed);
        b.set_callback(move |_| r(true));
        let r = recalc.clone();
        let (mut tt, mut lv, mut so) = (inputs["thu_tuc"].clone(), inputs["linh_vuc"].clone(), inputs["so_ngay"].clone());
        let tl = thu_list.clone();
        tt.set_trigger(CallbackTrigger::Changed);
        let tt2 = tt.clone();
        tt.set_callback(move |_| {
            if let Some(t) = tl.iter().find(|t| t.0 == tt2.value()) {
                if !t.1.is_empty() { lv.set_value(&t.1); }
                so.set_value(&t.2.to_string());
                r(true);
            }
        });
    }
    recalc(old.is_none() && inputs["han_xl"].value().is_empty());
    let result: Rc<RefCell<Option<String>>> = Rc::new(RefCell::new(None));
    let mut bsave = button::Button::new(720, 500, 130, 36, "Lưu hồ sơ");
    accent(&mut bsave);
    let mut bcancel = button::Button::new(860, 500, 100, 36, "Hủy");
    let mut w2 = win.clone();
    bcancel.set_callback(move |_| w2.hide());
    let cfg2 = cfg.clone();
    let dbp = db.path.clone();
    let (res, ins, mut w3) = (result.clone(), inputs.clone(), win.clone());
    bsave.set_callback(move |_| {
        let data: BTreeMap<String, String> = ins.iter().map(|(k, v)| (k.to_string(), v.value().trim().to_string())).collect();
        for k in crate::hoso::DATE_FIELDS {
            let v = &data[k];
            if !v.is_empty() && to_iso(v).is_empty() { error(&format!("{} không hợp lệ: “{v}” (dùng dd/mm/yyyy)", label(k))); return; }
        }
        if data["doanh_nghiep"].is_empty() && data["thu_tuc"].is_empty() { error("Cần nhập Tổ chức / Doanh nghiệp hoặc Thủ tục."); return; }
        let Ok(db) = Db::open(&dbp) else { error("Không mở được CSDL"); return };
        let store = Store::new(&db, &cfg2);
        if let Some(o) = store.get_by_code(&data["ma_ho_so"]) {
            if Some(o.id) != id { error(&format!("Mã hồ sơ {} đã tồn tại.", data["ma_ho_so"])); return; }
        }
        match store.save(&data, id, None) {
            Ok(nid) => {
                let r = store.get(nid).unwrap_or_default();
                *res.borrow_mut() = Some(format!("Đã lưu hồ sơ {} — hạn {} ({})", r.g("ma_ho_so"), vn(r.g("han_xl")), store.tinh_trang(&r, tu::today()).label));
                w3.hide();
            }
            Err(e) => error(&e),
        }
    });
    if test_mode() {
        // kiểm thử tự động: điền sẵn và lưu
        if old.is_none() {
            inputs["doanh_nghiep"].clone().set_value("Công ty Kiểm Thử Giao Diện");
            let mut t = inputs["thu_tuc"].clone();
            t.set_value(THU_TUC_MAU[0].0);
            t.do_callback();
        }
        win.end();
        win.show();
        app::wait_for(0.05).ok();
        bsave.do_callback();
    } else {
        run_modal(&mut win);
    }
    let r = result.borrow().clone();
    r
}

pub fn history_window(db: &Db, cfg: &Config, id: Option<i64>) {
    let store = Store::new(db, cfg);
    let title = match id.and_then(|i| store.get(i)) { Some(r) => format!("Lịch sử thay đổi — {}", r.g("ma_ho_so")), None => "Lịch sử thay đổi hồ sơ (toàn bộ)".into() };
    let mut win = window::Window::default().with_size(1000, 480).with_label(&title);
    let mut col = group::Flex::new(6, 6, 988, 468, None).column();
    let mut t = DataTable::new(&["Thời gian", "Mã hồ sơ", "Người", "Thao tác", "Nội dung"], &[1.0, 1.1, 0.8, 1.1, 5.0]);
    col.end();
    win.end();
    win.resizable(&col);
    let h = store.history(id, 1000);
    let n = h.len();
    t.set(h.into_iter().map(|(ts, ma, who, act, c)| vec![tu::fmt_dt(ts), ma, who, act, c]).collect(), vec![None; n], vec![0; n]);
    win.show();
    if test_mode() { app::wait_for(0.05).ok(); win.hide(); }
}

pub enum SettingsResult {
    None,
    Saved,
    Backup,
    Restore(String),
}

pub fn hoso_settings(cfg: &mut Config) -> SettingsResult {
    let mut win = modal(900, 620, "Danh mục thủ tục, cán bộ và ngày nghỉ");
    let mut tabs = group::Tabs::new(8, 8, 884, 550, None);
    let g1 = group::Group::new(8, 38, 884, 520, "  Thủ tục && thời hạn  ");
    frame::Frame::new(18, 44, 860, 40, "Mỗi dòng: Tên thủ tục | Lĩnh vực | Thời hạn (ngày làm việc). Danh mục gợi ý — hãy đối chiếu quy định hiện hành của cơ quan.")
        .with_align(Align::Left | Align::Inside | Align::Wrap);
    let mut t_tt = input::MultilineInput::new(18, 88, 860, 420, None);
    let cur: Vec<String> = { let v = cfg.arr("hoso.thu_tuc"); if v.is_empty() { THU_TUC_MAU.iter().map(|(a, b, c)| format!("{a} | {b} | {c}")).collect() }
        else { v.iter().map(|t| format!("{} | {} | {}", t["ten"].as_str().unwrap_or(""), t["linh_vuc"].as_str().unwrap_or(""), t["so_ngay"].as_i64().unwrap_or(0))).collect() } };
    t_tt.set_value(&cur.join("\n"));
    let mut breset = button::Button::new(658, 516, 220, 30, "Khôi phục danh mục gợi ý");
    let mut tt2 = t_tt.clone();
    breset.set_callback(move |_| tt2.set_value(&THU_TUC_MAU.iter().map(|(a, b, c)| format!("{a} | {b} | {c}")).collect::<Vec<_>>().join("\n")));
    g1.end();
    let g2 = group::Group::new(8, 38, 884, 520, "  Cán bộ && cảnh báo  ");
    frame::Frame::new(18, 44, 500, 26, "Danh sách cán bộ thụ lý (mỗi dòng một người):").with_align(Align::Left | Align::Inside);
    let mut t_cb = input::MultilineInput::new(18, 72, 500, 200, None);
    t_cb.set_value(&cfg.strs("hoso.can_bo").join("\n"));
    frame::Frame::new(18, 284, 420, 30, "Cảnh báo “sắp đến hạn” khi còn ≤ (ngày làm việc):").with_align(Align::Left | Align::Inside);
    let mut warn = input::IntInput::new(440, 284, 70, 30, None);
    warn.set_value(&cfg.i("hoso.canh_bao_truoc_ngay", 2).to_string());
    frame::Frame::new(18, 320, 420, 30, "Cảnh báo giấy phép sắp hết hiệu lực trước (ngày):").with_align(Align::Left | Align::Inside);
    let mut gp = input::IntInput::new(440, 320, 70, 30, None);
    gp.set_value(&cfg.i("hoso.canh_bao_gp_truoc_ngay", 60).to_string());
    let mut pause = button::CheckButton::new(18, 358, 700, 28, "Không tính thời gian chờ doanh nghiệp bổ sung hồ sơ vào hạn xử lý");
    pause.set_checked(cfg.b_or("hoso.dung_dong_ho_khi_bo_sung", true));
    frame::Frame::new(18, 394, 240, 30, "Tiền tố mã hồ sơ tự sinh:").with_align(Align::Left | Align::Inside);
    let mut prefix = input::Input::new(260, 394, 100, 30, None);
    prefix.set_value(&cfg.s_or("hoso.tien_to_ma", "HS"));
    g2.end();
    let g3 = group::Group::new(8, 38, 884, 520, "  Ngày nghỉ, Tết  ");
    let cal = crate::calendar::Calendar::new(cfg);
    let y = chrono::Datelike::year(&tu::today());
    let h = |yy| cal.holidays_in(yy).iter().map(|d| d.format("%d/%m").to_string()).collect::<Vec<_>>().join(", ");
    frame::Frame::new(18, 44, 860, 90, None).with_label(&format!("Tự động (Bộ luật Lao động; Tết tính theo âm lịch; có nghỉ bù):\n  {y}: {}\n  {}: {}", h(y), y + 1, h(y + 1)))
        .with_align(Align::Left | Align::Inside | Align::Wrap | Align::Top);
    let mut auto = button::CheckButton::new(18, 138, 400, 28, "Tự động tính ngày lễ, Tết");
    auto.set_checked(cfg.b_or("ngay_nghi.tu_dong_le_tet", true));
    frame::Frame::new(18, 172, 420, 26, "Ngày nghỉ thêm theo thông báo (dd/mm/yyyy, mỗi dòng):").with_align(Align::Left | Align::Inside);
    let mut t_off = input::MultilineInput::new(18, 200, 300, 150, None);
    t_off.set_value(&cfg.strs("ngay_nghi.them").join("\n"));
    frame::Frame::new(450, 172, 420, 26, "Ngày làm việc bù (Thứ Bảy đi làm…):").with_align(Align::Left | Align::Inside);
    let mut t_work = input::MultilineInput::new(450, 200, 300, 150, None);
    t_work.set_value(&cfg.strs("ngay_nghi.lam_viec").join("\n"));
    g3.end();
    let g4 = group::Group::new(8, 38, 884, 520, "  Sao lưu && khôi phục  ");
    frame::Frame::new(18, 44, 860, 60, "Sao lưu toàn bộ dữ liệu (cấu hình, hồ sơ, lịch sử quét, mẫu, kế hoạch) ra 1 file .zip. Có thể đặt lịch “Sao lưu dữ liệu” trong tab Lịch trình.")
        .with_align(Align::Left | Align::Inside | Align::Wrap);
    let res: Rc<RefCell<SettingsResult>> = Rc::new(RefCell::new(SettingsResult::None));
    let mut bb = button::Button::new(18, 110, 200, 34, "Sao lưu ngay");
    let (r, mut w) = (res.clone(), win.clone());
    bb.set_callback(move |_| { *r.borrow_mut() = SettingsResult::Backup; w.hide(); });
    let mut br = button::Button::new(230, 110, 260, 34, "Khôi phục từ file sao lưu…");
    let (r, mut w) = (res.clone(), win.clone());
    br.set_callback(move |_| if let Some(p) = pick_file("Chọn file sao lưu", "KiiScan sao lưu\t*.zip") { *r.borrow_mut() = SettingsResult::Restore(p); w.hide(); });
    g4.end();
    tabs.end();
    tabs.auto_layout();
    let mut bsave = button::Button::new(660, 572, 110, 36, "Lưu");
    accent(&mut bsave);
    let mut bclose = button::Button::new(780, 572, 110, 36, "Đóng");
    let mut w = win.clone();
    bclose.set_callback(move |_| w.hide());
    let cfg_cell = Rc::new(RefCell::new(cfg.clone()));
    let (r, c, mut w) = (res.clone(), cfg_cell.clone(), win.clone());
    bsave.set_callback(move |_| {
        let mut tt = vec![];
        for line in t_tt.value().lines() {
            let p: Vec<&str> = line.split('|').map(|x| x.trim()).collect();
            if p.is_empty() || p[0].is_empty() { continue; }
            let n = match p.get(2).filter(|x| !x.is_empty()).map(|x| x.parse::<i64>()) { Some(Ok(n)) => n, None => 0, Some(Err(_)) => { error(&format!("Thời hạn không hợp lệ ở dòng: {line}")); return; } };
            tt.push(json!({"ten": p[0], "linh_vuc": p.get(1).copied().unwrap_or(""), "so_ngay": n}));
        }
        let mut cfg = c.borrow_mut();
        cfg.set("hoso.thu_tuc", Value::Array(tt));
        cfg.set("hoso.can_bo", json!(t_cb.value().lines().map(|x| x.trim()).filter(|x| !x.is_empty()).collect::<Vec<_>>()));
        if let Ok(n) = warn.value().parse::<i64>() { cfg.set("hoso.canh_bao_truoc_ngay", json!(n)); }
        if let Ok(n) = gp.value().parse::<i64>() { cfg.set("hoso.canh_bao_gp_truoc_ngay", json!(n)); }
        cfg.set("hoso.dung_dong_ho_khi_bo_sung", json!(pause.is_checked()));
        cfg.set("hoso.tien_to_ma", json!(if prefix.value().trim().is_empty() { "HS".to_string() } else { prefix.value().trim().to_string() }));
        cfg.set("ngay_nghi.tu_dong_le_tet", json!(auto.is_checked()));
        let valid = |w: &input::MultilineInput| w.value().lines().map(|x| x.trim().to_string()).filter(|x| tu::parse_date(x).is_some()).collect::<Vec<_>>();
        cfg.set("ngay_nghi.them", json!(valid(&t_off)));
        cfg.set("ngay_nghi.lam_viec", json!(valid(&t_work)));
        *r.borrow_mut() = SettingsResult::Saved;
        w.hide();
    });
    run_modal(&mut win);
    if test_mode() { win.hide(); }
    let out = std::mem::replace(&mut *res.borrow_mut(), SettingsResult::None);
    if let SettingsResult::Saved = out { *cfg = cfg_cell.borrow().clone(); }
    out
}

// ------------------------------------------------------------------ chọn cột báo cáo
pub fn columns_dialog(cfg: &mut Config) -> bool {
    use crate::report::{column_label, COLUMNS, SECTIONS, SORT_KEYS};
    let mut win = modal(900, 640, "Chọn cột và mục báo cáo");
    frame::Frame::new(12, 8, 400, 24, "Cột có thể dùng").with_align(Align::Left | Align::Inside);
    frame::Frame::new(470, 8, 400, 24, "Cột đã chọn (thứ tự hiển thị — nháy đúp để đổi tên)").with_align(Align::Left | Align::Inside);
    let mut avail = fltk::browser::HoldBrowser::new(12, 34, 330, 300, None);
    let mut chosen = fltk::browser::HoldBrowser::new(470, 34, 330, 300, None);
    let state = Rc::new(RefCell::new((crate::report::active_columns(cfg), cfg.clone())));
    let fill = {
        let (st, av0, ch0) = (state.clone(), avail.clone(), chosen.clone());
        move || {
            let (mut av, mut ch) = (av0.clone(), ch0.clone());
            let (cols, c) = &*st.borrow();
            av.clear();
            ch.clear();
            for (k, _, _) in COLUMNS { if !cols.iter().any(|x| x == k) { av.add(&format!("{}\t{k}", column_label(c, k))); } }
            for k in cols { ch.add(&format!("{}\t{k}", column_label(c, k))); }
        }
    };
    avail.set_column_widths(&[300, 0]);
    chosen.set_column_widths(&[300, 0]);
    avail.set_column_char('\t');
    chosen.set_column_char('\t');
    fill();
    let fill = Rc::new(fill);
    let key_of = |b: &fltk::browser::HoldBrowser| b.selected_text().and_then(|t| t.split('\t').nth(1).map(String::from));
    let mk = |y: i32, l: &str| button::Button::new(352, y, 108, 30, None).with_label(l);
    let (mut badd, mut brem, mut bup, mut bdown) = (mk(80, "Thêm →"), mk(120, "← Bỏ"), mk(180, "▲ Lên"), mk(220, "▼ Xuống"));
    { let (st, f, av) = (state.clone(), fill.clone(), avail.clone()); badd.set_callback(move |_| if let Some(k) = key_of(&av) { st.borrow_mut().0.push(k); f(); }); }
    { let (st, f, ch) = (state.clone(), fill.clone(), chosen.clone()); brem.set_callback(move |_| if let Some(k) = key_of(&ch) { st.borrow_mut().0.retain(|x| *x != k); f(); }); }
    for (b, dir) in [(&mut bup, -1i32), (&mut bdown, 1)] {
        let (st, f, mut ch) = (state.clone(), fill.clone(), chosen.clone());
        b.set_callback(move |_| {
            let i = ch.value() - 1;
            if i < 0 { return; }
            let j = i + dir;
            let n = st.borrow().0.len() as i32;
            if j < 0 || j >= n { return; }
            st.borrow_mut().0.swap(i as usize, j as usize);
            f();
            ch.select(j + 1);
        });
    }
    { let (st, f, ch) = (state.clone(), fill.clone(), chosen.clone());
      chosen.set_callback(move |_| if app::event_clicks() { if let Some(k) = key_of(&ch) {
          let cur = column_label(&st.borrow().1, &k);
          if let Some(n) = dialog::input_default(&format!("Tên cột cho “{cur}”:"), &cur) {
              st.borrow_mut().1.set(&format!("report.column_labels.{k}"), json!(n.trim()));
              f();
          }
      } }); }
    frame::Frame::new(12, 344, 400, 24, "Mục trong báo cáo").with_align(Align::Left | Align::Inside);
    let secs = crate::report::sections(cfg);
    let sec_checks: Vec<(String, button::CheckButton)> = SECTIONS.iter().enumerate().map(|(i, (k, l))| {
        let mut c = button::CheckButton::new(12 + (i as i32 % 2) * 440, 370 + (i as i32 / 2) * 28, 430, 26, None).with_label(l);
        c.set_checked(secs[*k]);
        (k.to_string(), c)
    }).collect();
    let yb = 370 + ((SECTIONS.len() as i32 + 1) / 2) * 28 + 8;
    frame::Frame::new(12, yb, 120, 30, "Sắp xếp theo:").with_align(Align::Left | Align::Inside);
    let mut sort = menu::Choice::new(130, yb, 200, 30, None);
    for (_, l) in SORT_KEYS { sort.add_choice(l); }
    sort.set_value(SORT_KEYS.iter().position(|k| k.0 == cfg.s_or("report.sort_by", "thoi_gian")).unwrap_or(0) as i32);
    let mut desc = button::CheckButton::new(340, yb, 120, 30, "Giảm dần");
    desc.set_checked(cfg.b("report.sort_desc"));
    frame::Frame::new(470, yb, 90, 30, "Khổ PDF:").with_align(Align::Left | Align::Inside);
    let mut orient = menu::Choice::new(560, yb, 150, 30, None);
    for l in ["Tự động", "Dọc", "Ngang"] { orient.add_choice(l); }
    orient.set_value(match cfg.s_or("report.pdf_orientation", "auto").as_str() { "portrait" => 1, "landscape" => 2, _ => 0 });
    let acc = Rc::new(RefCell::new(cfg.s_or("report.accent_color", "#1F3864")));
    let mut bacc = button::Button::new(720, yb, 170, 30, None).with_label("Màu tiêu đề bảng…");
    { let a = acc.clone(); let mut b2 = bacc.clone(); let set = move |b: &mut button::Button, h: &str| { let (r, g, bb) = super::theme::parse_hex(h).unwrap_or((31, 56, 100)); b.set_color(Color::from_rgb(r, g, bb)); b.set_label_color(Color::White); };
      set(&mut b2, &acc.borrow());
      bacc.set_callback(move |b| { let cur = super::theme::parse_hex(&a.borrow()).unwrap_or((31, 56, 100)); if let Some(c) = pick_color("Màu tiêu đề bảng", cur) { *a.borrow_mut() = super::theme::hex(c); set(b, &a.borrow()); } }); }
    let saved = Rc::new(RefCell::new(false));
    let mut bdef = button::Button::new(12, 592, 180, 36, "Mặc định");
    { let (st, f) = (state.clone(), fill.clone()); bdef.set_callback(move |_| { st.borrow_mut().0 = crate::report::DEFAULT_COLUMNS.iter().map(|s| s.to_string()).collect(); st.borrow_mut().1.set("report.column_labels", json!({})); f(); }); }
    let mut bok = button::Button::new(660, 592, 110, 36, "Lưu");
    accent(&mut bok);
    let mut bx = button::Button::new(780, 592, 110, 36, "Hủy");
    let mut w = win.clone();
    bx.set_callback(move |_| w.hide());
    { let (sv, mut w) = (saved.clone(), win.clone()); bok.set_callback(move |_| { *sv.borrow_mut() = true; w.hide(); }); }
    run_modal(&mut win);
    if test_mode() { win.hide(); }
    if !*saved.borrow() { return false; }
    let (cols, c2) = state.borrow().clone();
    cfg.set("report.columns", json!(cols));
    cfg.set("report.column_labels", c2.get("report.column_labels").cloned().unwrap_or(json!({})));
    let mut sm = serde_json::Map::new();
    for (k, c) in &sec_checks { sm.insert(k.clone(), json!(c.is_checked())); }
    cfg.set("report.sections", Value::Object(sm));
    cfg.set("report.sort_by", json!(SORT_KEYS[sort.value().max(0) as usize].0));
    cfg.set("report.sort_desc", json!(desc.is_checked()));
    cfg.set("report.pdf_orientation", json!(["auto", "portrait", "landscape"][orient.value().max(0) as usize]));
    cfg.set("report.accent_color", json!(acc.borrow().clone()));
    true
}

// ------------------------------------------------------------------ việc trong kế hoạch
pub fn edit_task(t: &mut crate::planner::Task) -> bool {
    if test_mode() { return false; }
    let mut win = modal(620, 300, "Sửa công việc");
    let row = |y: i32, l: &str, v: &str| {
        frame::Frame::new(12, y, 120, 30, None).with_label(l).with_align(Align::Left | Align::Inside);
        let mut i = input::Input::new(130, y, 470, 30, None);
        i.set_value(v);
        i
    };
    let title = row(12, "Công việc:", &t.title);
    let pr = row(52, "Ưu tiên:", &t.priority);
    let note = row(92, "Ghi chú:", &t.note);
    let res = row(132, "Kết quả:", &t.result);
    frame::Frame::new(12, 172, 120, 30, "Ngày:").with_align(Align::Left | Align::Inside);
    let mut day = menu::Choice::new(130, 172, 200, 30, None);
    day.add_choice("Cả tuần");
    for d in tu::VN_DAYS { day.add_choice(d); }
    day.set_value(tu::DAY_KEYS.iter().position(|k| *k == t.day).map(|i| i as i32 + 1).unwrap_or(0));
    let mut done = button::CheckButton::new(350, 172, 200, 30, "Đã xong");
    done.set_checked(t.done);
    let ok = Rc::new(RefCell::new(false));
    let mut b = button::Button::new(380, 250, 110, 36, "Lưu");
    accent(&mut b);
    { let (o, mut w) = (ok.clone(), win.clone()); b.set_callback(move |_| { *o.borrow_mut() = true; w.hide(); }); }
    let mut bx = button::Button::new(500, 250, 100, 36, "Hủy");
    { let mut w = win.clone(); bx.set_callback(move |_| w.hide()); }
    run_modal(&mut win);
    if !*ok.borrow() { return false; }
    if !title.value().trim().is_empty() { t.title = title.value().trim().into(); }
    t.priority = pr.value();
    t.note = note.value();
    t.result = res.value();
    t.done = done.is_checked();
    t.day = if day.value() <= 0 { String::new() } else { tu::DAY_KEYS[(day.value() - 1) as usize].into() };
    true
}

// ------------------------------------------------------------------ lịch
pub fn edit_job(j: &mut Value) -> bool {
    if test_mode() { return false; }
    let mut win = modal(640, 380, "Lịch tự động");
    frame::Frame::new(12, 12, 140, 30, "Tên lịch:").with_align(Align::Left | Align::Inside);
    let mut name = input::Input::new(150, 12, 300, 30, None);
    name.set_value(j["name"].as_str().unwrap_or(""));
    frame::Frame::new(12, 52, 140, 30, "Công việc:").with_align(Align::Left | Align::Inside);
    let mut act = menu::Choice::new(150, 52, 470, 30, None);
    for (_, l) in crate::jobs::ACTIONS { act.add_choice(l); }
    act.set_value(crate::jobs::ACTIONS.iter().position(|a| Some(a.0) == j["action"].as_str()).unwrap_or(0) as i32);
    frame::Frame::new(12, 92, 140, 30, "Kỳ báo cáo:").with_align(Align::Left | Align::Inside);
    let mut per = menu::Choice::new(150, 92, 200, 30, None);
    let periods = ["day", "yesterday", "week", "last_week", "month", "last_month"];
    for p in periods { per.add_choice(tu::PERIODS.iter().find(|x| x.0 == p).map(|x| x.1).unwrap_or(p)); }
    per.set_value(periods.iter().position(|p| Some(*p) == j["period"].as_str()).unwrap_or(0) as i32);
    frame::Frame::new(12, 132, 140, 30, "Giờ chạy (HH:MM):").with_align(Align::Left | Align::Inside);
    let mut time = input::Input::new(150, 132, 90, 30, None);
    time.set_value(j["time"].as_str().unwrap_or("17:00"));
    frame::Frame::new(260, 132, 220, 30, "hoặc lặp mỗi (phút, 0 = tắt):").with_align(Align::Left | Align::Inside);
    let mut every = input::IntInput::new(480, 132, 80, 30, None);
    every.set_value(&j["every_minutes"].as_i64().unwrap_or(0).to_string());
    frame::Frame::new(12, 172, 140, 30, "Các ngày:").with_align(Align::Left | Align::Inside);
    let days: Vec<String> = j["days"].as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect()).unwrap_or_default();
    let checks: Vec<button::CheckButton> = tu::DAY_SHORT.iter().enumerate().map(|(i, d)| {
        let mut c = button::CheckButton::new(150 + i as i32 * 64, 172, 60, 30, None).with_label(d);
        c.set_checked(days.is_empty() || days.iter().any(|x| x == tu::DAY_KEYS[i]));
        c
    }).collect();
    let mut en = button::CheckButton::new(150, 212, 200, 30, "Bật lịch này");
    en.set_checked(j["enabled"].as_bool().unwrap_or(true));
    let ok = Rc::new(RefCell::new(false));
    let mut b = button::Button::new(400, 330, 110, 36, "Lưu");
    accent(&mut b);
    { let (o, mut w) = (ok.clone(), win.clone()); b.set_callback(move |_| { *o.borrow_mut() = true; w.hide(); }); }
    let mut bx = button::Button::new(520, 330, 100, 36, "Hủy");
    { let mut w = win.clone(); bx.set_callback(move |_| w.hide()); }
    run_modal(&mut win);
    if !*ok.borrow() { return false; }
    let t = time.value();
    if t.split_once(':').and_then(|(a, b)| Some((a.trim().parse::<u32>().ok()?, b.trim().parse::<u32>().ok()?))).filter(|(h, m)| *h < 24 && *m < 60).is_none() {
        error("Giờ không hợp lệ (dùng HH:MM, vd 17:30).");
        return false;
    }
    let nm: String = name.value().chars().filter(|c| c.is_alphanumeric() || *c == '_' || *c == '-').collect();
    j["name"] = json!(if nm.is_empty() { "Lich".to_string() } else { nm });
    j["action"] = json!(crate::jobs::ACTIONS[act.value().max(0) as usize].0);
    j["period"] = json!(periods[per.value().max(0) as usize]);
    j["time"] = json!(t.trim());
    let ev = every.value().parse::<i64>().unwrap_or(0);
    if ev > 0 { j["every_minutes"] = json!(ev); } else if let Some(o) = j.as_object_mut() { o.remove("every_minutes"); }
    j["days"] = json!(checks.iter().enumerate().filter(|(_, c)| c.is_checked()).map(|(i, _)| tu::DAY_KEYS[i]).collect::<Vec<_>>());
    j["enabled"] = json!(en.is_checked());
    true
}
