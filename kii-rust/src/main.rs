//! Kii bản Rust: cửa sổ + WebView2 gắn trực tiếp (không chụp hình trang như bản Flutter).
//!
//! - `app`   : trạng thái, tab, vòng lặp sự kiện (Windows)
//! - `store` : dữ liệu lưu trên máy (yêu thích, lịch sử, cài đặt)
//! - `import`: nhập Yêu thích từ trình duyệt khác và từ Kii bản cũ
//! - `feed`  : ảnh nền Bing, tin tức RSS
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]
#![cfg_attr(not(windows), allow(dead_code))]

#[cfg(windows)]
mod app;
mod auth;
mod ext;
mod feed;
mod http;
mod import;
mod net;
mod store;
mod sync;

#[cfg(windows)]
fn main() {
    app::run();
}

#[cfg(not(windows))]
fn main() {
    eprintln!("Kii bản Rust hiện chỉ chạy trên Windows.");
}
