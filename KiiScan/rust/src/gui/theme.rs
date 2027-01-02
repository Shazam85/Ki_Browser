//! Bảng màu giao diện (cùng tên và màu với bản Python) + màu cảnh báo đọc rõ trên nền sáng / tối.
use crate::config::Config;
use fltk::enums::Color;
use std::cell::RefCell;

pub const COLOR_KEYS: &[(&str, &str)] = &[("bg", "Nền cửa sổ"), ("fg", "Chữ"), ("panel", "Nền ô nhập / bảng"),
    ("accent", "Màu nhấn (tab chọn, nút chính, tiêu đề)"), ("accent_fg", "Chữ trên màu nhấn"), ("select", "Dòng đang chọn"),
    ("header", "Tiêu đề bảng / nút"), ("muted", "Chữ phụ (ghi chú)"), ("border", "Viền")];

pub const THEMES: &[(&str, [&str; 9])] = &[
    ("Sáng", ["#F3F4F6", "#1F2937", "#FFFFFF", "#1F3864", "#FFFFFF", "#CFE0F7", "#DDE3EC", "#6B7280", "#B8C0CC"]),
    ("Tối", ["#1E1F22", "#E6E6E6", "#2B2D31", "#4C8BF5", "#FFFFFF", "#3A4A66", "#383A40", "#9AA0A6", "#4A4D55"]),
    ("Xanh biển", ["#EAF3FB", "#0B2545", "#FFFFFF", "#13315C", "#FFFFFF", "#BBD7F2", "#CFE3F5", "#5A7184", "#9DB8D2"]),
    ("Xanh lá", ["#EEF6EE", "#1B3A1B", "#FFFFFF", "#2E7D32", "#FFFFFF", "#C8E6C9", "#DCEDC8", "#5F7A5F", "#A5C8A5"]),
    ("Cam ấm", ["#FFF6EC", "#3E2723", "#FFFFFF", "#D35400", "#FFFFFF", "#FFE0B2", "#FDE3C8", "#8D6E63", "#E0B990"]),
    ("Hồng", ["#FDF0F5", "#4A1430", "#FFFFFF", "#AD1457", "#FFFFFF", "#F8BBD0", "#F8D7E3", "#8E5A72", "#E3A9BF"]),
    ("Tím", ["#F4F0FA", "#2A1B47", "#FFFFFF", "#5E35B1", "#FFFFFF", "#D9CCF2", "#E4DAF5", "#7461A0", "#BFAEE0"]),
    ("Tương phản cao", ["#000000", "#FFFFFF", "#000000", "#FFD600", "#000000", "#0050FF", "#333333", "#E0E0E0", "#FFFFFF"]),
];

#[derive(Clone, Copy, Debug)]
pub struct Colors {
    pub bg: Color,
    pub fg: Color,
    pub panel: Color,
    pub accent: Color,
    pub accent_fg: Color,
    pub select: Color,
    pub header: Color,
    pub muted: Color,
    pub border: Color,
    pub bad: Color,
    pub warn: Color,
    pub good: Color,
}

pub fn parse_hex(s: &str) -> Option<(u8, u8, u8)> {
    let h = s.trim().trim_start_matches('#');
    let h = if h.len() == 3 { h.chars().flat_map(|c| [c, c]).collect::<String>() } else { h.to_string() };
    if h.len() != 6 {
        return None;
    }
    let p = |i: usize| u8::from_str_radix(&h[i..i + 2], 16).ok();
    Some((p(0)?, p(2)?, p(4)?))
}

pub fn hex(c: (u8, u8, u8)) -> String {
    format!("#{:02X}{:02X}{:02X}", c.0, c.1, c.2)
}

fn col(s: &str) -> Color {
    let (r, g, b) = parse_hex(s).unwrap_or((128, 128, 128));
    Color::from_rgb(r, g, b)
}

pub fn luma(c: Color) -> f32 {
    let (r, g, b) = c.to_rgb();
    (0.299 * r as f32 + 0.587 * g as f32 + 0.114 * b as f32) / 255.0
}

/// Màu của một khóa theo cấu hình (bảng màu + màu tự chọn).
pub fn hex_of(cfg: &Config, key: &str) -> String {
    let theme = cfg.s_or("ui.theme", "Sáng");
    let base = THEMES.iter().find(|t| t.0 == theme).unwrap_or(&THEMES[0]).1;
    let i = COLOR_KEYS.iter().position(|k| k.0 == key).unwrap_or(0);
    let custom = cfg.s(&format!("ui.colors.{key}"));
    if parse_hex(&custom).is_some() { custom } else { base[i].to_string() }
}

pub fn resolve(cfg: &Config) -> Colors {
    let c = |k: &str| col(&hex_of(cfg, k));
    let panel = c("panel");
    let dark = luma(panel) < 0.45;
    Colors {
        bg: c("bg"), fg: c("fg"), panel, accent: c("accent"), accent_fg: c("accent_fg"), select: c("select"), header: c("header"),
        muted: c("muted"), border: c("border"),
        bad: if dark { Color::from_rgb(0xFF, 0x6B, 0x6B) } else { Color::from_rgb(0xC6, 0x28, 0x28) },
        warn: if dark { Color::from_rgb(0xFF, 0xB7, 0x4D) } else { Color::from_rgb(0xE6, 0x51, 0x00) },
        good: if dark { Color::from_rgb(0x81, 0xC7, 0x84) } else { Color::from_rgb(0x2E, 0x7D, 0x32) },
    }
}

thread_local! {
    pub static CUR: RefCell<Colors> = RefCell::new(resolve(&Config::defaults()));
}

pub fn cur() -> Colors {
    CUR.with(|c| *c.borrow())
}

/// Áp bảng màu cho toàn ứng dụng (màu nền, chữ, ô nhập, vùng chọn).
pub fn apply(cfg: &Config) -> Colors {
    let c = resolve(cfg);
    CUR.with(|x| *x.borrow_mut() = c);
    let (r, g, b) = c.bg.to_rgb();
    fltk::app::background(r, g, b);
    let (r, g, b) = c.panel.to_rgb();
    fltk::app::background2(r, g, b);
    let (r, g, b) = c.fg.to_rgb();
    fltk::app::foreground(r, g, b);
    let (r, g, b) = c.select.to_rgb();
    fltk::app::set_selection_color(r, g, b);
    let size = cfg.i("ui.font_size", 10).clamp(8, 20) as i32;
    fltk::app::set_font_size(size + 4);
    c
}
