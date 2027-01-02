use fltk::{prelude::*, *};
fn main() {
    let c = rusqlite::Connection::open_in_memory().unwrap();
    let v: i64 = c.query_row("select 1", [], |r| r.get(0)).unwrap();
    let re = regex::Regex::new(r"Số:\s*(\d+)").unwrap();
    println!("{} {:?}", v, re.captures("Số: 12").map(|c| c[1].to_string()));
    if std::env::args().any(|a| a == "--cli") { return; }
    let a = app::App::default();
    let mut w = window::Window::new(100, 100, 400, 300, "Tiếng Việt có dấu");
    frame::Frame::new(0, 0, 400, 200, "Xin chào — Ủy ban nhân dân");
    w.end(); w.show();
    app::add_timeout3(1.0, |_| app::quit());
    a.run().unwrap();
}
