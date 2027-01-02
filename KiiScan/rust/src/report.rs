//! Báo cáo công việc theo ngày / tuần / tháng / giai đoạn: cột tùy chọn, mục bật/tắt, sổ văn bản,
//! xuất Excel / Word / PDF / HTML / Markdown / CSV / TXT.
use crate::config::{read_template, resolve, Config};
use crate::db::{Db, FileRec};
use crate::extract::{can_extract, describe_image, extract_meta, extract_text, file_type_label};
use crate::hanhchinh::{phan_loai_linh_vuc, phan_tich};
use crate::scanner::{allowed_extensions, ext_of, is_image};
use crate::timeutil as tu;
use crate::xlsxw::{cell, Book};
use chrono::{Datelike, NaiveDate};
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

pub const META_VERSION: i64 = 3;
pub const VB_KEYS: [&str; 11] = ["so_ky_hieu", "ngay_ban_hanh", "loai_van_ban", "co_quan", "trich_yeu", "do_mat", "do_khan",
    "linh_vuc", "ma_so_dn", "han_trong_vb", "so_tien"];

/// (khóa, nhãn mặc định, độ rộng tương đối)
pub const COLUMNS: &[(&str, &str, f32)] = &[
    ("stt", "STT", 0.5), ("trang_thai", "Trạng thái", 1.0), ("ten_file", "Tên file", 2.2), ("loai_file", "Loại", 0.9),
    ("phan_mo_rong", "Đuôi", 0.6), ("kich_thuoc", "Dung lượng", 0.9), ("thoi_gian", "Thời gian", 1.4), ("thu", "Thứ", 0.8),
    ("tuan", "Tuần", 0.5), ("ngay_tao", "Ngày tạo", 1.4), ("ngay_sua", "Sửa lần cuối", 1.4), ("thu_muc", "Thư mục", 2.4),
    ("duong_dan", "Đường dẫn", 3.0), ("tom_tat", "Tóm tắt nội dung", 4.0), ("tu_khoa", "Từ khóa", 2.0), ("so_tu", "Số từ", 0.6),
    ("so_trang", "Số trang / sheet", 0.9), ("kich_thuoc_anh", "Kích thước ảnh", 1.1), ("ngay_chup", "Ngày chụp", 1.3),
    ("thiet_bi", "Thiết bị chụp", 1.3), ("tac_gia", "Tác giả", 1.2), ("tieu_de_tl", "Tiêu đề tài liệu", 2.0),
    ("so_lan_sua", "Số lần sửa", 0.6), ("so_ky_hieu", "Số / ký hiệu", 1.3), ("ngay_ban_hanh", "Ngày ban hành", 1.0),
    ("loai_van_ban", "Loại văn bản", 1.1), ("co_quan", "Cơ quan ban hành", 1.8), ("trich_yeu", "Trích yếu", 3.0),
    ("do_mat", "Độ mật", 0.7), ("do_khan", "Độ khẩn", 0.7), ("linh_vuc", "Lĩnh vực", 1.6), ("ma_so_dn", "Mã số DN / MST", 1.1),
    ("han_trong_vb", "Hạn nêu trong VB", 1.0), ("so_tien", "Số tiền / vốn", 1.2), ("ghi_chu", "Ghi chú", 1.5),
];
pub const DEFAULT_COLUMNS: [&str; 8] = ["stt", "trang_thai", "ten_file", "loai_file", "kich_thuoc", "thoi_gian", "thu_muc", "tom_tat"];
pub const SECTIONS: &[(&str, &str)] = &[
    ("tong_quan", "Tổng quan (số liệu)"), ("theo_ngay", "Hoạt động theo ngày"), ("theo_loai", "Thống kê theo loại file"),
    ("theo_thu_muc", "Thống kê theo thư mục"), ("theo_linh_vuc", "Thống kê theo lĩnh vực"),
    ("bang_chi_tiet", "Bảng chi tiết file (các cột đã chọn)"), ("so_van_ban", "Sổ văn bản (số, ký hiệu, trích yếu… tự nhận diện)"),
    ("vb_mat_khan", "Văn bản MẬT / KHẨN cần lưu ý"), ("phieu_tom_tat", "Phiếu tóm tắt từng file (theo mẫu)"),
    ("ds_xoa", "Danh sách file đã xóa"), ("nhan_xet", "Mục Nhận xét / Kế hoạch tiếp theo"),
];
pub const SORT_KEYS: &[(&str, &str)] = &[("thoi_gian", "Thời gian"), ("ten_file", "Tên file"), ("loai_file", "Loại file"),
    ("thu_muc", "Thư mục"), ("trang_thai", "Trạng thái"), ("linh_vuc", "Lĩnh vực"), ("ngay_ban_hanh", "Ngày ban hành"), ("so_ky_hieu", "Số / ký hiệu")];
const ROMAN: [&str; 15] = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"];

pub fn col_weight(k: &str) -> f32 {
    COLUMNS.iter().find(|c| c.0 == k).map(|c| c.2).unwrap_or(1.0)
}

pub fn active_columns(cfg: &Config) -> Vec<String> {
    let cols: Vec<String> = cfg.strs("report.columns").into_iter().filter(|c| COLUMNS.iter().any(|x| x.0 == c)).collect();
    if cols.is_empty() { DEFAULT_COLUMNS.iter().map(|s| s.to_string()).collect() } else { cols }
}

pub fn column_label(cfg: &Config, key: &str) -> String {
    let custom = cfg.s(&format!("report.column_labels.{key}"));
    if custom.is_empty() { COLUMNS.iter().find(|c| c.0 == key).map(|c| c.1.to_string()).unwrap_or_default() } else { custom }
}

pub fn sections(cfg: &Config) -> BTreeMap<String, bool> {
    SECTIONS.iter().map(|(k, _)| {
        let key = format!("report.sections.{k}");
        (k.to_string(), if cfg.get(&key).is_some() { cfg.b(&key) } else { *k != "phieu_tom_tat" })
    }).collect()
}

pub fn human_size(n: i64) -> String {
    let mut f = n.max(0) as f64;
    for u in ["B", "KB", "MB", "GB", "TB"] {
        if f < 1024.0 || u == "TB" {
            return if u == "B" { format!("{f:.0} {u}") } else { format!("{f:.1} {u}") };
        }
        f /= 1024.0;
    }
    String::new()
}

pub fn in_scope(cfg: &Config, path: &str) -> bool {
    let name = Path::new(path).file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default();
    if cfg.strs("exclude_prefix").iter().any(|p| !p.is_empty() && name.starts_with(p.as_str())) {
        return false;
    }
    let ext = ext_of(&name);
    if cfg.strs("exclude_ext").iter().any(|e| e.to_lowercase() == ext) {
        return false;
    }
    let allowed = allowed_extensions(cfg);
    allowed.is_empty() || allowed.contains(&ext)
}

// ------------------------------------------------------------------ đọc nội dung + siêu dữ liệu
pub struct Analysis {
    pub summary: String,
    pub keywords: String,
    pub word_count: i64,
    pub engine: String,
    pub meta: Map<String, Value>,
}

pub fn analyze(cfg: &Config, rec: &FileRec) -> Analysis {
    let p = Path::new(&rec.path);
    let ext = rec.ext.to_lowercase();
    let (mut meta, img) = extract_meta(p);
    let mut a = if is_image(&ext) {
        let s = describe_image(&img.unwrap_or_default(), &ext);
        if let Some(lv) = phan_loai_linh_vuc(&format!("{}\n{}", rec.name, s), Some(cfg), 1).first() {
            meta.insert("linh_vuc".into(), json!(lv));
        }
        Analysis { summary: s, keywords: String::new(), word_count: 0, engine: "offline".into(), meta: Map::new() }
    } else {
        let text = extract_text(p, cfg.i("summary.max_chars", 200000).max(1000) as usize);
        let s = crate::summarize::summarize(&text, cfg);
        let mut a = Analysis { summary: s.summary, keywords: s.keywords, word_count: s.word_count, engine: s.engine, meta: Map::new() };
        if text.trim().is_empty() && ext == ".pdf" {
            a.summary = "(PDF dạng ảnh scan hoặc không có lớp chữ — cần OCR để đọc nội dung)".into();
        }
        meta.extend(phan_tich(&text, &rec.name, Some(cfg)));
        a
    };
    meta.insert("_v".into(), json!(META_VERSION));
    a.meta = meta;
    a
}

fn meta_current(m: &Option<String>) -> bool {
    m.as_deref().and_then(|s| serde_json::from_str::<Value>(s).ok()).and_then(|v| v.get("_v").and_then(|x| x.as_i64())) == Some(META_VERSION)
}

pub fn ensure_summary(cfg: &Config, db: &Db, rec: &mut FileRec, progress: &dyn Fn(&str)) {
    if !cfg.b_or("summary.enabled", true) || rec.deleted {
        return;
    }
    if rec.summary_mtime == Some(rec.mtime) && rec.summary.is_some() && rec.meta.is_some() && meta_current(&rec.meta) {
        return;
    }
    let ext = rec.ext.to_lowercase();
    if !(can_extract(&ext) || is_image(&ext)) || rec.size > cfg.i("summary.max_file_mb", 30) * 1_048_576 {
        return;
    }
    progress(&format!("Đang đọc & tóm tắt: {}", rec.name));
    let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| analyze(cfg, rec)));
    let a = r.unwrap_or_else(|_| {
        crate::log::warn(&format!("Không đọc được {}", rec.path));
        Analysis { summary: String::new(), keywords: String::new(), word_count: 0, engine: "lỗi: không đọc được file".into(), meta: Map::new() }
    });
    let meta = Value::Object(a.meta).to_string();
    db.save_summary(&rec.path, &a.summary, &a.keywords, a.word_count, rec.mtime, &a.engine, &meta);
    rec.summary = Some(a.summary);
    rec.keywords = Some(a.keywords);
    rec.word_count = Some(a.word_count);
    rec.summary_mtime = Some(rec.mtime);
    rec.summary_engine = Some(a.engine);
    rec.meta = Some(meta);
}

pub struct Collected {
    pub created: Vec<(FileRec, f64)>,
    pub modified: Vec<(FileRec, f64)>,
    pub deleted: Vec<(String, f64, i64)>,
}

pub fn collect(cfg: &Config, db: &Db, start: NaiveDate, end: NaiveDate) -> Collected {
    let (s, e) = tu::to_ts_range(start, end);
    let roots = cfg.strs("folders");
    let mut c = Collected { created: vec![], modified: vec![], deleted: vec![] };
    for r in db.files_active_between(&roots, s, e) {
        if !in_scope(cfg, &r.path) {
            continue;
        }
        match r.ctime {
            Some(ct) if ct >= s && ct < e => c.created.push((r, ct)),
            _ => { let t = r.mtime; c.modified.push((r, t)) }
        }
    }
    if cfg.b_or("report.include_deleted", true) {
        let mut seen = std::collections::HashSet::new();
        for ev in db.events_between(s, e, "deleted", &roots) {
            if in_scope(cfg, &ev.path) && seen.insert(ev.path.clone()) {
                c.deleted.push((ev.path, ev.time, ev.size));
            }
        }
    }
    c.created.sort_by(|a, b| a.1.partial_cmp(&b.1).unwrap());
    c.modified.sort_by(|a, b| a.1.partial_cmp(&b.1).unwrap());
    c
}

fn item(rec: &FileRec, t: f64, status: &str, stt: usize, form_tpl: &str) -> Map<String, Value> {
    let meta: Map<String, Value> = rec.meta.as_deref().and_then(|s| serde_json::from_str(s).ok()).unwrap_or_default();
    let ms = |k: &str| meta.get(k).and_then(|v| v.as_str()).unwrap_or("").to_string();
    let dt = tu::ts_to_local(t).map(|d| d.date()).unwrap_or_else(tu::today);
    let engine = rec.summary_engine.clone().unwrap_or_default();
    let mut m = Map::new();
    m.insert("stt".into(), json!(stt));
    m.insert("ten_file".into(), json!(rec.name));
    m.insert("duong_dan".into(), json!(rec.path));
    m.insert("thu_muc".into(), json!(Path::new(&rec.path).parent().map(|p| p.to_string_lossy().to_string()).unwrap_or_default()));
    m.insert("loai_file".into(), json!(file_type_label(&rec.ext)));
    m.insert("phan_mo_rong".into(), json!(rec.ext));
    m.insert("trang_thai".into(), json!(status));
    m.insert("kich_thuoc".into(), json!(human_size(rec.size)));
    m.insert("kich_thuoc_byte".into(), json!(rec.size));
    m.insert("thoi_gian".into(), json!(tu::fmt_dt(t)));
    m.insert("t".into(), json!(t));
    m.insert("thu".into(), json!(tu::weekday_name(dt)));
    m.insert("tuan".into(), json!(tu::week_info(dt).week));
    m.insert("ngay_tao".into(), json!(tu::fmt_dt_opt(rec.ctime)));
    m.insert("ngay_sua".into(), json!(tu::fmt_dt(rec.mtime)));
    m.insert("tom_tat".into(), json!(rec.summary.clone().unwrap_or_default()));
    m.insert("tu_khoa".into(), json!(rec.keywords.clone().unwrap_or_default()));
    m.insert("so_tu".into(), match rec.word_count { Some(n) if n > 0 => json!(n), _ => json!("") });
    m.insert("so_lan_sua".into(), json!(rec.change_count));
    for k in ["so_trang", "kich_thuoc_anh", "ngay_chup", "thiet_bi", "tac_gia", "tieu_de_tl"].iter().chain(VB_KEYS.iter()) {
        m.insert(k.to_string(), json!(ms(k)));
    }
    m.insert("ghi_chu".into(), json!(if let Some(e) = engine.strip_prefix("lỗi: ") { format!("Không đọc được nội dung ({e})") } else { String::new() }));
    let phieu = crate::templating::render(form_tpl, &Value::Object(m.clone()));
    m.insert("phieu".into(), json!(phieu.trim_end().to_string() + "\n"));
    m
}

fn md_cell(v: &Value) -> String {
    let s = crate::templating::to_text(v);
    s.split_whitespace().collect::<Vec<_>>().join(" ").replace('|', "\\|")
}

pub fn md_table(header: &[String], rows: &[Vec<Value>]) -> String {
    let mut out = vec![format!("| {} |", header.iter().map(|h| h.replace('|', "\\|")).collect::<Vec<_>>().join(" | ")),
        format!("|{}", "---|".repeat(header.len()))];
    for r in rows {
        out.push(format!("| {} |", r.iter().map(md_cell).collect::<Vec<_>>().join(" | ")));
    }
    out.join("\n")
}

pub fn s(v: &str) -> Value {
    Value::String(v.to_string())
}

pub struct Ctx {
    pub v: Value,
    pub start: NaiveDate,
    pub end: NaiveDate,
    pub cols: Vec<String>,
    pub headers: Vec<String>,
    pub rows: Vec<Vec<Value>>,
    pub vb_head: Vec<String>,
    pub vb_rows: Vec<Vec<Value>>,
    pub deleted: Vec<(String, f64, i64)>,
}

fn kind_title(kind: &str) -> &'static str {
    match kind { "day" | "yesterday" => "NGÀY", "week" | "last_week" => "TUẦN", "month" | "last_month" => "THÁNG", _ => "GIAI ĐOẠN" }
}

pub fn build_context(cfg: &Config, db: &Db, kind: &str, start: NaiveDate, end: NaiveDate, progress: &dyn Fn(&str)) -> Ctx {
    let mut c = collect(cfg, db, start, end);
    let limit = cfg.i("summary.max_files_per_report", 300).max(0) as usize;
    for (i, (rec, _)) in c.created.iter_mut().chain(c.modified.iter_mut()).enumerate() {
        if i >= limit { break; }
        ensure_summary(cfg, db, rec, progress);
    }
    let form_tpl = read_template(&cfg.s_or("report.form_template", "mau_tom_tat.txt"), "**{{stt}}. {{ten_file}}**\n- {{trang_thai}}: {{thoi_gian}}\n");
    let ds_moi: Vec<Map<String, Value>> = c.created.iter().enumerate().map(|(i, (r, t))| item(r, *t, "Tạo mới", i + 1, &form_tpl)).collect();
    let ds_sua: Vec<Map<String, Value>> = c.modified.iter().enumerate().map(|(i, (r, t))| item(r, *t, "Chỉnh sửa", i + 1, &form_tpl)).collect();
    let ds_xoa: Vec<Value> = c.deleted.iter().map(|(p, t, _)| json!({"duong_dan": p, "ten_file": Path::new(p).file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default(), "thoi_gian": tu::fmt_dt(*t)})).collect();

    let sort_key = cfg.s_or("report.sort_by", "thoi_gian");
    let mut tat_ca: Vec<Map<String, Value>> = ds_moi.iter().chain(ds_sua.iter()).cloned().collect();
    let text = |m: &Map<String, Value>, k: &str| crate::templating::to_text(m.get(k).unwrap_or(&Value::Null)).to_lowercase();
    match sort_key.as_str() {
        "thoi_gian" => tat_ca.sort_by(|a, b| a["t"].as_f64().partial_cmp(&b["t"].as_f64()).unwrap_or(std::cmp::Ordering::Equal)),
        "ngay_ban_hanh" => tat_ca.sort_by_key(|m| (tu::parse_date(&text(m, "ngay_ban_hanh")), text(m, "so_ky_hieu"))),
        k => tat_ca.sort_by_key(|m| text(m, k)),
    }
    if cfg.b("report.sort_desc") { tat_ca.reverse(); }
    for (i, x) in tat_ca.iter_mut().enumerate() { x.insert("stt".into(), json!(i + 1)); }
    let cols = active_columns(cfg);
    let headers: Vec<String> = cols.iter().map(|k| column_label(cfg, k)).collect();
    let rows: Vec<Vec<Value>> = tat_ca.iter().map(|x| cols.iter().map(|k| x.get(k).cloned().unwrap_or(Value::Null)).collect()).collect();

    // theo ngày
    let mut days: BTreeMap<NaiveDate, [i64; 3]> = BTreeMap::new();
    let mut d = start;
    while d <= end { days.insert(d, [0; 3]); d += chrono::Duration::days(1); }
    let mut bump = |t: f64, k: usize| if let Some(x) = tu::ts_to_local(t).and_then(|dt| days.get_mut(&dt.date())) { x[k] += 1 };
    for (_, t) in &c.created { bump(*t, 0); }
    for (_, t) in &c.modified { bump(*t, 1); }
    for (_, t, _) in &c.deleted { bump(*t, 2); }
    let ndays = days.len();
    let theo_ngay: Vec<Value> = days.iter().filter(|(_, v)| v.iter().any(|x| *x > 0) || ndays <= 31)
        .map(|(k, v)| json!({"ngay": tu::fmt_date(*k), "thu": tu::weekday_name(*k), "tuan": tu::week_info(*k).week, "moi": v[0], "sua": v[1], "xoa": v[2]})).collect();
    let count_by = |f: &dyn Fn(&FileRec) -> String| {
        let mut m: BTreeMap<String, i64> = BTreeMap::new();
        for (r, _) in c.created.iter().chain(c.modified.iter()) { *m.entry(f(r)).or_default() += 1; }
        let mut v: Vec<(String, i64)> = m.into_iter().collect();
        v.sort_by(|a, b| b.1.cmp(&a.1));
        v
    };
    let by_type = count_by(&|r| file_type_label(&r.ext));
    let by_dir = count_by(&|r| Path::new(&r.path).parent().map(|p| p.to_string_lossy().to_string()).unwrap_or_default());
    let mut lv_count: BTreeMap<String, i64> = BTreeMap::new();
    let orig = |m: &Map<String, Value>, k: &str| m.get(k).and_then(|v| v.as_str()).unwrap_or("").to_string();
    for x in &tat_ca {
        for lv in orig(x, "linh_vuc").split(", ").filter(|s| !s.is_empty()) {
            *lv_count.entry(lv.to_string()).or_default() += 1;
        }
    }
    let mut lv_sorted: Vec<(String, i64)> = lv_count.into_iter().collect();
    lv_sorted.sort_by(|a, b| b.1.cmp(&a.1));
    let mut so_vb: Vec<&Map<String, Value>> = tat_ca.iter().filter(|x| !text(x, "so_ky_hieu").is_empty() || !text(x, "loai_van_ban").is_empty()).collect();
    so_vb.sort_by_key(|m| (tu::parse_date(&text(m, "ngay_ban_hanh")), text(m, "so_ky_hieu")));
    let mat_khan: Vec<&Map<String, Value>> = tat_ca.iter().filter(|x| !text(x, "do_mat").is_empty() || !text(x, "do_khan").is_empty()).collect();
    let g = |m: &Map<String, Value>, k: &str| m.get(k).cloned().unwrap_or(Value::Null);
    let vb_head: Vec<String> = ["STT", "Số / ký hiệu", "Ngày", "Loại", "Cơ quan ban hành", "Trích yếu", "Độ mật/khẩn", "Lĩnh vực", "File"].iter().map(|s| s.to_string()).collect();
    let vb_rows: Vec<Vec<Value>> = so_vb.iter().enumerate().map(|(i, x)| vec![json!(i + 1), g(x, "so_ky_hieu"), g(x, "ngay_ban_hanh"), g(x, "loai_van_ban"), g(x, "co_quan"), g(x, "trich_yeu"),
        s(&[orig(x, "do_mat"), orig(x, "do_khan")].iter().filter(|v| !v.is_empty()).cloned().collect::<Vec<_>>().join(" ")),
        g(x, "linh_vuc"), g(x, "ten_file")]).collect();
    let mk_head: Vec<String> = ["Số / ký hiệu", "Trích yếu", "Độ mật", "Độ khẩn", "File"].iter().map(|s| s.to_string()).collect();
    let mk_rows: Vec<Vec<Value>> = mat_khan.iter().map(|x| vec![g(x, "so_ky_hieu"), g(x, "trich_yeu"), g(x, "do_mat"), g(x, "do_khan"), g(x, "ten_file")]).collect();

    let mut sec = sections(cfg);
    if ds_xoa.is_empty() { sec.insert("ds_xoa".into(), false); }
    if mat_khan.is_empty() { sec.insert("vb_mat_khan".into(), false); }
    let w = tu::week_info(start);
    let now = chrono::Local::now();
    let total_size: i64 = c.created.iter().chain(c.modified.iter()).map(|(r, _)| r.size).sum();
    let mut v = json!({
        "tieu_de": format!("{} {}", cfg.s_or("report.title", "BÁO CÁO CÔNG VIỆC"), kind_title(kind)).trim().to_string(),
        "ky_bao_cao": tu::period_label(start, end),
        "tu_ngay": tu::fmt_date(start), "den_ngay": tu::fmt_date(end),
        "tuan": if start == end || kind == "week" || kind == "last_week" { format!("{:02}", w.week) } else { format!("{:02}–{:02}", w.week, tu::week_info(end).week) },
        "nam": w.year, "tuan_tu": tu::fmt_date(w.monday), "tuan_den": tu::fmt_date(w.sunday),
        "ngay_lap": format!("{}, {}", tu::vn_full(now.date_naive()), now.format("%H:%M")),
        "nguoi_lap": cfg.s("report.author"), "don_vi": cfg.s("report.department"),
        "so_moi": ds_moi.len(), "so_sua": ds_sua.len(), "so_xoa": ds_xoa.len(),
        "tong": ds_moi.len() + ds_sua.len() + ds_xoa.len(),
        "tong_dung_luong": human_size(total_size),
        "theo_ngay": theo_ngay,
        "theo_loai": by_type.iter().map(|(k, n)| json!({"loai": k, "so": n})).collect::<Vec<_>>(),
        "theo_thu_muc": by_dir.iter().take(30).map(|(k, n)| json!({"thu_muc": k, "so": n})).collect::<Vec<_>>(),
        "theo_linh_vuc": lv_sorted.iter().map(|(k, n)| json!({"linh_vuc": k, "so": n})).collect::<Vec<_>>(),
        "ds_moi": ds_moi, "ds_sua": ds_sua, "ds_xoa": ds_xoa.clone(), "co_xoa": !ds_xoa.is_empty(),
        "bang_chi_tiet": if rows.is_empty() { "Không có file nào trong kỳ.".to_string() } else { md_table(&headers, &rows) },
        "so_vb": vb_rows.len(),
        "bang_so_van_ban": if vb_rows.is_empty() { "Chưa nhận diện được văn bản hành chính nào trong kỳ.".to_string() } else { md_table(&vb_head, &vb_rows) },
        "so_mat_khan": mat_khan.len(),
        "bang_mat_khan": md_table(&mk_head, &mk_rows),
    });
    let mut n = 0;
    for (k, _) in SECTIONS {
        let on = sec[*k];
        v[format!("hien_{k}")] = json!(on);
        if on {
            v[format!("so_{k}")] = json!(ROMAN.get(n).map(|s| s.to_string()).unwrap_or((n + 1).to_string()));
            n += 1;
        }
    }
    Ctx { v, start, end, cols, headers, rows, vb_head, vb_rows, deleted: c.deleted }
}

pub fn output_name(pattern: &str, kieu: &str, start: NaiveDate, end: NaiveDate, default: &str) -> String {
    let p = if pattern.trim().is_empty() { default } else { pattern };
    tu::safe_format(p, &tu::name_vars(start, end, kieu))
}

pub struct WriteReq<'a> {
    pub md: &'a str,
    pub title: &'a str,
    pub out_dir: PathBuf,
    pub base: String,
    pub formats: Vec<String>,
    pub overwrite: bool,
    pub csv: Option<Vec<Vec<String>>>,
    pub xlsx: Option<Box<dyn Fn(&Path) -> Result<(), String> + 'a>>,
    pub pdf: crate::pdf::PdfOpts,
    pub docx_font: String,
}

/// Ghi các định dạng; định dạng nào lỗi (vd thiếu phông cho PDF) thì bỏ qua và ghi lý do vào warnings.
pub fn write_outputs(req: WriteReq) -> Result<(Vec<PathBuf>, Vec<String>), String> {
    std::fs::create_dir_all(&req.out_dir).map_err(|e| e.to_string())?;
    let mut base = req.base.clone();
    if !req.overwrite {
        let mut n = 1;
        while req.formats.iter().any(|f| req.out_dir.join(format!("{base}.{f}")).exists()) {
            n += 1;
            base = format!("{}_{n}", req.base);
        }
    }
    let mut paths = vec![];
    let mut warns = vec![];
    let accent = format!("#{:06X}", crate::xlsxw::accent_u32(&format!("{:02X}{:02X}{:02X}", (req.pdf.accent.0 * 255.0) as u8, (req.pdf.accent.1 * 255.0) as u8, (req.pdf.accent.2 * 255.0) as u8)));
    for f in &req.formats {
        let p = req.out_dir.join(format!("{base}.{f}"));
        let r: Result<bool, String> = match f.as_str() {
            "md" => std::fs::write(&p, req.md).map(|_| true).map_err(|e| e.to_string()),
            "txt" => std::fs::write(&p, format!("\u{feff}{}", crate::mdoc::to_text(req.md))).map(|_| true).map_err(|e| e.to_string()),
            "html" => std::fs::write(&p, crate::mdoc::to_html(req.md, req.title, &accent)).map(|_| true).map_err(|e| e.to_string()),
            "docx" => crate::mdoc::to_docx(req.md, &p, &crate::mdoc::DocxOpts { font: req.docx_font.clone(), size_pt: 13, accent: accent.clone(), landscape: req.pdf.landscape })
                .map(|_| true).map_err(|e| e.to_string()),
            "pdf" => match crate::pdf::md_to_pdf(req.md, &p, req.title, &req.pdf) {
                Ok(()) => Ok(true),
                Err(e) => { warns.push(format!("Bỏ qua PDF: {e}")); Ok(false) }
            },
            "xlsx" => match &req.xlsx { Some(mk) => mk(&p).map(|_| true), None => Ok(false) },
            "csv" => match &req.csv {
                Some(rows) => {
                    let mut out = String::from("\u{feff}");
                    for r in rows {
                        out.push_str(&r.iter().map(|c| if c.contains([',', '"', '\n', '\r']) { format!("\"{}\"", c.replace('"', "\"\"")) } else { c.clone() }).collect::<Vec<_>>().join(","));
                        out.push_str("\r\n");
                    }
                    std::fs::write(&p, out).map(|_| true).map_err(|e| e.to_string())
                }
                None => Ok(false),
            },
            _ => Ok(false),
        };
        match r {
            Ok(true) => paths.push(p),
            Ok(false) => {}
            Err(e) => {
                if e.contains("denied") || e.contains("being used") || e.contains("os error 32") || e.contains("os error 5") {
                    return Err(format!("Không ghi được {} — file đang mở trong Word/Excel? Hãy đóng file rồi thử lại.", p.display()));
                }
                warns.push(format!("Lỗi ghi {f}: {e}"));
            }
        }
    }
    Ok((paths, warns))
}

pub fn pdf_options(cfg: &Config, cols: Option<(&[String], &[String])>, footer: &str) -> crate::pdf::PdfOpts {
    let orient = cfg.s_or("report.pdf_orientation", "auto");
    let landscape = match orient.as_str() {
        "auto" => cols.map(|(c, _)| c.len() > 6 || c.iter().map(|k| col_weight(k)).sum::<f32>() > 12.0).unwrap_or(false),
        o => matches!(o, "landscape" | "L" | "ngang"),
    };
    crate::pdf::PdfOpts {
        landscape,
        accent: crate::pdf::hex_rgb(&cfg.s_or("report.accent_color", "#1F3864")),
        font_size: cfg.i("report.pdf_font_size", 10).clamp(6, 16) as f32,
        font_path: cfg.s("report.pdf_font"),
        col_weights: cols.map(|(c, h)| (h.to_vec(), c.iter().map(|k| col_weight(k)).collect())),
        footer: footer.to_string(),
    }
}

fn xlsx_width(k: &str) -> f64 {
    (col_weight(k) as f64 * 12.0).clamp(6.0, 70.0)
}

pub fn report_workbook<'a>(cfg: &'a Config, ctx: &'a Ctx) -> impl Fn(&Path) -> Result<(), String> + 'a {
    move |path: &Path| {
        let mut b = Book::new(&cfg.s_or("report.accent_color", "#1F3864"));
        let v = &ctx.v;
        let on = |k: &str| v[format!("hien_{k}")].as_bool().unwrap_or(false);
        let t = |k: &str| crate::templating::to_text(&v[k]);
        {
            let mut sh = b.sheet("Tổng quan");
            sh.title(&t("tieu_de"));
            for (k, val) in [("Kỳ báo cáo", t("ky_bao_cao")), ("Tuần", format!("{}/{} (Thứ Hai {} – Chủ Nhật {})", t("tuan"), t("nam"), t("tuan_tu"), t("tuan_den"))),
                ("Ngày lập", t("ngay_lap")), ("Người lập", t("nguoi_lap")), ("Đơn vị", t("don_vi"))] {
                if !val.is_empty() { sh.kv(k, &val); }
            }
            sh.blank();
            sh.table(&["Chỉ tiêu".into(), "Số lượng".into()], &[
                vec![s("File tạo mới"), v["so_moi"].clone()], vec![s("File chỉnh sửa"), v["so_sua"].clone()], vec![s("File đã xóa"), v["so_xoa"].clone()],
                vec![s("Tổng file có hoạt động"), v["tong"].clone()], vec![s("Tổng dung lượng file mới/sửa"), v["tong_dung_luong"].clone()]], &[34.0, 60.0], false);
        }
        if on("bang_chi_tiet") {
            b.sheet("Chi tiết").table(&ctx.headers, &ctx.rows, &ctx.cols.iter().map(|k| xlsx_width(k)).collect::<Vec<_>>(), true);
        }
        let arr = |k: &str| v[k].as_array().cloned().unwrap_or_default();
        if on("theo_ngay") {
            let rows: Vec<Vec<Value>> = arr("theo_ngay").iter().map(|x| ["ngay", "thu", "tuan", "moi", "sua", "xoa"].iter().map(|k| x[*k].clone()).collect()).collect();
            b.sheet("Theo ngày").table(&["Ngày", "Thứ", "Tuần", "Tạo mới", "Chỉnh sửa", "Đã xóa"].map(String::from), &rows, &[12.0, 11.0, 7.0, 10.0, 10.0, 10.0], true);
        }
        if on("theo_loai") {
            let rows: Vec<Vec<Value>> = arr("theo_loai").iter().map(|x| vec![x["loai"].clone(), x["so"].clone()]).collect();
            b.sheet("Theo loại file").table(&["Loại file".into(), "Số file".into()], &rows, &[20.0, 10.0], true);
        }
        if on("theo_thu_muc") {
            let rows: Vec<Vec<Value>> = arr("theo_thu_muc").iter().map(|x| vec![x["thu_muc"].clone(), x["so"].clone()]).collect();
            b.sheet("Theo thư mục").table(&["Thư mục".into(), "Số file".into()], &rows, &[80.0, 10.0], true);
        }
        if on("theo_linh_vuc") && !arr("theo_linh_vuc").is_empty() {
            let rows: Vec<Vec<Value>> = arr("theo_linh_vuc").iter().map(|x| vec![x["linh_vuc"].clone(), x["so"].clone()]).collect();
            b.sheet("Theo lĩnh vực").table(&["Lĩnh vực".into(), "Số file".into()], &rows, &[34.0, 10.0], true);
        }
        if on("so_van_ban") && !ctx.vb_rows.is_empty() {
            b.sheet("Sổ văn bản").table(&ctx.vb_head, &ctx.vb_rows, &[6.0, 18.0, 12.0, 14.0, 30.0, 60.0, 14.0, 26.0, 30.0], true);
        }
        if !ctx.deleted.is_empty() {
            let rows: Vec<Vec<Value>> = ctx.deleted.iter().map(|(p, t, _)| vec![s(p), s(&tu::fmt_dt(*t))]).collect();
            b.sheet("Đã xóa").table(&["Đường dẫn".into(), "Phát hiện lúc".into()], &rows, &[90.0, 18.0], true);
        }
        b.save(path)
    }
}

pub struct ReportResult {
    pub paths: Vec<PathBuf>,
    pub markdown: String,
    pub warnings: Vec<String>,
    pub label: String,
    pub counts: (i64, i64, i64),
}

fn kind_file_label(kind: &str, start: NaiveDate, end: NaiveDate) -> &'static str {
    match kind {
        "day" | "yesterday" => "Ngay",
        "week" | "last_week" => "Tuan",
        "month" | "last_month" => "Thang",
        _ if start == end => "Ngay",
        _ => "GiaiDoan",
    }
}

pub fn build_report(cfg: &Config, db: &Db, kind: &str, start: Option<NaiveDate>, end: Option<NaiveDate>, formats: Option<Vec<String>>, progress: &dyn Fn(&str)) -> Result<ReportResult, String> {
    let (start, end) = tu::period_range(kind, if kind == "range" { None } else { start }, start, end);
    let ctx = build_context(cfg, db, kind, start, end, progress);
    let tpl = read_template(&cfg.s_or("report.template", "mau_bao_cao.md"), "# {{tieu_de}}\n");
    let mut md = crate::templating::render(&tpl, &ctx.v);
    while md.contains("\n\n\n") { md = md.replace("\n\n\n", "\n\n"); }
    let base = output_name(&cfg.s("report.name_pattern"), kind_file_label(kind, start, end), start, end, "BaoCao_{kieu}_{nam}-W{tuan:02d}_{tu}_den_{den}");
    let mut csv = vec![ctx.headers.clone()];
    csv.extend(ctx.rows.iter().map(|r| r.iter().map(crate::templating::to_text).collect::<Vec<_>>()));
    for (p, t, _) in &ctx.deleted {
        let m: Map<String, Value> = [("trang_thai", s("Đã xóa")), ("ten_file", s(&Path::new(p).file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default())),
            ("duong_dan", s(p)), ("thoi_gian", s(&tu::fmt_dt(*t))), ("thu_muc", s(&Path::new(p).parent().map(|x| x.to_string_lossy().to_string()).unwrap_or_default()))]
            .into_iter().map(|(k, v)| (k.to_string(), v)).collect();
        csv.push(ctx.cols.iter().map(|k| m.get(k).map(crate::templating::to_text).unwrap_or_default()).collect());
    }
    let formats = formats.unwrap_or_else(|| { let f = cfg.strs("report.formats"); if f.is_empty() { vec!["xlsx".into(), "docx".into(), "pdf".into()] } else { f } });
    let title = crate::templating::to_text(&ctx.v["tieu_de"]);
    let footer = format!("{} — lập lúc {}", title, chrono::Local::now().format("%d/%m/%Y %H:%M"));
    let (paths, warnings) = write_outputs(WriteReq {
        md: &md, title: &title, out_dir: resolve(&cfg.s_or("report.output_dir", "reports")), base, formats,
        overwrite: cfg.b_or("report.overwrite", true), csv: Some(csv), xlsx: Some(Box::new(report_workbook(cfg, &ctx))),
        pdf: pdf_options(cfg, Some((&ctx.cols, &ctx.headers)), &footer), docx_font: docx_font(cfg),
    })?;
    let label = crate::templating::to_text(&ctx.v["ky_bao_cao"]);
    crate::log::info(&format!("Đã tạo báo cáo {label}: {}", paths.iter().map(|p| p.display().to_string()).collect::<Vec<_>>().join(", ")));
    let counts = (ctx.v["so_moi"].as_i64().unwrap_or(0), ctx.v["so_sua"].as_i64().unwrap_or(0), ctx.v["so_xoa"].as_i64().unwrap_or(0));
    Ok(ReportResult { paths, markdown: md, warnings, label, counts })
}

pub fn docx_font(cfg: &Config) -> String {
    cfg.s_or("report.docx_font", "Times New Roman")
}

#[allow(dead_code)]
pub fn year_of(d: NaiveDate) -> i32 {
    d.year()
}

pub fn cells_to_values(r: &[String]) -> Vec<Value> {
    r.iter().map(|c| cell(c)).collect()
}
