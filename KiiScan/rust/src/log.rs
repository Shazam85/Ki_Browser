//! Nhật ký: ghi data/kiiscan.log (xoay vòng 2 MB × 3) + hàng đợi cho tab Nhật ký trên giao diện.
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::sync::Mutex;

static SINK: Mutex<Option<Vec<String>>> = Mutex::new(None);
static ECHO: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

pub fn set_echo(on: bool) {
    ECHO.store(on, std::sync::atomic::Ordering::Relaxed);
}

/// Bật hàng đợi để giao diện lấy các dòng nhật ký mới.
pub fn enable_queue() {
    *SINK.lock().unwrap() = Some(Vec::new());
}

pub fn drain() -> Vec<String> {
    SINK.lock().unwrap().as_mut().map(std::mem::take).unwrap_or_default()
}

fn write(level: &str, msg: &str) {
    let now = chrono::Local::now();
    let line = format!("{} {} {}", now.format("%d/%m/%Y %H:%M:%S"), level, msg);
    let path = crate::config::data_path("kiiscan.log");
    if fs::metadata(&path).map(|m| m.len() > 2_000_000).unwrap_or(false) {
        for i in (1..3).rev() {
            let _ = fs::rename(path.with_extension(format!("log.{i}")), path.with_extension(format!("log.{}", i + 1)));
        }
        let _ = fs::rename(&path, path.with_extension("log.1"));
    }
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(&path) {
        let _ = writeln!(f, "{line}");
    }
    if ECHO.load(std::sync::atomic::Ordering::Relaxed) && level != "INFO" {
        eprintln!("{msg}");
    }
    if let Ok(mut g) = SINK.lock() {
        if let Some(q) = g.as_mut() {
            q.push(format!("{}  {}", now.format("%H:%M:%S"), msg));
        }
    }
}

pub fn info(msg: &str) {
    write("INFO", msg);
}

pub fn warn(msg: &str) {
    write("WARNING", msg);
}
