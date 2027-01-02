//! KiiScan — quản lý hồ sơ cấp phép, văn bản, báo cáo lãnh đạo & kế hoạch tuần. Chạy offline, gọn nhẹ.
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

mod calendar;
mod cli;
mod config;
mod db;
mod extract;
mod gui;
mod hanhchinh;
mod hoso;
mod jobs;
mod lanhdao;
mod log;
mod mdoc;
mod pdf;
mod planner;
mod report;
mod scanner;
mod summarize;
mod tabular;
mod templating;
mod timeutil;
mod xlsxw;
mod xml;

#[cfg(windows)]
fn attach_console() {
    // Chương trình dạng cửa sổ: khi chạy từ cmd/PowerShell thì gắn vào console cha để in kết quả.
    #[link(name = "kernel32")]
    extern "system" {
        fn AttachConsole(pid: u32) -> i32;
        fn GetStdHandle(n: u32) -> isize;
    }
    unsafe {
        let h = GetStdHandle(0xFFFF_FFF5); // STD_OUTPUT_HANDLE
        if h == 0 || h == -1 {
            AttachConsole(0xFFFF_FFFF); // ATTACH_PARENT_PROCESS
        }
    }
}

fn main() {
    // lỗi bất ngờ không làm sập chương trình: ghi nhật ký, thao tác đó báo lỗi
    std::panic::set_hook(Box::new(|info| {
        crate::log::warn(&format!("Lỗi nội bộ (đã chặn): {info}"));
    }));
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() || args[0] == "gui" {
        std::process::exit(gui::run());
    }
    #[cfg(windows)]
    attach_console();
    std::process::exit(cli::run(args));
}
