//! Ghi Excel (.xlsx) bằng rust_xlsxwriter: tiêu đề bảng tô màu, cố định dòng đầu, lọc, khổ ngang vừa trang.
use rust_xlsxwriter::{Color, Format, FormatAlign, FormatBorder, Workbook, Worksheet};
use serde_json::Value;

pub struct Book {
    wb: Workbook,
    accent: u32,
    names: Vec<String>,
}

pub struct Sheet<'a> {
    ws: &'a mut Worksheet,
    row: u32,
    accent: u32,
}

fn sheet_name(n: &str, used: &[String]) -> String {
    let mut s: String = n.chars().map(|c| if "[]:*?/\\".contains(c) { '-' } else { c }).collect();
    s = s.trim_matches('\'').chars().take(31).collect();
    if s.is_empty() { s = "Sheet".into(); }
    let base = s.clone();
    let mut i = 2;
    while used.iter().any(|u| u.to_lowercase() == s.to_lowercase()) {
        let suffix = format!(" ({i})");
        s = base.chars().take(31 - suffix.chars().count()).collect::<String>() + &suffix;
        i += 1;
    }
    s
}

pub fn accent_u32(hex: &str) -> u32 {
    u32::from_str_radix(hex.trim_start_matches('#'), 16).unwrap_or(0x1F3864)
}

impl Book {
    pub fn new(accent_hex: &str) -> Book {
        Book { wb: Workbook::new(), accent: accent_u32(accent_hex), names: vec![] }
    }

    pub fn sheet(&mut self, name: &str) -> Sheet<'_> {
        let n = sheet_name(name, &self.names);
        self.names.push(n.clone());
        let ws = self.wb.add_worksheet();
        let _ = ws.set_name(&n);
        let _ = ws.set_landscape();
        ws.set_paper_size(9);
        ws.set_print_fit_to_pages(1, 0);
        Sheet { ws, row: 0, accent: self.accent }
    }

    pub fn save(mut self, path: &std::path::Path) -> Result<(), String> {
        if self.names.is_empty() {
            self.sheet("Sheet1");
        }
        self.wb.save(path).map_err(|e| e.to_string())
    }
}

fn is_light(c: u32) -> bool {
    let (r, g, b) = ((c >> 16) & 255, (c >> 8) & 255, c & 255);
    (r * 299 + g * 587 + b * 114) / 1000 > 150
}

impl Sheet<'_> {
    pub fn title(&mut self, text: &str) {
        let f = Format::new().set_bold().set_font_size(14).set_font_color(Color::RGB(self.accent));
        let _ = self.ws.write_string_with_format(self.row, 0, text, &f);
        self.row += 1;
    }

    pub fn kv(&mut self, k: &str, v: &str) {
        let b = Format::new().set_bold();
        let _ = self.ws.write_string_with_format(self.row, 0, k, &b);
        let _ = self.ws.write_string(self.row, 1, v);
        self.row += 1;
    }

    pub fn blank(&mut self) {
        self.row += 1;
    }

    pub fn table(&mut self, header: &[String], rows: &[Vec<Value>], widths: &[f64], filter_freeze: bool) {
        let fg = if is_light(self.accent) { Color::Black } else { Color::White };
        let hf = Format::new().set_bold().set_background_color(Color::RGB(self.accent)).set_font_color(fg)
            .set_border(FormatBorder::Thin).set_text_wrap().set_align(FormatAlign::VerticalCenter);
        let cf = Format::new().set_border(FormatBorder::Thin).set_text_wrap().set_align(FormatAlign::Top);
        let start = self.row;
        for (c, h) in header.iter().enumerate() {
            let _ = self.ws.write_string_with_format(self.row, c as u16, h, &hf);
        }
        for (c, w) in widths.iter().enumerate() {
            let _ = self.ws.set_column_width(c as u16, *w);
        }
        self.row += 1;
        for r in rows {
            for (c, v) in r.iter().enumerate() {
                let c = c as u16;
                let _ = match v {
                    Value::Number(n) => self.ws.write_number_with_format(self.row, c, n.as_f64().unwrap_or(0.0), &cf),
                    Value::Null => self.ws.write_blank(self.row, c, &cf),
                    Value::String(s) => self.ws.write_string_with_format(self.row, c, s.chars().take(32000).collect::<String>(), &cf),
                    other => self.ws.write_string_with_format(self.row, c, crate::templating::to_text(other), &cf),
                };
            }
            self.row += 1;
        }
        if filter_freeze && !header.is_empty() {
            let _ = self.ws.set_freeze_panes(start + 1, 0);
            let _ = self.ws.autofilter(start, 0, (self.row - 1).max(start), header.len() as u16 - 1);
        }
        self.row += 1;
    }
}

/// Chuỗi -> ô Excel (số nếu là số nguyên / thập phân thuần).
pub fn cell(s: &str) -> Value {
    let t = s.trim();
    if !t.is_empty() && t.len() < 15 && !t.starts_with('0') || t == "0" {
        if let Ok(i) = t.parse::<i64>() {
            return Value::from(i);
        }
    }
    Value::String(s.to_string())
}
