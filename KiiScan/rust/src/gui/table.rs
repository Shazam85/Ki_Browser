//! Bảng dữ liệu (Fl_Table_Row): tiêu đề cột, tô màu từng dòng, chọn nhiều dòng, nháy đúp, tự chia độ rộng cột.
use fltk::{app, draw, enums::*, prelude::*, table};
use std::cell::RefCell;
use std::rc::Rc;

#[derive(Default)]
pub struct Data {
    pub headers: Vec<String>,
    pub weights: Vec<f32>,
    pub rows: Vec<Vec<String>>,
    pub colors: Vec<Option<Color>>,
    pub ids: Vec<i64>,
    last_w: i32,
}

#[derive(Clone)]
pub struct DataTable {
    pub t: table::TableRow,
    pub d: Rc<RefCell<Data>>,
}

impl DataTable {
    pub fn new(headers: &[&str], weights: &[f32]) -> DataTable {
        let mut t = table::TableRow::default();
        t.set_type(table::TableRowSelectMode::Multi);
        t.set_col_header(true);
        t.set_col_resize(true);
        t.set_row_height_all(fltk::app::font_size() + 10);
        t.set_col_header_height(fltk::app::font_size() + 12);
        t.end();
        let d = Rc::new(RefCell::new(Data {
            headers: headers.iter().map(|s| s.to_string()).collect(),
            weights: weights.to_vec(),
            ..Default::default()
        }));
        t.set_cols(headers.len() as i32);
        let dd = d.clone();
        t.draw_cell(move |t, ctx, row, col, x, y, w, h| {
            let c = super::theme::cur();
            match ctx {
                table::TableContext::StartPage => {
                    let mut d = dd.borrow_mut();
                    let avail = t.w() - 20;
                    if avail != d.last_w && avail > 50 {
                        d.last_w = avail;
                        let sum: f32 = d.weights.iter().sum::<f32>().max(0.01);
                        let n = d.headers.len();
                        for i in 0..n {
                            let wt = d.weights.get(i).copied().unwrap_or(1.0);
                            t.set_col_width(i as i32, ((avail as f32) * wt / sum).max(30.0) as i32);
                        }
                    }
                    draw::set_font(Font::Helvetica, app::font_size());
                }
                table::TableContext::ColHeader => {
                    let d = dd.borrow();
                    draw::push_clip(x, y, w, h);
                    draw::draw_rect_fill(x, y, w, h, c.header);
                    draw::set_draw_color(c.border);
                    draw::draw_rect(x, y, w, h);
                    draw::set_draw_color(c.fg);
                    draw::set_font(Font::HelveticaBold, app::font_size());
                    draw::draw_text2(d.headers.get(col as usize).map(|s| s.as_str()).unwrap_or(""), x + 4, y, w - 8, h, Align::Left);
                    draw::set_font(Font::Helvetica, app::font_size());
                    draw::pop_clip();
                }
                table::TableContext::Cell => {
                    let d = dd.borrow();
                    let selected = t.row_selected(row);
                    draw::push_clip(x, y, w, h);
                    let bg = if selected { c.select } else if row % 2 == 1 { blend(c.panel, c.header, 0.35) } else { c.panel };
                    draw::draw_rect_fill(x, y, w, h, bg);
                    let fg = d.colors.get(row as usize).copied().flatten().unwrap_or(c.fg);
                    draw::set_draw_color(fg);
                    let txt = d.rows.get(row as usize).and_then(|r| r.get(col as usize)).map(|s| s.as_str()).unwrap_or("");
                    draw::draw_text2(&fit(txt, w - 8), x + 4, y, w - 8, h, Align::Left | Align::Clip);
                    draw::set_draw_color(blend(c.border, c.panel, 0.5));
                    draw::draw_line(x, y + h - 1, x + w, y + h - 1);
                    draw::pop_clip();
                }
                _ => {}
            }
        });
        DataTable { t, d }
    }

    pub fn set(&mut self, rows: Vec<Vec<String>>, colors: Vec<Option<Color>>, ids: Vec<i64>) {
        {
            let mut d = self.d.borrow_mut();
            d.rows = rows;
            d.colors = colors;
            d.ids = ids;
        }
        let n = self.d.borrow().rows.len() as i32;
        self.t.set_rows(n);
        self.t.set_row_height_all(app::font_size() + 10);
        self.t.set_col_header_height(app::font_size() + 12);
        self.d.borrow_mut().last_w = 0;
        self.t.redraw();
    }

    pub fn selected(&mut self) -> Vec<usize> {
        let n = self.d.borrow().rows.len();
        (0..n).filter(|i| self.t.row_selected(*i as i32)).collect()
    }

    pub fn selected_ids(&mut self) -> Vec<i64> {
        let sel = self.selected();
        let d = self.d.borrow();
        sel.into_iter().filter_map(|i| d.ids.get(i).copied()).collect()
    }

    pub fn first_id(&mut self) -> Option<i64> {
        self.selected_ids().into_iter().next()
    }

    pub fn row_text(&self, i: usize) -> Vec<String> {
        self.d.borrow().rows.get(i).cloned().unwrap_or_default()
    }

    /// Gửi thông điệp khi nháy đúp hoặc nhấn Enter trên một dòng.
    pub fn on_activate<F: FnMut() + 'static>(&mut self, mut f: F) {
        self.t.handle(move |_t, ev| {
            if (ev == Event::Released && app::event_clicks()) || (ev == Event::KeyUp && app::event_key() == Key::Enter) {
                f();
                return true;
            }
            false
        });
    }

    pub fn redraw(&mut self) {
        self.d.borrow_mut().last_w = 0;
        self.t.redraw();
    }
}

pub fn blend(a: Color, b: Color, t: f32) -> Color {
    let (r1, g1, b1) = a.to_rgb();
    let (r2, g2, b2) = b.to_rgb();
    let m = |x: u8, y: u8| (x as f32 * (1.0 - t) + y as f32 * t) as u8;
    Color::from_rgb(m(r1, r2), m(g1, g2), m(b1, b2))
}

/// Cắt chữ vừa ô, thêm "…".
fn fit(s: &str, w: i32) -> String {
    let s = s.replace('\n', " ");
    if draw::width(&s) as i32 <= w {
        return s;
    }
    let mut out = String::new();
    for c in s.chars() {
        if draw::width(&format!("{out}{c}…")) as i32 > w {
            break;
        }
        out.push(c);
    }
    out + "…"
}
