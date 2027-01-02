//! Markdown đơn giản (do mẫu sinh ra) -> khối nội dung -> HTML / Word (.docx) / văn bản thuần.
use std::io::Write;

#[derive(Debug, Clone)]
pub enum Block {
    Heading(usize, String),
    Bullet(String, Option<bool>),
    Para(String),
    Table(Vec<Vec<String>>),
    Blank,
}

fn split_cells(line: &str) -> Vec<String> {
    let s = line.trim();
    let s = s.strip_prefix('|').unwrap_or(s);
    let s = s.strip_suffix('|').filter(|x| !x.ends_with('\\')).unwrap_or(s);
    let mut out = vec![];
    let mut cur = String::new();
    let mut prev_bs = false;
    for c in s.chars() {
        if c == '|' && !prev_bs {
            out.push(cur.trim().to_string());
            cur.clear();
        } else {
            if prev_bs && c != '|' {
                cur.push('\\');
            }
            if c != '\\' {
                cur.push(c);
            }
        }
        prev_bs = c == '\\' && !prev_bs;
    }
    if prev_bs {
        cur.push('\\');
    }
    out.push(cur.trim().to_string());
    out
}

fn is_sep(line: &str) -> bool {
    let t = line.trim();
    t.contains("--") && t.chars().all(|c| "|-: ".contains(c))
}

pub fn parse(md: &str) -> Vec<Block> {
    let mut out = vec![];
    let mut table: Option<Vec<Vec<String>>> = None;
    for line in md.lines() {
        let st = line.trim();
        if st.starts_with('|') {
            let t = table.get_or_insert_with(Vec::new);
            if !is_sep(st) {
                t.push(split_cells(st));
            }
            continue;
        }
        if let Some(t) = table.take() {
            let cols = t.iter().map(|r| r.len()).max().unwrap_or(0);
            out.push(Block::Table(t.into_iter().map(|mut r| { r.resize(cols, String::new()); r }).collect()));
        }
        let hashes = st.chars().take_while(|c| *c == '#').count();
        if (1..=4).contains(&hashes) && st[hashes..].starts_with(char::is_whitespace) {
            out.push(Block::Heading(hashes, st[hashes..].trim().to_string()));
        } else if let Some(item) = st.strip_prefix("- ").or_else(|| st.strip_prefix("* ")).or_else(|| st.strip_prefix("• ")) {
            let item = item.trim_start();
            if let Some(rest) = item.strip_prefix("[ ]") {
                out.push(Block::Bullet(rest.trim().to_string(), Some(false)));
            } else if let Some(rest) = item.strip_prefix("[x]").or_else(|| item.strip_prefix("[X]")) {
                out.push(Block::Bullet(rest.trim().to_string(), Some(true)));
            } else {
                out.push(Block::Bullet(item.to_string(), None));
            }
        } else if st.is_empty() {
            out.push(Block::Blank);
        } else {
            out.push(Block::Para(st.to_string()));
        }
    }
    if let Some(t) = table.take() {
        let cols = t.iter().map(|r| r.len()).max().unwrap_or(0);
        out.push(Block::Table(t.into_iter().map(|mut r| { r.resize(cols, String::new()); r }).collect()));
    }
    out
}

/// Các đoạn chữ (chữ, đậm, nghiêng) từ **đậm** và *nghiêng*.
pub fn runs(s: &str) -> Vec<(String, bool, bool)> {
    let mut out = vec![];
    let mut cur = String::new();
    let (mut bold, mut ital) = (false, false);
    let cs: Vec<char> = s.chars().collect();
    let mut i = 0;
    while i < cs.len() {
        if cs[i] == '*' && i + 1 < cs.len() && cs[i + 1] == '*' {
            let has_close = bold || cs[i + 2..].windows(2).any(|w| w == ['*', '*']);
            if has_close {
                if !cur.is_empty() { out.push((std::mem::take(&mut cur), bold, ital)); }
                bold = !bold;
                i += 2;
                continue;
            }
        } else if cs[i] == '*' {
            let next_ok = i + 1 < cs.len() && !cs[i + 1].is_whitespace();
            let has_close = ital || (next_ok && cs[i + 1..].contains(&'*'));
            if has_close && (ital || next_ok) {
                if !cur.is_empty() { out.push((std::mem::take(&mut cur), bold, ital)); }
                ital = !ital;
                i += 1;
                continue;
            }
        }
        cur.push(cs[i]);
        i += 1;
    }
    if !cur.is_empty() { out.push((cur, bold, ital)); }
    out
}

pub fn plain(s: &str) -> String {
    runs(s).into_iter().map(|r| r.0).collect()
}

pub fn esc(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;").replace('"', "&quot;")
}

fn inline_html(s: &str) -> String {
    runs(s).into_iter().map(|(t, b, i)| {
        let mut x = esc(&t);
        if i { x = format!("<i>{x}</i>"); }
        if b { x = format!("<b>{x}</b>"); }
        x
    }).collect()
}

pub fn to_html(md: &str, title: &str, accent: &str) -> String {
    let css = format!("body{{font-family:'Segoe UI',Arial,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;line-height:1.5}}\
h1{{text-align:center;color:{a};text-transform:uppercase}}h2{{color:{a};border-bottom:2px solid #D9E2F3;padding-bottom:4px;margin-top:28px}}\
h3{{color:#2F5496}}table{{border-collapse:collapse;margin:8px 0 16px;min-width:50%}}th,td{{border:1px solid #bbb;padding:5px 10px;text-align:left;vertical-align:top}}\
th{{background:{a};color:#fff}}tr:nth-child(even) td{{background:#f7f9fc}}ul{{margin:4px 0 12px}}li{{margin:2px 0}}.done{{color:#888;text-decoration:line-through}}@media print{{body{{margin:0}}}}", a = accent);
    let mut out = vec![];
    let mut in_ul = false;
    for b in parse(md) {
        let is_bullet = matches!(b, Block::Bullet(..));
        if in_ul && !is_bullet {
            out.push("</ul>".to_string());
            in_ul = false;
        }
        match b {
            Block::Heading(l, t) => out.push(format!("<h{l}>{}</h{l}>", inline_html(&t))),
            Block::Bullet(t, chk) => {
                if !in_ul { out.push("<ul>".into()); in_ul = true; }
                match chk {
                    Some(true) => out.push(format!("<li class=\"done\">☑ {}</li>", inline_html(&t))),
                    Some(false) => out.push(format!("<li>☐ {}</li>", inline_html(&t))),
                    None => out.push(format!("<li>{}</li>", inline_html(&t))),
                }
            }
            Block::Para(t) => out.push(format!("<p>{}</p>", inline_html(&t))),
            Block::Table(rows) => {
                let mut h = String::from("<table>");
                for (i, r) in rows.iter().enumerate() {
                    let tag = if i == 0 { "th" } else { "td" };
                    h.push_str("<tr>");
                    for c in r { h.push_str(&format!("<{tag}>{}</{tag}>", inline_html(c))); }
                    h.push_str("</tr>");
                }
                out.push(h + "</table>");
            }
            Block::Blank => {}
        }
    }
    if in_ul { out.push("</ul>".into()); }
    format!("<!DOCTYPE html><html lang=\"vi\"><head><meta charset=\"utf-8\"><title>{}</title><style>{css}</style></head><body>{}</body></html>", esc(title), out.join("\n"))
}

pub fn to_text(md: &str) -> String {
    md.lines().filter(|l| !(l.trim().starts_with('|') && is_sep(l))).map(|l| {
        let t = l.trim_start();
        let h = t.chars().take_while(|c| *c == '#').count();
        let l2 = if (1..=4).contains(&h) && t[h..].starts_with(' ') { t[h..].trim_start() } else { l };
        plain(l2)
    }).collect::<Vec<_>>().join("\n")
}

// ------------------------------------------------------------------ Word (.docx)
pub struct DocxOpts {
    pub font: String,
    pub size_pt: u32,
    pub accent: String,
    pub landscape: bool,
}

fn xesc(s: &str) -> String {
    s.chars().filter(|c| !matches!(*c as u32, 0..=8 | 11 | 12 | 14..=31)).collect::<String>()
        .replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
}

fn run(o: &DocxOpts, text: &str, bold: bool, ital: bool, size: Option<u32>, color: Option<&str>) -> String {
    let f = &o.font;
    let mut p = format!("<w:rFonts w:ascii=\"{f}\" w:hAnsi=\"{f}\" w:cs=\"{f}\"/>");
    if bold { p.push_str("<w:b/>"); }
    if ital { p.push_str("<w:i/>"); }
    if let Some(c) = color { p.push_str(&format!("<w:color w:val=\"{c}\"/>")); }
    p.push_str(&format!("<w:sz w:val=\"{}\"/>", size.unwrap_or(o.size_pt * 2)));
    let parts: Vec<String> = text.split('\n').map(|t| format!("<w:t xml:space=\"preserve\">{}</w:t>", xesc(t))).collect();
    format!("<w:r><w:rPr>{p}</w:rPr>{}</w:r>", parts.join("<w:br/>"))
}

fn para(o: &DocxOpts, s: &str, align: Option<&str>, size: Option<u32>, color: Option<&str>, force_bold: bool, after: u32) -> String {
    let mut ppr = format!("<w:spacing w:after=\"{after}\"/>");
    if let Some(a) = align { ppr.push_str(&format!("<w:jc w:val=\"{a}\"/>")); }
    let content: String = runs(s).into_iter().map(|(t, b, i)| run(o, &t, b || force_bold, i, size, color)).collect();
    format!("<w:p><w:pPr>{ppr}</w:pPr>{content}</w:p>")
}

/// Độ rộng cột tỷ lệ theo lượng chữ (tổng = bề rộng vùng in).
fn col_widths(rows: &[Vec<String>], total: u32) -> Vec<u32> {
    let n = rows.first().map(|r| r.len()).unwrap_or(1).max(1);
    let mut w = vec![4.0f64; n];
    for r in rows.iter().take(200) {
        for (i, c) in r.iter().enumerate().take(n) {
            w[i] = w[i].max((c.chars().count() as f64).min(60.0).sqrt() * 4.0);
        }
    }
    let s: f64 = w.iter().sum();
    w.iter().map(|x| (x / s * total as f64) as u32).collect()
}

pub fn to_docx(md: &str, path: &std::path::Path, o: &DocxOpts) -> std::io::Result<()> {
    let accent = o.accent.trim_start_matches('#').to_string();
    let (pw, ph) = if o.landscape { (16838, 11906) } else { (11906, 16838) };
    let usable = pw - 1134 - 1418;
    let mut body = String::new();
    for b in parse(md) {
        match b {
            Block::Heading(1, t) => body.push_str(&para(o, &t, Some("center"), Some(32), None, true, 160)),
            Block::Heading(l, t) => body.push_str(&para(o, &t, None, Some(match l { 2 => 28, 3 => 26, _ => 24 }), Some(&accent), true, 160)),
            Block::Bullet(t, chk) => {
                let mark = match chk { Some(true) => "☑ ", Some(false) => "☐ ", None => "• " };
                body.push_str(&para(o, &format!("{mark}{t}"), None, None, None, false, 60));
            }
            Block::Para(t) => body.push_str(&para(o, &t, None, None, None, false, 60)),
            Block::Blank => {}
            Block::Table(rows) => {
                if rows.is_empty() { continue; }
                let widths = col_widths(&rows, usable);
                let grid: String = widths.iter().map(|w| format!("<w:gridCol w:w=\"{w}\"/>")).collect();
                let border: String = ["top", "left", "bottom", "right", "insideH", "insideV"].iter()
                    .map(|b| format!("<w:{b} w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"999999\"/>")).collect();
                body.push_str(&format!("<w:tbl><w:tblPr><w:tblW w:w=\"{usable}\" w:type=\"dxa\"/><w:tblBorders>{border}</w:tblBorders><w:tblLayout w:type=\"fixed\"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>"));
                let small = if rows[0].len() > 7 { 18 } else { 22 };
                for (r, row) in rows.iter().enumerate() {
                    body.push_str(if r == 0 { "<w:tr><w:trPr><w:tblHeader/></w:trPr>" } else { "<w:tr>" });
                    for (c, v) in row.iter().enumerate() {
                        let shade = if r == 0 { format!("<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"{accent}\"/>") } else { String::new() };
                        let color = if r == 0 { Some("FFFFFF") } else { None };
                        let content: String = runs(v).into_iter().map(|(t, b, i)| run(o, &t, b || r == 0, i, Some(small), color)).collect();
                        body.push_str(&format!("<w:tc><w:tcPr><w:tcW w:w=\"{}\" w:type=\"dxa\"/>{shade}</w:tcPr><w:p><w:pPr><w:spacing w:after=\"0\"/></w:pPr>{content}</w:p></w:tc>", widths.get(c).copied().unwrap_or(1000)));
                    }
                    body.push_str("</w:tr>");
                }
                body.push_str("</w:tbl>");
                body.push_str(&para(o, "", None, None, None, false, 60));
            }
        }
    }
    let orient = if o.landscape { " w:orient=\"landscape\"" } else { "" };
    let doc = format!("<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?><w:document xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\"><w:body>{body}<w:sectPr><w:pgSz w:w=\"{pw}\" w:h=\"{ph}\"{orient}/><w:pgMar w:top=\"1134\" w:right=\"1134\" w:bottom=\"1134\" w:left=\"1418\" w:header=\"720\" w:footer=\"720\" w:gutter=\"0\"/></w:sectPr></w:body></w:document>");
    const CT: &str = "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?><Types xmlns=\"http://schemas.openxmlformats.org/package/2006/content-types\"><Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/><Default Extension=\"xml\" ContentType=\"application/xml\"/><Override PartName=\"/word/document.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml\"/></Types>";
    const RELS: &str = "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?><Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\"><Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"word/document.xml\"/></Relationships>";
    let tmp = path.with_extension("docx.tmp");
    {
        let f = std::fs::File::create(&tmp)?;
        let mut z = zip::ZipWriter::new(f);
        let opt = zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated);
        for (n, data) in [("[Content_Types].xml", CT), ("_rels/.rels", RELS), ("word/document.xml", doc.as_str())] {
            z.start_file(n, opt).map_err(std::io::Error::other)?;
            z.write_all(data.as_bytes())?;
        }
        z.finish().map_err(std::io::Error::other)?;
    }
    std::fs::rename(&tmp, path)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn blocks() {
        let b = parse("# T\n\n| A | B\\|C |\n|---|---|\n| 1 | **2** |\n- [x] xong\n- việc\ncâu *nghiêng* **đậm**");
        assert!(matches!(&b[0], Block::Heading(1, t) if t == "T"));
        assert!(matches!(&b[2], Block::Table(r) if r[0] == vec!["A", "B|C"] && r[1][1] == "**2**"));
        assert!(matches!(&b[3], Block::Bullet(t, Some(true)) if t == "xong"));
        assert_eq!(runs("câu *nghiêng* **đậm**"), vec![("câu ".into(), false, false), ("nghiêng".into(), false, true), (" ".into(), false, false), ("đậm".into(), true, false)]);
        assert_eq!(plain("3 * 4 = 12"), "3 * 4 = 12");
        assert!(to_html("# A\n- x", "t", "#123456").contains("<h1>A</h1>\n<ul>\n<li>x</li>\n</ul>"));
    }
}
