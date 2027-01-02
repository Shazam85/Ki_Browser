//! Kế hoạch tuần: lặp sang tuần sau (việc định kỳ, chuyển tiếp việc chưa xong), số tuần ISO, xuất Excel/Word/PDF.
//! Mỗi tuần 1 file JSON data/plans/json/2026-W52.json (cùng định dạng bản Python).
use crate::config::{data_path, resolve, Config};
use crate::db::Db;
use crate::report::{output_name, pdf_options, s, write_outputs, WriteReq};
use crate::timeutil::{self as tu, DAY_KEYS, VN_DAYS};
use crate::xlsxw::Book;
use chrono::{Duration, NaiveDate};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::path::PathBuf;

#[derive(Serialize, Deserialize, Clone, Debug, Default)]
pub struct Task {
    #[serde(default)]
    pub id: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub day: String,
    #[serde(default)]
    pub done: bool,
    #[serde(default)]
    pub source: String,
    #[serde(default)]
    pub note: String,
    #[serde(default)]
    pub priority: String,
    #[serde(default)]
    pub result: String,
}

#[derive(Serialize, Deserialize, Clone, Debug, Default)]
pub struct Plan {
    pub year: i32,
    pub week: u32,
    pub start: String,
    pub end: String,
    #[serde(default)]
    pub created: String,
    #[serde(default)]
    pub updated: String,
    #[serde(default)]
    pub goals: String,
    #[serde(default)]
    pub notes: String,
    #[serde(default)]
    pub review: String,
    #[serde(default)]
    pub tasks: Vec<Task>,
}

pub fn source_label(s: &str) -> &str {
    match s { "recurring" => "định kỳ", "carry" => "chuyển tiếp", "repeat" => "lặp lại", "manual" => "", x => x }
}

fn now_iso() -> String {
    chrono::Local::now().format("%Y-%m-%dT%H:%M:%S").to_string()
}

pub fn new_id() -> String {
    use std::sync::atomic::{AtomicU64, Ordering};
    static C: AtomicU64 = AtomicU64::new(0);
    let n = chrono::Local::now().timestamp_nanos_opt().unwrap_or(0) as u64 ^ (C.fetch_add(1, Ordering::Relaxed).wrapping_mul(0x9E3779B97F4A7C15));
    format!("{:08x}", (n ^ (n >> 29)) as u32)
}

pub fn plan_path(year: i32, week: u32) -> PathBuf {
    data_path(&format!("plans/json/{year}-W{week:02}.json"))
}

impl Plan {
    pub fn empty(year: i32, week: u32) -> Plan {
        let monday = tu::monday_of_iso_week(year, week);
        Plan { year, week, start: tu::iso(monday), end: tu::iso(monday + Duration::days(6)), created: now_iso(), updated: now_iso(), ..Default::default() }
    }
    pub fn load(year: i32, week: u32) -> Option<Plan> {
        serde_json::from_str(&std::fs::read_to_string(plan_path(year, week)).ok()?).ok()
    }
    pub fn load_or_create(year: i32, week: u32) -> Plan {
        Plan::load(year, week).unwrap_or_else(|| Plan::empty(year, week))
    }
    pub fn start_date(&self) -> NaiveDate {
        tu::from_iso(&self.start).unwrap_or_else(tu::today)
    }
    pub fn task_date(&self, day: &str) -> Option<NaiveDate> {
        DAY_KEYS.iter().position(|k| *k == day).map(|i| self.start_date() + Duration::days(i as i64))
    }
    pub fn add_task(&mut self, title: &str, day: &str, source: &str, note: &str) -> bool {
        let t = title.trim();
        if t.is_empty() || self.tasks.iter().any(|x| x.title.trim().to_lowercase() == t.to_lowercase() && x.day == day) {
            return false;
        }
        self.tasks.push(Task { id: new_id(), title: t.into(), day: day.into(), source: source.into(), note: note.into(), ..Default::default() });
        true
    }
}

pub fn week_review(cfg: &Config, db: &Db, prev: Option<&Plan>, reference: NaiveDate) -> String {
    let w = tu::week_info(reference);
    let mut lines = vec![];
    if let Some(p) = prev.filter(|p| !p.tasks.is_empty()) {
        let total = p.tasks.len();
        let done = p.tasks.iter().filter(|t| t.done).count();
        lines.push(format!("Tuần {:02}/{}: hoàn thành {done}/{total} việc ({}%).", w.week, w.year, done * 100 / total));
    }
    let mut c2 = cfg.clone();
    c2.set("summary.enabled", json!(false));
    let ctx = crate::report::build_context(&c2, db, "week", w.monday, w.sunday, &|_| {});
    let v = &ctx.v;
    lines.push(format!("Hoạt động file tuần {:02}: {} file tạo mới, {} file chỉnh sửa, {} file đã xóa.", w.week, v["so_moi"], v["so_sua"], v["so_xoa"]));
    let top: Vec<String> = v["ds_moi"].as_array().into_iter().chain(v["ds_sua"].as_array()).flatten().take(8)
        .filter_map(|x| x["ten_file"].as_str().map(String::from)).collect();
    if !top.is_empty() {
        lines.push(format!("File tiêu biểu: {}.", top.join("; ")));
    }
    lines.join(" ")
}

pub fn create_next_week_plan(cfg: &Config, db: &Db, reference: NaiveDate, repeat_all: Option<bool>) -> Result<(Plan, Vec<PathBuf>), String> {
    let cur = tu::week_info(reference);
    let nxt = tu::week_info(cur.monday + Duration::days(7));
    let prev = Plan::load(cur.year, cur.week);
    let mut plan = Plan::load_or_create(nxt.year, nxt.week);
    let repeat_all = repeat_all.unwrap_or_else(|| cfg.b("plan.repeat_all_tasks"));
    for k in DAY_KEYS {
        for t in cfg.strs(&format!("plan.recurring.{k}")) { plan.add_task(&t, k, "recurring", ""); }
    }
    for t in cfg.strs("plan.recurring.*") {
        for k in &DAY_KEYS[..5] { plan.add_task(&t, k, "recurring", ""); }
    }
    for t in cfg.strs("plan.recurring.week") { plan.add_task(&t, "", "recurring", ""); }
    if let Some(p) = &prev {
        let tag = format!("Tuần {:02}/{}", cur.week, cur.year);
        for t in &p.tasks {
            if t.source == "recurring" { continue; }
            if !t.done && cfg.b_or("plan.carry_over_unfinished", true) {
                plan.add_task(&t.title, &t.day, "carry", &format!("Chuyển tiếp từ {tag}"));
            } else if repeat_all {
                plan.add_task(&t.title, &t.day, "repeat", &format!("Lặp lại từ {tag}"));
            }
        }
        if plan.goals.is_empty() && !p.goals.is_empty() { plan.goals = p.goals.clone(); }
    }
    if cfg.b_or("plan.include_week_review", true) {
        plan.review = week_review(cfg, db, prev.as_ref(), reference);
    }
    let paths = save_plan(cfg, &mut plan, true)?;
    Ok((plan, paths))
}

pub fn render_md(plan: &Plan, cfg: &Config) -> String {
    let start = plan.start_date();
    let end = tu::from_iso(&plan.end).unwrap_or(start);
    let total = plan.tasks.len();
    let done = plan.tasks.iter().filter(|t| t.done).count();
    let mut l = vec![format!("# KẾ HOẠCH CÔNG VIỆC TUẦN {:02}/{}", plan.week, plan.year), String::new()];
    if !cfg.s("report.department").is_empty() { l.push(format!("**Đơn vị:** {}", cfg.s("report.department"))); }
    if !cfg.s("report.author").is_empty() { l.push(format!("**Người lập:** {}", cfg.s("report.author"))); }
    l.push(format!("**Thời gian:** từ Thứ Hai, ngày {} đến Chủ Nhật, ngày {}", tu::fmt_date(start), tu::fmt_date(end)));
    l.push(format!("**Tuần thứ:** {:02} / {} tuần của năm {}", plan.week, tu::week_info(start).weeks_in_year, plan.year));
    l.push(format!("**Ngày lập:** {}", tu::vn_full(tu::today())));
    l.push(format!("**Tiến độ:** {done}/{total} việc đã hoàn thành"));
    l.push(String::new());
    if !plan.goals.is_empty() { l.extend(["## Mục tiêu tuần".into(), String::new(), plan.goals.clone(), String::new()]); }
    if !plan.review.is_empty() { l.extend(["## Tổng kết tuần trước".into(), String::new(), plan.review.clone(), String::new()]); }
    l.extend(["## Bảng tổng hợp".into(), String::new(), "| Thứ | Ngày | Số việc | Đã xong |".into(), "|---|---|---|---|".into()]);
    for (i, k) in DAY_KEYS.iter().enumerate() {
        let ts: Vec<&Task> = plan.tasks.iter().filter(|t| t.day == *k).collect();
        l.push(format!("| {} | {} | {} | {} |", VN_DAYS[i], tu::fmt_date(start + Duration::days(i as i64)), ts.len(), ts.iter().filter(|t| t.done).count()));
    }
    l.push(String::new());
    l.extend(["## Chi tiết theo ngày".into(), String::new()]);
    let line = |t: &Task| {
        let extra: Vec<String> = [if t.priority.is_empty() { String::new() } else { format!("ưu tiên: {}", t.priority) }, source_label(&t.source).to_string(),
            t.note.clone(), if t.result.is_empty() { String::new() } else { format!("kết quả: {}", t.result) }].into_iter().filter(|x| !x.is_empty()).collect();
        format!("- [{}] {}{}", if t.done { "x" } else { " " }, t.title, if extra.is_empty() { String::new() } else { format!(" *({})*", extra.join("; ")) })
    };
    let week_tasks: Vec<&Task> = plan.tasks.iter().filter(|t| !DAY_KEYS.contains(&t.day.as_str())).collect();
    if !week_tasks.is_empty() {
        l.extend(["### Cả tuần".into(), String::new()]);
        l.extend(week_tasks.iter().map(|t| line(t)));
        l.push(String::new());
    }
    for (i, k) in DAY_KEYS.iter().enumerate() {
        let ts: Vec<&Task> = plan.tasks.iter().filter(|t| t.day == *k).collect();
        if ts.is_empty() && i >= 5 { continue; }
        l.push(format!("### {} — ngày {}", VN_DAYS[i], tu::fmt_date(start + Duration::days(i as i64))));
        l.push(String::new());
        if ts.is_empty() { l.push("- (chưa có việc)".into()) } else { l.extend(ts.iter().map(|t| line(t))) }
        l.push(String::new());
    }
    if !plan.notes.is_empty() { l.extend(["## Ghi chú".into(), String::new(), plan.notes.clone(), String::new()]); }
    let upd = chrono::NaiveDateTime::parse_from_str(&plan.updated, "%Y-%m-%dT%H:%M:%S").map(|d| d.format("%d/%m/%Y %H:%M").to_string()).unwrap_or_default();
    l.push(format!("*Kế hoạch được tạo bởi KiiScan. Cập nhật lúc {upd}.*"));
    l.join("\n")
}

pub fn save_plan(cfg: &Config, plan: &mut Plan, export: bool) -> Result<Vec<PathBuf>, String> {
    plan.updated = now_iso();
    let p = plan_path(plan.year, plan.week);
    let tmp = p.with_extension("json.tmp");
    std::fs::write(&tmp, serde_json::to_string_pretty(plan).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    std::fs::rename(&tmp, &p).map_err(|e| e.to_string())?;
    let mut out = vec![p];
    if !export {
        return Ok(out);
    }
    let start = plan.start_date();
    let end = tu::from_iso(&plan.end).unwrap_or(start);
    let base = output_name(&cfg.s("plan.name_pattern"), "KeHoach", start, end, "KeHoach_{nam}-W{tuan:02d}_{tu}_den_{den}");
    let md = render_md(plan, cfg);
    let title = format!("Kế hoạch tuần {}/{}", plan.week, plan.year);
    let mut po = pdf_options(cfg, None, &title);
    po.landscape = false;
    let pl = plan.clone();
    let accent = cfg.s_or("report.accent_color", "#1F3864");
    let mk = move |path: &std::path::Path| {
        let mut b = Book::new(&accent);
        let mut sh = b.sheet(&format!("Tuần {:02}-{}", pl.week, pl.year));
        sh.title(&format!("KẾ HOẠCH CÔNG VIỆC TUẦN {:02}/{}", pl.week, pl.year));
        sh.kv("Thời gian", &format!("Thứ Hai {} – Chủ Nhật {}", tu::fmt_date(start), tu::fmt_date(end)));
        sh.kv("Ngày lập", &tu::vn_full(tu::today()));
        for (lbl, v) in [("Mục tiêu", &pl.goals), ("Tổng kết tuần trước", &pl.review), ("Ghi chú", &pl.notes)] {
            if !v.is_empty() { sh.kv(lbl, v); }
        }
        sh.blank();
        let mut tasks = pl.tasks.clone();
        tasks.sort_by_key(|t| DAY_KEYS.iter().position(|k| *k == t.day).map(|i| i as i64).unwrap_or(-1));
        let rows: Vec<Vec<Value>> = tasks.iter().enumerate().map(|(i, t)| {
            let d = pl.task_date(&t.day);
            let idx = DAY_KEYS.iter().position(|k| *k == t.day);
            vec![json!(i + 1), s(idx.map(|i| VN_DAYS[i]).unwrap_or("Cả tuần")), s(&d.map(tu::fmt_date).unwrap_or_default()), s(&t.title), s(&t.priority),
                s(if t.done { "Đã xong" } else { "Chưa xong" }), s(source_label(&t.source)), s(&t.note), s(&t.result)]
        }).collect();
        sh.table(&["STT", "Thứ", "Ngày", "Công việc", "Ưu tiên", "Trạng thái", "Nguồn", "Ghi chú", "Kết quả"].map(String::from), &rows,
            &[6.0, 11.0, 12.0, 50.0, 10.0, 12.0, 12.0, 30.0, 30.0], true);
        b.save(path)
    };
    let formats: Vec<String> = { let f = cfg.strs("plan.formats"); if f.is_empty() { vec!["xlsx".into(), "docx".into(), "pdf".into()] } else { f } }
        .into_iter().filter(|f| f != "csv").collect();
    let (paths, _w) = write_outputs(WriteReq { md: &md, title: &title, out_dir: resolve(&cfg.s_or("plan.output_dir", "plans")), base, formats, overwrite: true,
        csv: None, xlsx: Some(Box::new(mk)), pdf: po, docx_font: crate::report::docx_font(cfg) })?;
    crate::log::info(&format!("Đã lưu kế hoạch tuần {}/{}", plan.week, plan.year));
    out.extend(paths);
    Ok(out)
}
