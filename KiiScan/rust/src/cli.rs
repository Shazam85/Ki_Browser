//! Dòng lệnh (cùng lệnh với bản Python để Task Scheduler / script cũ vẫn chạy).
use crate::config::Config;
use crate::db::Db;
use crate::hoso::{vn, Store, FIELDS};
use crate::timeutil::{self as tu, parse_date};
use std::collections::BTreeMap;
use std::sync::atomic::AtomicBool;

const HELP: &str = "KiiScan — quản lý hồ sơ, văn bản, báo cáo lãnh đạo & kế hoạch tuần (offline)

Cách dùng: KiiScan [lệnh] [tùy chọn]   (không có lệnh = mở giao diện)

  scan [thư mục…] [--list]                 quét thay đổi ngay
  report --period day|yesterday|week|last_week|month|last_month|range
         [--date dd/mm/yyyy] [--from …] [--to …] [--format xlsx,docx,pdf,html,md,csv,txt] [--no-scan]
  plan [--date …] [--repeat-all] [--show]   lặp kế hoạch sang tuần sau
  week                                      hôm nay là tuần mấy
  add-folder <thư mục…> | remove-folder <thư mục…>
  run-job <tên lịch>                        chạy 1 lịch (dùng cho Task Scheduler)
  schedule run|install|uninstall|list
  hoso list|add|import|export|canh-bao|history [file] [--doanh-nghiep …] [--thu-tuc …] [--ngay-nhan …] … [--format xlsx,pdf]
  lanhdao --period month [--date …] [--from …] [--to …] [--format xlsx,docx,pdf]
  backup [--dir …] [--restore file.zip]
  ngay-nghi [--nam 2027] [--tu dd/mm/yyyy --so-ngay N]
  --version, --help";

fn out(s: &str) {
    println!("{s}");
}

struct Args {
    pos: Vec<String>,
    opt: BTreeMap<String, String>,
    flags: Vec<String>,
}

fn parse(argv: Vec<String>) -> Args {
    let mut a = Args { pos: vec![], opt: BTreeMap::new(), flags: vec![] };
    let mut it = argv.into_iter().peekable();
    while let Some(x) = it.next() {
        if let Some(k) = x.strip_prefix("--") {
            if let Some((k, v)) = k.split_once('=') {
                a.opt.insert(k.to_string(), v.to_string());
            } else if ["list", "no-scan", "repeat-all", "show", "help", "version"].contains(&k) {
                a.flags.push(k.to_string());
            } else if let Some(v) = it.next() {
                a.opt.insert(k.to_string(), v);
            }
        } else {
            a.pos.push(x);
        }
    }
    a
}

fn date_opt(a: &Args, k: &str) -> Result<Option<chrono::NaiveDate>, String> {
    match a.opt.get(k) {
        None => Ok(None),
        Some(s) => parse_date(s).map(Some).ok_or(format!("Ngày không hợp lệ: '{s}' (dùng dd/mm/yyyy)")),
    }
}

fn fmts(a: &Args) -> Option<Vec<String>> {
    a.opt.get("format").map(|f| f.split(',').map(|x| x.trim().to_string()).filter(|x| !x.is_empty()).collect())
}

fn abspath(p: &str) -> String {
    let pb = std::path::PathBuf::from(p);
    let abs = if pb.is_absolute() { pb } else { std::env::current_dir().map(|d| d.join(&pb)).unwrap_or(pb) };
    crate::db::normpath(&abs.to_string_lossy())
}

pub fn run(argv: Vec<String>) -> i32 {
    let a = parse(argv);
    if a.flags.iter().any(|f| f == "help") || a.pos.first().map(|s| s == "help").unwrap_or(false) {
        out(HELP);
        return 0;
    }
    if a.flags.iter().any(|f| f == "version") {
        out(env!("CARGO_PKG_VERSION"));
        return 0;
    }
    crate::log::set_echo(true);
    match run_inner(&a) {
        Ok(code) => code,
        Err(e) => {
            eprintln!("Lỗi: {e}");
            crate::log::warn(&e);
            1
        }
    }
}

fn run_inner(a: &Args) -> Result<i32, String> {
    let cmd = a.pos.first().cloned().unwrap_or_default();
    let mut cfg = Config::load();
    let db = Db::open_default().map_err(|e| format!("Không mở được CSDL: {e}"))?;
    let stop = AtomicBool::new(false);
    let today = tu::today();
    match cmd.as_str() {
        "week" => {
            let w = tu::week_info(today);
            out(&tu::vn_full(today));
            out(&format!("Tuần {:02}/{}: từ {} đến {} — năm {} có {} tuần", w.week, w.year, tu::fmt_date(w.monday), tu::fmt_date(w.sunday), w.year, w.weeks_in_year));
        }
        "add-folder" | "remove-folder" => {
            let mut f = cfg.strs("folders");
            for p in a.pos.iter().skip(1).map(|p| abspath(p)) {
                if cmd == "add-folder" { if !f.contains(&p) { f.push(p); } } else { f.retain(|x| *x != p); }
            }
            cfg.set("folders", serde_json::json!(f));
            cfg.save().map_err(|e| e.to_string())?;
            out(&format!("Đang theo dõi:\n  {}", f.join("\n  ")));
        }
        "scan" => {
            let folders: Vec<String> = a.pos.iter().skip(1).map(|p| abspath(p)).collect();
            if folders.is_empty() && cfg.strs("folders").is_empty() {
                out("Chưa có thư mục nào. Dùng: KiiScan add-folder <thư mục>");
                return Ok(1);
            }
            let r = crate::scanner::Scanner::new(&cfg, &db).scan(if folders.is_empty() { None } else { Some(folders) }, &|m| out(m), &stop, "manual");
            out(&r.summary_text());
            if a.flags.iter().any(|f| f == "list") {
                for (k, l) in [("MỚI", &r.new), ("ĐỔI", &r.modified), ("XÓA", &r.deleted)] {
                    for x in l { out(&format!("[{k}] {x}")); }
                }
            }
        }
        "report" => {
            if !a.flags.iter().any(|f| f == "no-scan") && cfg.b_or("report.scan_before_report", true) && !cfg.strs("folders").is_empty() {
                crate::scanner::Scanner::new(&cfg, &db).scan(None, &|_| {}, &stop, "trước báo cáo");
            }
            let period = a.opt.get("period").cloned().unwrap_or_else(|| "day".into());
            let start = date_opt(a, "from")?.or(date_opt(a, "date")?);
            let r = crate::report::build_report(&cfg, &db, &period, start, date_opt(a, "to")?, fmts(a), &|_| {})?;
            out(&format!("Kỳ: {} — {} mới, {} sửa, {} xóa", r.label, r.counts.0, r.counts.1, r.counts.2));
            for p in &r.paths { out(&format!("  -> {}", p.display())); }
            for w in &r.warnings { out(&format!("  [!] {w}")); }
        }
        "plan" => {
            let d = date_opt(a, "date")?.unwrap_or(today);
            let (p, paths) = crate::planner::create_next_week_plan(&cfg, &db, d, if a.flags.iter().any(|f| f == "repeat-all") { Some(true) } else { None })?;
            out(&format!("Kế hoạch tuần {:02}/{} ({} → {}): {} việc", p.week, p.year, vn(&p.start), vn(&p.end), p.tasks.len()));
            for x in &paths { out(&format!("  -> {}", x.display())); }
            if a.flags.iter().any(|f| f == "show") { out(&crate::planner::render_md(&p, &cfg)); }
        }
        "run-job" => {
            let name = a.pos.get(1).ok_or("Cần tên lịch")?;
            let job = cfg.arr("schedule.jobs").into_iter().find(|j| j["name"].as_str() == Some(name.as_str())).ok_or(format!("Không có lịch tên '{name}'"))?;
            out(&crate::jobs::run_job(&cfg, &db, &job)?);
        }
        "schedule" => match a.pos.get(1).map(|s| s.as_str()).unwrap_or("list") {
            "install" => out(&crate::jobs::install_windows_tasks(&cfg)),
            "uninstall" => out(&crate::jobs::uninstall_windows_tasks(&cfg)),
            "run" => {
                out("Bộ hẹn giờ đang chạy (Ctrl+C để dừng)…");
                loop {
                    let cfg = Config::load();
                    for m in crate::jobs::tick(&cfg, &db) { out(&m); }
                    std::thread::sleep(std::time::Duration::from_secs(30));
                }
            }
            _ => {
                for (n, t) in crate::jobs::next_runs(&cfg) { out(&format!("{n}: lần tới {t}")); }
                for c in crate::jobs::schtasks_commands(&cfg) { out(&format!("  {}", c.join(" "))); }
            }
        },
        "hoso" => return cmd_hoso(a, &cfg, &db),
        "gui-selftest" => {
            drop(db);
            return Ok(crate::gui::selftest(a.pos.get(1).map(|s| s.as_str()).unwrap_or("gui_selftest")));
        }
        "lanhdao" => {
            let period = a.opt.get("period").cloned().unwrap_or_else(|| "month".into());
            let start = date_opt(a, "from")?.or(date_opt(a, "date")?);
            let r = crate::lanhdao::build(&cfg, &db, &period, start, date_opt(a, "to")?, fmts(a), today)?;
            out(&r.summary);
            for p in &r.paths { out(&format!("  -> {}", p.display())); }
            for w in &r.warnings { out(&format!("  [!] {w}")); }
        }
        "backup" => {
            if let Some(z) = a.opt.get("restore") {
                drop(db);
                let n = crate::jobs::restore_backup(std::path::Path::new(z))?;
                out(&format!("Đã khôi phục {n} file."));
            } else {
                out(&format!("Đã sao lưu: {}", crate::jobs::make_backup(&cfg, a.opt.get("dir").map(std::path::PathBuf::from))?.display()));
            }
        }
        "ngay-nghi" => {
            let cal = crate::calendar::Calendar::new(&cfg);
            if let (Some(d), Some(n)) = (date_opt(a, "tu")?, a.opt.get("so-ngay").and_then(|n| n.parse::<i64>().ok())) {
                out(&format!("Nhận {} + {n} ngày làm việc -> hạn: {}", tu::fmt_date(d), tu::vn_full(cal.add_working_days(d, n))));
            } else {
                let y: i32 = a.opt.get("nam").and_then(|y| y.parse().ok()).unwrap_or(chrono::Datelike::year(&today));
                out(&format!("Ngày nghỉ lễ, Tết năm {y} (đã gồm nghỉ bù):"));
                for d in cal.holidays_in(y) { out(&format!("   {}", tu::vn_full(d))); }
            }
        }
        other => {
            out(&format!("Lệnh không hợp lệ: {other}\n\n{HELP}"));
            return Ok(2);
        }
    }
    Ok(0)
}

fn cmd_hoso(a: &Args, cfg: &Config, db: &Db) -> Result<i32, String> {
    let store = Store::new(db, cfg);
    let today = tu::today();
    match a.pos.get(1).map(|s| s.as_str()).unwrap_or("list") {
        "add" => {
            let data: BTreeMap<String, String> = FIELDS.iter().filter_map(|f| a.opt.get(&f.0.replace('_', "-")).map(|v| (f.0.to_string(), v.clone()))).collect();
            let id = store.save(&data, None, None)?;
            let r = store.get(id).ok_or("Không lưu được")?;
            out(&format!("Đã lưu {}: {} — hạn {} ({})", r.g("ma_ho_so"), r.g("thu_tuc"), vn(r.g("han_xl")), store.tinh_trang(&r, today).label));
        }
        "import" => {
            let f = a.pos.get(2).ok_or("Cần đường dẫn file Excel/CSV")?;
            let rows = crate::tabular::read_table(std::path::Path::new(f))?;
            let r = store.import_rows(&rows)?;
            out(&format!("Nhập xong: thêm {}, cập nhật {}, bỏ qua {} (cột nhận ra: {})", r.them, r.cap_nhat, r.bo_qua, r.cot.join(", ")));
            for e in r.loi.iter().take(20) { out(&format!("  [!] {e}")); }
        }
        "export" => {
            let f = fmts(a).unwrap_or_else(|| vec!["xlsx".into()]);
            for p in crate::lanhdao::export_list(cfg, db, &store.all(), &f, today)? { out(&format!("  -> {}", p.display())); }
        }
        "canh-bao" => {
            let cb = store.canh_bao(today);
            out(&crate::lanhdao::canh_bao_text(&cb));
            for (r, l) in cb.qua_han.iter().chain(cb.hom_nay.iter()).chain(cb.sap_han.iter()) {
                out(&format!("  [{l}] {} {} — {} — hạn {} — {}", r.g("ma_ho_so"), r.g("doanh_nghiep"), r.g("thu_tuc"), vn(r.g("han_xl")),
                    if r.g("can_bo").is_empty() { "chưa giao" } else { r.g("can_bo") }));
            }
            return Ok(if cb.qua_han.is_empty() { 0 } else { 2 });
        }
        "history" => {
            for (t, ma, _, act, c) in store.history(None, 100) { out(&format!("{} {ma} [{act}] {c}", tu::fmt_dt(t))); }
        }
        _ => {
            for r in store.all() {
                out(&format!("{:<18} {} → {}  {:<15} {:<28} {} — {}", r.g("ma_ho_so"), vn(r.g("ngay_nhan")), vn(r.g("han_xl")), r.g("trang_thai"),
                    store.tinh_trang(&r, today).label, r.g("doanh_nghiep"), r.g("thu_tuc")));
            }
        }
    }
    Ok(0)
}
