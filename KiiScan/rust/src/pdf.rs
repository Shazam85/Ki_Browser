//! Ghi PDF trực tiếp (không cần Word/LibreOffice): nhúng phông TrueType của máy (chỉ các chữ dùng tới),
//! hỗ trợ tiếng Việt, tiêu đề, đoạn, gạch đầu dòng, bảng nhiều trang (lặp dòng tiêu đề), chân trang "Trang x/N".
use crate::mdoc::{parse, runs, Block};
use std::collections::BTreeMap;
use std::fmt::Write as _;
use std::path::{Path, PathBuf};

pub struct PdfOpts {
    pub landscape: bool,
    pub accent: (f32, f32, f32),
    pub font_size: f32,
    pub font_path: String,
    pub col_weights: Option<(Vec<String>, Vec<f32>)>,
    pub footer: String,
}

pub fn hex_rgb(h: &str) -> (f32, f32, f32) {
    let h = h.trim_start_matches('#');
    let p = |i: usize| u8::from_str_radix(h.get(i..i + 2).unwrap_or("00"), 16).unwrap_or(0) as f32 / 255.0;
    if h.len() == 6 { (p(0), p(2), p(4)) } else { (0.12, 0.22, 0.39) }
}

struct Font {
    data: Vec<u8>,
    upem: f32,
    ascent: f32,
    descent: f32,
    bbox: [i16; 4],
    cmap: std::collections::HashMap<char, u16>,
    adv: Vec<u16>,
    remap: subsetter::GlyphRemapper,
    used: BTreeMap<u16, (u16, char)>, // new gid -> (old gid, char)
}

impl Font {
    fn load(path: &Path) -> Option<Font> {
        let data = std::fs::read(path).ok()?;
        let face = ttf_parser::Face::parse(&data, 0).ok()?;
        let mut cmap = std::collections::HashMap::new();
        if let Some(t) = face.tables().cmap {
            for st in t.subtables {
                if st.is_unicode() {
                    st.codepoints(|cp| {
                        if let (Some(c), Some(g)) = (char::from_u32(cp), st.glyph_index(cp)) {
                            cmap.entry(c).or_insert(g.0);
                        }
                    });
                }
            }
        }
        let n = face.number_of_glyphs();
        let adv = (0..n).map(|g| face.glyph_hor_advance(ttf_parser::GlyphId(g)).unwrap_or(0)).collect();
        let b = face.global_bounding_box();
        let (upem, ascent, descent) = (face.units_per_em() as f32, face.ascender() as f32, face.descender() as f32);
        drop(face);
        let mut remap = subsetter::GlyphRemapper::new();
        remap.remap(0);
        Some(Font { data, upem, ascent, descent, bbox: [b.x_min, b.y_min, b.x_max, b.y_max], cmap, adv, remap, used: BTreeMap::new() })
    }

    fn gid(&self, c: char) -> u16 {
        *self.cmap.get(&c).or_else(|| self.cmap.get(&'?')).unwrap_or(&0)
    }

    fn width(&self, s: &str, size: f32) -> f32 {
        s.chars().map(|c| self.adv.get(self.gid(c) as usize).copied().unwrap_or(0) as f32).sum::<f32>() * size / self.upem
    }

    fn encode(&mut self, s: &str) -> String {
        let mut h = String::with_capacity(s.len() * 4 + 2);
        h.push('<');
        for c in s.chars() {
            let old = self.gid(c);
            let new = self.remap.remap(old);
            self.used.entry(new).or_insert((old, c));
            let _ = write!(h, "{new:04X}");
        }
        h.push('>');
        h
    }
}

fn font_candidates(custom: &str, bold: bool) -> Vec<PathBuf> {
    let mut v = vec![];
    if !custom.is_empty() {
        let p = PathBuf::from(custom);
        if bold {
            let s = custom.to_lowercase();
            for (a, b) in [(".ttf", "bd.ttf"), (".ttf", "-Bold.ttf"), ("regular", "bold"), ("book", "bold")] {
                if s.contains(a) {
                    v.push(PathBuf::from(s.replacen(a, b, 1)));
                }
            }
        }
        v.push(p);
    }
    let win = std::env::var("WINDIR").unwrap_or_else(|_| "C:\\Windows".into());
    let wf = |n: &str| PathBuf::from(format!("{win}\\Fonts\\{n}"));
    if bold {
        v.extend([wf("arialbd.ttf"), wf("timesbd.ttf"), wf("segoeuib.ttf"), wf("tahomabd.ttf")]);
    } else {
        v.extend([wf("arial.ttf"), wf("times.ttf"), wf("segoeui.ttf"), wf("tahoma.ttf")]);
    }
    for d in ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF", "/Library/Fonts", "/System/Library/Fonts/Supplemental"] {
        let names: &[&str] = if bold { &["DejaVuSans-Bold.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf"] } else { &["DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"] };
        for n in names {
            v.push(Path::new(d).join(n));
        }
    }
    v.push(PathBuf::from(if bold { "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" } else { "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf" }));
    v
}

fn load_font(custom: &str, bold: bool) -> Option<Font> {
    font_candidates(custom, bold).into_iter().filter(|p| p.exists()).find_map(|p| Font::load(&p))
}

struct Layout {
    fonts: Vec<Font>, // 0 = thường, 1 = đậm (nếu có)
    pages: Vec<String>,
    cur: String,
    w: f32,
    h: f32,
    margin: f32,
    y: f32,
    base: f32,
    accent: (f32, f32, f32),
}

const BOTTOM: f32 = 48.0;

impl Layout {
    fn fi(&self, bold: bool) -> usize {
        if bold && self.fonts.len() > 1 { 1 } else { 0 }
    }
    fn new_page(&mut self) {
        if !self.cur.is_empty() || !self.pages.is_empty() {
            self.pages.push(std::mem::take(&mut self.cur));
        }
        self.y = self.h - self.margin;
    }
    fn ensure(&mut self, need: f32) -> bool {
        if self.y - need < BOTTOM {
            self.new_page();
            return true;
        }
        false
    }
    fn text_at(&mut self, x: f32, y: f32, s: &str, size: f32, bold: bool, color: (f32, f32, f32)) {
        let fi = self.fi(bold);
        let enc = self.fonts[fi].encode(s);
        let _ = writeln!(self.cur, "BT {:.3} {:.3} {:.3} rg /F{} {:.2} Tf {:.2} {:.2} Td {} Tj ET", color.0, color.1, color.2, fi, size, x, y, enc);
    }
    fn width(&self, s: &str, size: f32, bold: bool) -> f32 {
        self.fonts[self.fi(bold)].width(s, size)
    }
    /// Ngắt dòng một chuỗi runs (chữ, đậm) trong bề rộng w.
    fn wrap(&self, rs: &[(String, bool)], size: f32, w: f32) -> Vec<Vec<(String, bool)>> {
        let mut lines: Vec<Vec<(String, bool)>> = vec![vec![]];
        let mut lw = 0.0;
        let space = self.width(" ", size, false);
        for (text, bold) in rs {
            for (i, para) in text.split('\n').enumerate() {
                if i > 0 {
                    lines.push(vec![]);
                    lw = 0.0;
                }
                for word in para.split(' ').filter(|x| !x.is_empty()) {
                    let mut ww = self.width(word, size, *bold);
                    let mut word = word.to_string();
                    if ww > w {
                        // từ quá dài: cắt theo ký tự
                        let mut chunk = String::new();
                        for c in word.chars() {
                            if self.width(&format!("{chunk}{c}"), size, *bold) > w - lw - space && !chunk.is_empty() {
                                lines.last_mut().unwrap().push((chunk.clone(), *bold));
                                lines.push(vec![]);
                                lw = 0.0;
                                chunk.clear();
                            }
                            chunk.push(c);
                        }
                        word = chunk;
                        ww = self.width(&word, size, *bold);
                    }
                    let add = if lines.last().unwrap().is_empty() { ww } else { ww + space };
                    if lw + add > w && !lines.last().unwrap().is_empty() {
                        lines.push(vec![]);
                        lw = 0.0;
                        lines.last_mut().unwrap().push((word, *bold));
                        lw += ww;
                    } else {
                        let l = lines.last_mut().unwrap();
                        if !l.is_empty() {
                            l.push((" ".into(), false));
                        }
                        l.push((word, *bold));
                        lw += add;
                    }
                }
            }
        }
        lines
    }
    fn draw_line(&mut self, x: f32, y: f32, line: &[(String, bool)], size: f32, color: (f32, f32, f32)) {
        // gộp các đoạn liền nhau cùng kiểu chữ (kể cả dấu cách) thành 1 lệnh Tj: chép/dán và trích chữ đúng khoảng trắng
        let mut groups: Vec<(String, bool)> = vec![];
        for (t, b) in line {
            match groups.last_mut() {
                Some(g) if g.1 == *b || t == " " => g.0.push_str(t),
                _ => groups.push((t.clone(), *b)),
            }
        }
        let mut cx = x;
        for (t, b) in groups {
            let t_trim = t.trim_end();
            if !t_trim.is_empty() {
                self.text_at(cx, y, &t, size, b, color);
            }
            cx += self.width(&t, size, b);
        }
    }
    fn paragraph(&mut self, rs: Vec<(String, bool)>, size: f32, indent: f32, color: (f32, f32, f32), center: bool) {
        let w = self.w - 2.0 * self.margin - indent;
        let lh = size * 1.35;
        for line in self.wrap(&rs, size, w) {
            self.ensure(lh);
            self.y -= lh;
            let lw: f32 = line.iter().map(|(t, b)| self.width(t, size, *b)).sum();
            let x = if center { (self.w - lw) / 2.0 } else { self.margin + indent };
            let y = self.y + size * 0.25;
            self.draw_line(x, y, &line, size, color);
        }
    }
    fn table(&mut self, rows: &[Vec<String>], weights: Option<&Vec<f32>>) {
        if rows.is_empty() {
            return;
        }
        let n = rows[0].len().max(1);
        let total = self.w - 2.0 * self.margin;
        let size = if n > 8 { self.base - 2.5 } else if n > 5 { self.base - 1.5 } else { self.base - 0.5 }.max(6.0);
        let mut ws: Vec<f32> = match weights {
            Some(w) if w.len() == n => w.clone(),
            _ => {
                let mut w = vec![3.0f32; n];
                for r in rows.iter().take(200) {
                    for (i, c) in r.iter().enumerate().take(n) {
                        w[i] = w[i].max((crate::mdoc::plain(c).chars().count() as f32).min(80.0).sqrt() * 3.0);
                    }
                }
                w
            }
        };
        let s: f32 = ws.iter().sum();
        for x in ws.iter_mut() {
            *x = *x / s * total;
        }
        let pad = 3.0;
        let lh = size * 1.25;
        let cell_lines = |me: &Layout, r: &Vec<String>, header: bool| -> Vec<Vec<Vec<(String, bool)>>> {
            r.iter().enumerate().map(|(i, c)| {
                let rs: Vec<(String, bool)> = runs(c).into_iter().map(|(t, b, _)| (t, b || header)).collect();
                me.wrap(&rs, size, ws.get(i).copied().unwrap_or(40.0) - 2.0 * pad)
            }).collect()
        };
        let header = cell_lines(self, &rows[0], true);
        let hh = header.iter().map(|l| l.len()).max().unwrap_or(1) as f32 * lh + 2.0 * pad;
        let draw_header = |me: &mut Layout| {
            me.ensure(hh + lh * 2.0);
            let y0 = me.y;
            let (r, g, b) = me.accent;
            let _ = writeln!(me.cur, "{r:.3} {g:.3} {b:.3} rg {:.2} {:.2} {:.2} {:.2} re f", me.margin, y0 - hh, total, hh);
            let mut x = me.margin;
            for (i, lines) in header.iter().enumerate() {
                let mut y = y0 - pad - size;
                for l in lines {
                    me.draw_line(x + pad, y + size * 0.15, l, size, (1.0, 1.0, 1.0));
                    y -= lh;
                }
                x += ws[i];
            }
            me.y -= hh;
        };
        draw_header(self);
        for (ri, r) in rows.iter().enumerate().skip(1) {
            let cl = cell_lines(self, r, false);
            let rh = cl.iter().map(|l| l.len()).max().unwrap_or(1).max(1) as f32 * lh + 2.0 * pad;
            if self.y - rh < BOTTOM {
                self.new_page();
                draw_header(self);
            }
            let y0 = self.y;
            if ri % 2 == 0 {
                let _ = writeln!(self.cur, "0.965 0.973 0.988 rg {:.2} {:.2} {:.2} {:.2} re f", self.margin, y0 - rh, total, rh);
            }
            let mut x = self.margin;
            for (i, lines) in cl.iter().enumerate() {
                let mut y = y0 - pad - size;
                for l in lines {
                    if y < BOTTOM - 20.0 {
                        break;
                    }
                    self.draw_line(x + pad, y + size * 0.15, l, size, (0.1, 0.1, 0.1));
                    y -= lh;
                }
                let _ = writeln!(self.cur, "0.6 0.6 0.6 RG 0.4 w {:.2} {:.2} {:.2} {:.2} re S", x, y0 - rh, ws[i], rh);
                x += ws[i];
            }
            self.y -= rh;
        }
        self.y -= 6.0;
    }
}

fn push_obj(objs: &mut Vec<Vec<u8>>, o: Vec<u8>) -> usize {
    objs.push(o);
    objs.len()
}

fn deflate(data: &[u8]) -> Vec<u8> {
    miniz_oxide::deflate::compress_to_vec_zlib(data, 6)
}

fn to_utf16_hex(c: char) -> String {
    let mut b = [0u16; 2];
    c.encode_utf16(&mut b).iter().map(|u| format!("{u:04X}")).collect()
}

/// Markdown -> PDF. Lỗi khi không tìm thấy phông TrueType nào.
pub fn md_to_pdf(md: &str, path: &Path, title: &str, o: &PdfOpts) -> Result<(), String> {
    let regular = load_font(&o.font_path, false).ok_or("Không tìm thấy phông chữ TrueType (Arial/Times/DejaVu) để tạo PDF")?;
    let mut fonts = vec![regular];
    if let Some(b) = load_font(&o.font_path, true) {
        fonts.push(b);
    }
    let (w, h) = if o.landscape { (841.89, 595.28) } else { (595.28, 841.89) };
    let mut l = Layout { fonts, pages: vec![], cur: String::new(), w, h, margin: 40.0, y: h - 40.0, base: o.font_size, accent: o.accent };
    let dark = (0.13, 0.13, 0.13);
    for b in parse(md) {
        match b {
            Block::Heading(1, t) => {
                l.paragraph(runs(&t).into_iter().map(|x| (x.0, true)).collect(), o.font_size + 7.0, 0.0, dark, true);
                l.y -= 6.0;
            }
            Block::Heading(lv, t) => {
                let size = o.font_size + if lv == 2 { 4.0 } else { 2.0 };
                l.ensure(size * 3.0);
                l.y -= 6.0;
                l.paragraph(runs(&t).into_iter().map(|x| (x.0, true)).collect(), size, 0.0, o.accent, false);
                if lv == 2 {
                    let (r, g, bb) = o.accent;
                    let _ = writeln!(l.cur, "{r:.3} {g:.3} {bb:.3} RG 0.8 w {:.2} {:.2} m {:.2} {:.2} l S", l.margin, l.y - 2.0, l.w - l.margin, l.y - 2.0);
                    l.y -= 5.0;
                }
            }
            Block::Bullet(t, chk) => {
                let mark = match chk { Some(true) => "☑", Some(false) => "☐", None => "•" };
                let mark = if l.fonts[0].cmap.contains_key(&mark.chars().next().unwrap()) { mark } else { "-" };
                let mut rs = vec![(format!("{mark} "), false)];
                rs.extend(runs(&t).into_iter().map(|x| (x.0, x.1)));
                l.paragraph(rs, o.font_size, 10.0, dark, false);
            }
            Block::Para(t) => {
                l.paragraph(runs(&t).into_iter().map(|x| (x.0, x.1)).collect(), o.font_size, 0.0, dark, false);
                l.y -= 2.0;
            }
            Block::Table(rows) => {
                let weights = o.col_weights.as_ref().and_then(|(hdr, ws)| if rows.first() == Some(hdr) { Some(ws.clone()) } else { None });
                l.table(&rows, weights.as_ref());
            }
            Block::Blank => l.y -= o.font_size * 0.4,
        }
    }
    l.pages.push(std::mem::take(&mut l.cur));
    let total = l.pages.len();
    for i in 0..total {
        let f = format!("{} — Trang {}/{}", o.footer, i + 1, total);
        let fw = l.width(&f, 7.5, false);
        let enc = l.fonts[0].encode(&f);
        let _ = writeln!(l.pages[i], "BT 0.5 0.5 0.5 rg /F0 7.5 Tf {:.2} 22 Td {} Tj ET", (w - fw) / 2.0, enc);
    }
    // ---- ghi file PDF
    let mut objs: Vec<Vec<u8>> = vec![];
    let mut font_ids = vec![];
    for (fi, f) in l.fonts.iter().enumerate() {
        let sub = subsetter::subset(&f.data, 0, &f.remap).unwrap_or_else(|_| f.data.clone());
        let comp = deflate(&sub);
        let mut ff = format!("<< /Length {} /Length1 {} /Filter /FlateDecode >>\nstream\n", comp.len(), sub.len()).into_bytes();
        ff.extend(&comp);
        ff.extend(b"\nendstream");
        let ff_id = push_obj(&mut objs, ff);
        let s = 1000.0 / f.upem;
        let name = format!("KIISC{}+KiiScanFont{fi}", (b'A' + fi as u8) as char);
        let desc = push_obj(&mut objs, format!("<< /Type /FontDescriptor /FontName /{name} /Flags 32 /FontBBox [{} {} {} {}] /ItalicAngle 0 /Ascent {:.0} /Descent {:.0} /CapHeight {:.0} /StemV 80 /FontFile2 {ff_id} 0 R >>",
            (f.bbox[0] as f32 * s) as i32, (f.bbox[1] as f32 * s) as i32, (f.bbox[2] as f32 * s) as i32, (f.bbox[3] as f32 * s) as i32, f.ascent * s, f.descent * s, f.ascent * s * 0.7).into_bytes());
        let mut wa = String::from("[");
        for (new, (old, _)) in &f.used {
            let _ = write!(wa, "{} [{}] ", new, (f.adv.get(*old as usize).copied().unwrap_or(0) as f32 * s) as i32);
        }
        wa.push(']');
        let cid = push_obj(&mut objs, format!("<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{name} /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {desc} 0 R /W {wa} /CIDToGIDMap /Identity >>").into_bytes());
        let mut cmap = String::from("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def /CMapName /Adobe-Identity-UCS def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange\n");
        let used: Vec<(&u16, &(u16, char))> = f.used.iter().collect();
        for chunk in used.chunks(100) {
            let _ = writeln!(cmap, "{} beginbfchar", chunk.len());
            for (new, (_, c)) in chunk {
                let _ = writeln!(cmap, "<{:04X}> <{}>", new, to_utf16_hex(*c));
            }
            cmap.push_str("endbfchar\n");
        }
        cmap.push_str("endcmap CMapName currentdict /CMap defineresource pop end end");
        let cm = deflate(cmap.as_bytes());
        let mut tu = format!("<< /Length {} /Filter /FlateDecode >>\nstream\n", cm.len()).into_bytes();
        tu.extend(&cm);
        tu.extend(b"\nendstream");
        let tu_id = push_obj(&mut objs, tu);
        font_ids.push(push_obj(&mut objs, format!("<< /Type /Font /Subtype /Type0 /BaseFont /{name} /Encoding /Identity-H /DescendantFonts [{cid} 0 R] /ToUnicode {tu_id} 0 R >>").into_bytes()));
    }
    let fonts_dict: String = font_ids.iter().enumerate().map(|(i, id)| format!("/F{i} {id} 0 R ")).collect();
    let pages_id = objs.len() + total * 2 + 1; // id dự kiến của /Pages
    let mut kids = vec![];
    for p in &l.pages {
        let c = deflate(p.as_bytes());
        let mut st = format!("<< /Length {} /Filter /FlateDecode >>\nstream\n", c.len()).into_bytes();
        st.extend(&c);
        st.extend(b"\nendstream");
        let cid = push_obj(&mut objs, st);
        kids.push(push_obj(&mut objs, format!("<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {w:.2} {h:.2}] /Resources << /Font << {fonts_dict}>> >> /Contents {cid} 0 R >>").into_bytes()));
    }
    let pid = push_obj(&mut objs, format!("<< /Type /Pages /Kids [{}] /Count {total} >>", kids.iter().map(|k| format!("{k} 0 R")).collect::<Vec<_>>().join(" ")).into_bytes());
    debug_assert_eq!(pid, pages_id);
    let info = push_obj(&mut objs, format!("<< /Title <FEFF{}> /Producer (KiiScan) >>", title.chars().map(to_utf16_hex).collect::<String>()).into_bytes());
    let catalog = push_obj(&mut objs, format!("<< /Type /Catalog /Pages {pid} 0 R >>").into_bytes());
    let mut out: Vec<u8> = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n".to_vec();
    let mut offsets = vec![];
    for (i, o) in objs.iter().enumerate() {
        offsets.push(out.len());
        out.extend(format!("{} 0 obj\n", i + 1).as_bytes());
        out.extend(o);
        out.extend(b"\nendobj\n");
    }
    let xref = out.len();
    let mut x = format!("xref\n0 {}\n0000000000 65535 f \n", objs.len() + 1);
    for off in offsets {
        let _ = writeln!(x, "{off:010} 00000 n ");
    }
    let _ = write!(x, "trailer\n<< /Size {} /Root {catalog} 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n", objs.len() + 1);
    out.extend(x.as_bytes());
    let tmp = path.with_extension("pdf.tmp");
    std::fs::write(&tmp, out).map_err(|e| e.to_string())?;
    std::fs::rename(&tmp, path).map_err(|e| e.to_string())
}
