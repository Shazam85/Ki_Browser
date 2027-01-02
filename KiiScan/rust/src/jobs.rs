//! Công việc theo lịch (quét, báo cáo, kế hoạch, báo cáo lãnh đạo, cảnh báo, sao lưu), bộ hẹn giờ trong ứng dụng,
//! Windows Task Scheduler và sao lưu / khôi phục dữ liệu.
use crate::config::{data_dir, data_path, resolve, Config};
use crate::db::Db;
use crate::timeutil::{self as tu, DAY_KEYS};
use chrono::{Local, NaiveDateTime, Timelike};
use serde_json::Value;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::AtomicBool;

pub const ACTIONS: &[(&str, &str)] = &[("scan", "Quét thay đổi"), ("scan_report", "Quét + lập báo cáo"), ("report", "Chỉ lập báo cáo"),
    ("weekly_plan", "Lập kế hoạch tuần sau (+ báo cáo tuần)"), ("lanhdao_report", "Báo cáo lãnh đạo (hồ sơ, cảnh báo hạn, văn bản)"),
    ("canh_bao", "Kiểm tra hồ sơ quá hạn / sắp đến hạn"), ("backup", "Sao lưu dữ liệu")];

fn base(p: &Path) -> String {
    p.file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default()
}

pub fn run_job(cfg: &Config, db: &Db, job: &Value) -> Result<String, String> {
    let action = job["action"].as_str().unwrap_or("scan");
    let name = job["name"].as_str().unwrap_or("");
    let period = job["period"].as_str().unwrap_or("day");
    let mut msgs = vec![];
    let stop = AtomicBool::new(false);
    if matches!(action, "scan" | "scan_report" | "weekly_plan") {
        let r = crate::scanner::Scanner::new(cfg, db).scan(None, &|_| {}, &stop, &format!("lịch:{name}"));
        msgs.push(r.summary_text());
    }
    if matches!(action, "scan_report" | "report") {
        let r = crate::report::build_report(cfg, db, period, None, None, None, &|_| {})?;
        msgs.push(format!("Báo cáo: {}", r.paths.iter().map(|p| base(p)).collect::<Vec<_>>().join(", ")));
    }
    if action == "weekly_plan" {
        let r = crate::report::build_report(cfg, db, "week", None, None, None, &|_| {})?;
        msgs.push(format!("Báo cáo tuần: {}", r.paths.iter().map(|p| base(p)).collect::<Vec<_>>().join(", ")));
        let (p, _) = crate::planner::create_next_week_plan(cfg, db, tu::today(), None)?;
        msgs.push(format!("Đã lập kế hoạch tuần {:02}/{} ({} việc)", p.week, p.year, p.tasks.len()));
    }
    if action == "lanhdao_report" {
        let r = crate::lanhdao::build(cfg, db, if period == "day" { "week" } else { period }, None, None, None, tu::today())?;
        msgs.push(format!("Báo cáo lãnh đạo: {}", r.paths.iter().map(|p| base(p)).collect::<Vec<_>>().join(", ")));
    }
    if action == "canh_bao" {
        msgs.push(crate::lanhdao::canh_bao_text(&crate::hoso::Store::new(db, cfg).canh_bao(tu::today())));
    }
    if action == "backup" {
        msgs.push(format!("Sao lưu: {}", base(&make_backup(cfg, None)?)));
    }
    let text = msgs.join(" | ");
    crate::log::info(&format!("[{name}] {text}"));
    Ok(text)
}

// ------------------------------------------------------------------ hẹn giờ trong ứng dụng
fn local_ts(t: NaiveDateTime) -> f64 {
    use chrono::TimeZone;
    Local.from_local_datetime(&t).earliest().map(|d| d.timestamp() as f64).unwrap_or(0.0)
}

pub fn is_due(job: &Value, now: NaiveDateTime, last_run: Option<f64>, catch_up: bool) -> bool {
    if !job.get("enabled").and_then(|v| v.as_bool()).unwrap_or(true) {
        return false;
    }
    let now_ts = local_ts(now);
    if let Some(every) = job.get("every_minutes").and_then(|v| v.as_f64()).filter(|v| *v > 0.0) {
        return last_run.map(|l| now_ts - l >= every * 60.0).unwrap_or(true);
    }
    let days: Vec<String> = job.get("days").and_then(|v| v.as_array()).map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect()).unwrap_or_default();
    if !days.is_empty() && !days.iter().any(|d| d == DAY_KEYS[tu::weekday_idx(now.date())]) {
        return false;
    }
    let t = job.get("time").and_then(|v| v.as_str()).unwrap_or("17:00");
    let Some((hh, mm)) = t.split_once(':').and_then(|(a, b)| Some((a.trim().parse::<u32>().ok()?, b.trim().parse::<u32>().ok()?))) else { return false };
    let Some(target) = now.date().and_hms_opt(hh, mm, 0) else { return false };
    if now < target {
        return false;
    }
    let target_ts = local_ts(target);
    if matches!(last_run, Some(l) if l >= target_ts) {
        return false;
    }
    catch_up || (now - target).num_seconds() <= 300
}

fn state_path() -> PathBuf {
    data_path("schedule_state.json")
}

pub fn load_state() -> serde_json::Map<String, Value> {
    std::fs::read_to_string(state_path()).ok().and_then(|s| serde_json::from_str(&s).ok()).unwrap_or_default()
}

/// Một lượt kiểm tra lịch; trả về các thông báo.
pub fn tick(cfg: &Config, db: &Db) -> Vec<String> {
    let mut out = vec![];
    if !cfg.b("schedule.enabled") {
        return out;
    }
    let mut state = load_state();
    let now = Local::now().naive_local();
    for job in cfg.arr("schedule.jobs") {
        let name = job["name"].as_str().unwrap_or("?").to_string();
        if is_due(&job, now, state.get(&name).and_then(|v| v.as_f64()), cfg.b_or("schedule.catch_up", true)) {
            state.insert(name.clone(), Value::from(tu::now_ts()));
            let _ = std::fs::write(state_path(), Value::Object(state.clone()).to_string());
            out.push(match run_job(cfg, db, &job) {
                Ok(m) => format!("[Lịch {name}] {m}"),
                Err(e) => { crate::log::warn(&format!("Lỗi khi chạy lịch {name}: {e}")); format!("[Lịch {name}] LỖI: {e}") }
            });
        }
    }
    out
}

pub fn next_runs(cfg: &Config) -> Vec<(String, String)> {
    let now = Local::now().naive_local();
    cfg.arr("schedule.jobs").iter().filter(|j| j["enabled"].as_bool().unwrap_or(true)).map(|j| {
        let name = j["name"].as_str().unwrap_or("").to_string();
        if let Some(e) = j["every_minutes"].as_f64().filter(|v| *v > 0.0) { return (name, format!("mỗi {e:.0} phút")); }
        let t = j["time"].as_str().unwrap_or("17:00");
        let days: Vec<String> = j["days"].as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect()).unwrap_or_default();
        for i in 0..8 {
            let d = now.date() + chrono::Duration::days(i);
            if !days.is_empty() && !days.iter().any(|k| k == DAY_KEYS[tu::weekday_idx(d)]) { continue; }
            if let Some((h, m)) = t.split_once(':').and_then(|(a, b)| Some((a.parse::<u32>().ok()?, b.parse::<u32>().ok()?))) {
                if i > 0 || (h, m) > (now.hour(), now.minute()) { return (name, format!("{} {}", tu::weekday_name(d), format!("{} {t}", tu::fmt_date(d)))); }
            }
        }
        (name, String::new())
    }).collect()
}

// ------------------------------------------------------------------ Windows Task Scheduler
pub const TASK_FOLDER: &str = "KiiScan";

fn hidden_cmd(prog: &str) -> std::process::Command {
    #[allow(unused_mut)]
    let mut c = std::process::Command::new(prog);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        c.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    c
}

pub fn schtasks_commands(cfg: &Config) -> Vec<Vec<String>> {
    let exe = std::env::current_exe().map(|p| p.display().to_string()).unwrap_or_else(|_| "KiiScan.exe".into());
    cfg.arr("schedule.jobs").iter().filter(|j| j["enabled"].as_bool().unwrap_or(true)).map(|j| {
        let name = j["name"].as_str().unwrap_or("Job");
        let tr = format!("\"{exe}\" run-job \"{name}\"");
        let mut c: Vec<String> = ["schtasks", "/Create", "/F", "/TN"].iter().map(|s| s.to_string()).collect();
        c.push(format!("{TASK_FOLDER}\\{name}"));
        c.push("/TR".into());
        c.push(tr);
        if let Some(m) = j["every_minutes"].as_f64().filter(|v| *v > 0.0) {
            c.extend(["/SC".into(), "MINUTE".into(), "/MO".into(), (m.max(1.0) as i64).to_string()]);
        } else {
            c.extend(["/ST".into(), j["time"].as_str().unwrap_or("17:00").to_string()]);
            let days: Vec<String> = j["days"].as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(|s| s.to_uppercase())).collect()).unwrap_or_default();
            if !days.is_empty() && days.len() < 7 { c.extend(["/SC".into(), "WEEKLY".into(), "/D".into(), days.join(",")]); } else { c.extend(["/SC".into(), "DAILY".into()]); }
        }
        c
    }).collect()
}

pub fn install_windows_tasks(cfg: &Config) -> String {
    if !cfg!(windows) {
        return format!("Chỉ hỗ trợ trên Windows. Trên Linux/macOS hãy dùng cron, vd: */60 * * * * {} run-job QuetDinhKy",
            std::env::current_exe().map(|p| p.display().to_string()).unwrap_or_default());
    }
    let out: Vec<String> = schtasks_commands(cfg).iter().map(|c| {
        let r = hidden_cmd(&c[0]).args(&c[1..]).output();
        let name = c[4].rsplit('\\').next().unwrap_or("");
        match r {
            Ok(o) if o.status.success() => format!("{name}: OK"),
            Ok(o) => format!("{name}: LỖI {}", String::from_utf8_lossy(if o.stderr.is_empty() { &o.stdout } else { &o.stderr }).trim()),
            Err(e) => format!("{name}: LỖI {e}"),
        }
    }).collect();
    if out.is_empty() { "Không có lịch nào đang bật.".into() } else { out.join("\n") }
}

pub fn uninstall_windows_tasks(cfg: &Config) -> String {
    if !cfg!(windows) {
        return "Chỉ hỗ trợ trên Windows.".into();
    }
    cfg.arr("schedule.jobs").iter().map(|j| {
        let name = j["name"].as_str().unwrap_or("");
        let ok = hidden_cmd("schtasks").args(["/Delete", "/F", "/TN", &format!("{TASK_FOLDER}\\{name}")]).output().map(|o| o.status.success()).unwrap_or(false);
        let _ = hidden_cmd("schtasks").args(["/Delete", "/F", "/TN", &format!("KiScan\\{name}")]).output(); // bản KiScan cũ
        format!("{name}: {}", if ok { "đã xóa" } else { "không có" })
    }).collect::<Vec<_>>().join("\n")
}

// ------------------------------------------------------------------ sao lưu / khôi phục
pub fn make_backup(cfg: &Config, dest: Option<PathBuf>) -> Result<PathBuf, String> {
    let dest = dest.unwrap_or_else(|| resolve(&cfg.s_or("backup.dir", "backup")));
    std::fs::create_dir_all(&dest).map_err(|e| e.to_string())?;
    let root = data_dir();
    let out = dest.join(format!("KiiScan_SaoLuu_{}.zip", Local::now().format("%Y%m%d_%H%M%S")));
    let snap = std::env::temp_dir().join(format!("kiiscan_snap_{}.db", std::process::id()));
    let _ = std::fs::remove_file(&snap);
    {
        let db = Db::open_default().map_err(|e| e.to_string())?;
        db.conn.execute("VACUUM INTO ?", [snap.to_string_lossy().to_string()]).map_err(|e| e.to_string())?;
    }
    let f = std::fs::File::create(&out).map_err(|e| e.to_string())?;
    let mut z = zip::ZipWriter::new(f);
    let opt = zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated);
    let mut stack = vec![root.clone()];
    while let Some(d) = stack.pop() {
        let Ok(rd) = std::fs::read_dir(&d) else { continue };
        for e in rd.flatten() {
            let p = e.path();
            let name = e.file_name().to_string_lossy().to_string();
            if p.is_dir() {
                if !["backup", "reports", "__pycache__"].contains(&name.as_str()) && p != dest { stack.push(p); }
                continue;
            }
            if name.ends_with(".db-wal") || name.ends_with(".db-shm") || name.ends_with(".tmp") || name.contains(".log") { continue; }
            let rel = p.strip_prefix(&root).unwrap_or(&p).to_string_lossy().replace('\\', "/");
            let src = if name == "kiiscan.db" { snap.clone() } else { p.clone() };
            let mut data = vec![];
            if std::fs::File::open(&src).and_then(|mut f| f.read_to_end(&mut data)).is_err() { continue; }
            z.start_file(rel, opt).map_err(|e| e.to_string())?;
            z.write_all(&data).map_err(|e| e.to_string())?;
        }
    }
    z.finish().map_err(|e| e.to_string())?;
    let _ = std::fs::remove_file(&snap);
    let keep = cfg.i("backup.keep", 30).max(0) as usize;
    if let Ok(rd) = std::fs::read_dir(&dest) {
        let mut olds: Vec<PathBuf> = rd.flatten().map(|e| e.path()).filter(|p| base(p).starts_with("KiiScan_SaoLuu_") && base(p).ends_with(".zip")).collect();
        olds.sort();
        if keep > 0 && olds.len() > keep {
            for p in &olds[..olds.len() - keep] { let _ = std::fs::remove_file(p); }
        }
    }
    crate::log::info(&format!("Đã sao lưu dữ liệu: {}", out.display()));
    Ok(out)
}

/// Giải nén bản sao lưu đè lên thư mục dữ liệu (đóng CSDL trước khi gọi).
pub fn restore_backup(zip_path: &Path) -> Result<usize, String> {
    let root = data_dir();
    let mut z = zip::ZipArchive::new(std::fs::File::open(zip_path).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    let mut n = 0;
    for i in 0..z.len() {
        let mut f = z.by_index(i).map_err(|e| e.to_string())?;
        let Some(rel) = f.enclosed_name() else { continue }; // chặn đường dẫn ra ngoài
        if f.is_dir() { continue; }
        let target = root.join(rel);
        if let Some(p) = target.parent() { std::fs::create_dir_all(p).map_err(|e| e.to_string())?; }
        let mut data = vec![];
        f.read_to_end(&mut data).map_err(|e| e.to_string())?;
        std::fs::write(&target, data).map_err(|e| e.to_string())?;
        n += 1;
    }
    for suf in ["kiiscan.db-wal", "kiiscan.db-shm"] { let _ = std::fs::remove_file(root.join(suf)); }
    crate::log::info(&format!("Đã khôi phục {n} file từ {}", zip_path.display()));
    Ok(n)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[test]
    fn due() {
        let job = json!({"time": "17:30", "days": ["fri"], "enabled": true});
        let fri = chrono::NaiveDate::from_ymd_opt(2026, 12, 18).unwrap().and_hms_opt(17, 31, 0).unwrap();
        assert!(is_due(&job, fri, None, true));
        assert!(!is_due(&job, fri - chrono::Duration::minutes(31), None, true));
        assert!(!is_due(&job, fri - chrono::Duration::hours(23), None, true));
    }
}
