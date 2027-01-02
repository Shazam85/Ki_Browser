//! Đọc nội dung & siêu dữ liệu: Word/Excel/PowerPoint/ODF (zip+XML), PDF, RTF, HTML, văn bản, ảnh (EXIF).
use crate::xml::{self, Tok};
use regex::Regex;
use serde_json::{json, Map, Value};
use std::fs;
use std::io::Read;
use std::path::Path;
use std::sync::OnceLock;

const TEXT_EXT: &[&str] = &[".txt", ".md", ".markdown", ".csv", ".tsv", ".log", ".json", ".xml", ".yaml", ".yml", ".ini",
    ".cfg", ".conf", ".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".cs", ".go", ".rs", ".php", ".rb", ".sql", ".sh",
    ".bat", ".ps1", ".dart", ".kt", ".swift", ".css", ".scss", ".tex", ".srt", ".vtt"];
const HTML_EXT: &[&str] = &[".html", ".htm", ".xhtml"];
const OTHER: &[&str] = &[".docx", ".docm", ".dotx", ".dotm", ".xlsx", ".xlsm", ".xltx", ".xltm", ".pptx", ".pptm", ".odt", ".ods",
    ".odp", ".pdf", ".rtf", ".doc", ".xls", ".ppt", ".eml", ".dot"];

pub fn can_extract(ext: &str) -> bool {
    TEXT_EXT.contains(&ext) || HTML_EXT.contains(&ext) || OTHER.contains(&ext)
}

pub fn file_type_label(ext: &str) -> String {
    let e = ext.to_lowercase();
    let s = match e.as_str() {
        ".doc" | ".docx" | ".docm" | ".dotx" | ".dot" | ".dotm" => "Word",
        ".odt" => "Văn bản ODT",
        ".xls" | ".xlsx" | ".xlsm" | ".xlsb" | ".xltx" | ".xltm" => "Excel",
        ".ods" => "Bảng tính ODS",
        ".csv" => "CSV",
        ".ppt" | ".pptx" => "PowerPoint",
        ".odp" => "Trình chiếu ODP",
        ".pdf" => "PDF",
        ".txt" => "Văn bản",
        ".md" => "Markdown",
        ".rtf" => "RTF",
        ".eml" => "Email",
        ".jpg" | ".jpeg" | ".png" | ".gif" | ".bmp" | ".webp" | ".tif" | ".tiff" | ".heic" | ".heif" | ".svg" | ".ico" | ".jfif" => "Ảnh",
        ".mp4" | ".mov" | ".avi" | ".mkv" => "Video",
        ".mp3" | ".wav" => "Âm thanh",
        ".zip" | ".rar" | ".7z" => "Nén",
        ".dwg" | ".dxf" => "Bản vẽ CAD",
        ".exe" => "Chương trình",
        ".msi" => "Bộ cài",
        ".html" | ".htm" => "Web",
        ".py" | ".js" => "Mã nguồn",
        ".json" => "Dữ liệu",
        "" => "Không rõ",
        _ => return e[1..].to_uppercase(),
    };
    s.to_string()
}

fn re(pat: &'static str, cell: &'static OnceLock<Regex>) -> &'static Regex {
    cell.get_or_init(|| Regex::new(pat).unwrap())
}

pub fn decode_bytes(data: &[u8]) -> String {
    if let Some(d) = data.strip_prefix(b"\xef\xbb\xbf") {
        return String::from_utf8_lossy(d).into_owned();
    }
    if data.starts_with(b"\xff\xfe") || data.starts_with(b"\xfe\xff") {
        let le = data[0] == 0xff;
        let u: Vec<u16> = data[2..].chunks_exact(2).map(|c| if le { u16::from_le_bytes([c[0], c[1]]) } else { u16::from_be_bytes([c[0], c[1]]) }).collect();
        return String::from_utf16_lossy(&u);
    }
    match std::str::from_utf8(data) {
        Ok(s) => s.to_string(),
        Err(e) if e.valid_up_to() + 4 >= data.len() => String::from_utf8_lossy(data).into_owned(), // cắt giữa ký tự
        Err(_) => data.iter().map(|&b| cp1252(b)).collect(),
    }
}

fn cp1252(b: u8) -> char {
    const HI: [u16; 32] = [0x20AC, 0x81, 0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021, 0x02C6, 0x2030, 0x0160, 0x2039, 0x0152, 0x8D, 0x017D, 0x8F,
        0x90, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2013, 0x2014, 0x02DC, 0x2122, 0x0161, 0x203A, 0x0153, 0x9D, 0x017E, 0x0178];
    if (0x80..0xA0).contains(&b) { char::from_u32(HI[(b - 0x80) as usize] as u32).unwrap_or('?') } else { b as char }
}

pub type Zip = zip::ZipArchive<fs::File>;

fn open_zip(path: &Path) -> Option<Zip> {
    zip::ZipArchive::new(fs::File::open(path).ok()?).ok()
}

pub fn zip_text(z: &mut Zip, name: &str, limit: u64) -> Option<String> {
    let f = z.by_name(name).ok()?;
    let mut s = Vec::new();
    f.take(limit).read_to_end(&mut s).ok()?;
    Some(String::from_utf8_lossy(&s).into_owned())
}

fn names(z: &Zip) -> Vec<String> {
    z.file_names().filter_map(|r| r.ok()).map(|s| s.to_string()).collect()
}

fn num_in(name: &str) -> u32 {
    name.chars().filter(|c| c.is_ascii_digit()).collect::<String>().parse().unwrap_or(0)
}

const XML_LIMIT: u64 = 64 << 20;

fn read_docx(p: &Path) -> String {
    let Some(mut z) = open_zip(p) else { return String::new() };
    static R: OnceLock<Regex> = OnceLock::new();
    let rx = re(r"^word/(header|footer|footnotes)\d*\.xml$", &R);
    let mut parts = vec!["word/document.xml".to_string()];
    let mut extra: Vec<String> = names(&z).into_iter().filter(|n| rx.is_match(n)).collect();
    extra.sort();
    parts.extend(extra);
    parts.iter().filter_map(|n| zip_text(&mut z, n, XML_LIMIT)).map(|x| xml::paragraphs(&x, &["p"], false)).collect::<Vec<_>>().join("\n")
}

fn read_pptx(p: &Path) -> String {
    let Some(mut z) = open_zip(p) else { return String::new() };
    static R: OnceLock<Regex> = OnceLock::new();
    let rx = re(r"^ppt/slides/slide\d+\.xml$", &R);
    let mut slides: Vec<String> = names(&z).into_iter().filter(|n| rx.is_match(n)).collect();
    slides.sort_by_key(|n| num_in(n));
    let mut out = vec![];
    for (i, s) in slides.iter().enumerate() {
        if let Some(x) = zip_text(&mut z, s, XML_LIMIT) {
            let t = xml::paragraphs(&x, &["p"], false);
            if !t.trim().is_empty() {
                out.push(format!("[Trang {}] {}", i + 1, t));
            }
        }
    }
    out.join("\n")
}

fn shared_strings(z: &mut Zip) -> Vec<String> {
    let mut shared = vec![];
    if let Some(x) = zip_text(z, "xl/sharedStrings.xml", XML_LIMIT) {
        let mut cur: Option<String> = None;
        let mut in_t = false;
        for t in xml::tokens(&x) {
            match t {
                Tok::Start("si", _) => cur = Some(String::new()),
                Tok::Empty("si", _) => shared.push(String::new()),
                Tok::End("si") => shared.push(cur.take().unwrap_or_default()),
                Tok::Start("t", _) => in_t = true,
                Tok::End("t") => in_t = false,
                Tok::Start("rPh", _) => in_t = false,
                Tok::Text(s) if in_t => {
                    if let Some(c) = cur.as_mut() {
                        c.push_str(&s);
                    }
                }
                _ => {}
            }
        }
    }
    shared
}

/// Các sheet của file xlsx: (tên, đường dẫn XML trong zip) theo thứ tự trong workbook.
pub fn xlsx_sheets(z: &mut Zip) -> Vec<(String, String)> {
    let mut rels = std::collections::HashMap::new();
    if let Some(x) = zip_text(z, "xl/_rels/workbook.xml.rels", XML_LIMIT) {
        for t in xml::tokens(&x) {
            if let Tok::Empty("Relationship", a) | Tok::Start("Relationship", a) = t {
                if let (Some(id), Some(tg)) = (xml::attr(a, "Id"), xml::attr(a, "Target")) {
                    let tg = tg.trim_start_matches('/').to_string();
                    rels.insert(id, if tg.starts_with("xl/") { tg } else { format!("xl/{tg}") });
                }
            }
        }
    }
    let mut out = vec![];
    if let Some(x) = zip_text(z, "xl/workbook.xml", XML_LIMIT) {
        for t in xml::tokens(&x) {
            if let Tok::Empty("sheet", a) | Tok::Start("sheet", a) = t {
                let name = xml::attr(a, "name").unwrap_or_default();
                let path = xml::attr(a, "r:id").and_then(|id| rels.get(&id).cloned())
                    .unwrap_or_else(|| format!("xl/worksheets/sheet{}.xml", out.len() + 1));
                out.push((name, path));
            }
        }
    }
    out
}

pub fn col_index(r: &str) -> usize {
    let mut n = 0usize;
    for c in r.chars().take_while(|c| c.is_ascii_alphabetic()) {
        n = n * 26 + (c.to_ascii_uppercase() as usize - 64);
    }
    n.saturating_sub(1)
}

/// Đọc các dòng của 1 sheet: mỗi ô là chuỗi (số seri ngày định dạng ngày -> dd/mm/yyyy).
pub fn xlsx_rows(z: &mut Zip, sheet_path: &str, shared: &[String], date_styles: &std::collections::HashSet<usize>, max_cells: usize) -> Vec<Vec<String>> {
    let Some(x) = zip_text(z, sheet_path, XML_LIMIT) else { return vec![] };
    let mut rows = vec![];
    let mut row: Vec<(usize, String)> = vec![];
    let (mut ctype, mut cstyle, mut cref) = (String::new(), None::<usize>, 0usize);
    let (mut in_v, mut in_t) = (false, false);
    let mut val = String::new();
    let mut cells = 0usize;
    let mut next_col = 0usize;
    for t in xml::tokens(&x) {
        match t {
            Tok::Start("row", _) => { row.clear(); next_col = 0; }
            Tok::End("row") => {
                if !row.is_empty() {
                    let maxc = row.iter().map(|c| c.0).max().unwrap_or(0);
                    let mut line = vec![String::new(); maxc + 1];
                    for (i, v) in row.drain(..) { line[i] = v; }
                    rows.push(line);
                }
                if cells > max_cells { break; }
            }
            Tok::Start("c", a) | Tok::Empty("c", a) => {
                ctype = xml::attr(a, "t").unwrap_or_default();
                cstyle = xml::attr(a, "s").and_then(|s| s.parse().ok());
                cref = xml::attr(a, "r").map(|r| col_index(&r)).unwrap_or(next_col);
                next_col = cref + 1;
                val.clear();
                cells += 1;
            }
            Tok::End("c") => {
                let v = match ctype.as_str() {
                    "s" => val.trim().parse::<usize>().ok().and_then(|i| shared.get(i).cloned()).unwrap_or_default(),
                    "inlineStr" | "str" | "b" | "e" => val.clone(),
                    _ => {
                        if let (Some(s), Ok(f)) = (cstyle, val.trim().parse::<f64>()) {
                            if date_styles.contains(&s) && f > 0.0 && f < 2958465.0 {
                                let d = chrono::NaiveDate::from_ymd_opt(1899, 12, 30).unwrap() + chrono::Duration::days(f.floor() as i64);
                                d.format("%d/%m/%Y").to_string()
                            } else { num_text(&val) }
                        } else { num_text(&val) }
                    }
                };
                let v = v.trim().to_string();
                if !v.is_empty() { row.push((cref, v)); }
            }
            Tok::Start("v", _) => in_v = true,
            Tok::End("v") => in_v = false,
            Tok::Start("t", _) => in_t = true,
            Tok::End("t") => in_t = false,
            Tok::Text(s) if in_v || (in_t && ctype == "inlineStr") => val.push_str(&s),
            _ => {}
        }
    }
    rows
}

fn num_text(v: &str) -> String {
    let v = v.trim();
    if let Some(s) = v.strip_suffix(".0") { if s.parse::<i64>().is_ok() { return s.to_string(); } }
    v.to_string()
}

pub fn xlsx_date_styles(z: &mut Zip) -> std::collections::HashSet<usize> {
    let mut out = std::collections::HashSet::new();
    let Some(x) = zip_text(z, "xl/styles.xml", XML_LIMIT) else { return out };
    let mut custom = std::collections::HashMap::new();
    let mut in_xfs = false;
    let mut idx = 0usize;
    for t in xml::tokens(&x) {
        match t {
            Tok::Empty("numFmt", a) | Tok::Start("numFmt", a) => {
                if let (Some(id), Some(code)) = (xml::attr(a, "numFmtId"), xml::attr(a, "formatCode")) {
                    custom.insert(id.parse::<u32>().unwrap_or(0), code.to_lowercase());
                }
            }
            Tok::Start("cellXfs", _) => in_xfs = true,
            Tok::End("cellXfs") => in_xfs = false,
            Tok::Empty("xf", a) | Tok::Start("xf", a) if in_xfs => {
                let fid: u32 = xml::attr(a, "numFmtId").and_then(|v| v.parse().ok()).unwrap_or(0);
                let code = custom.get(&fid).cloned().unwrap_or_default();
                let is_date = (14..=22).contains(&fid) || (45..=47).contains(&fid)
                    || (!code.is_empty() && (code.contains('d') || code.contains('y')) && !code.starts_with('h') && !code.starts_with("[h"));
                if is_date { out.insert(idx); }
                idx += 1;
            }
            _ => {}
        }
    }
    out
}

fn read_xlsx(p: &Path) -> String {
    let Some(mut z) = open_zip(p) else { return String::new() };
    let shared = shared_strings(&mut z);
    let ds = xlsx_date_styles(&mut z);
    let mut out = vec![];
    let mut cells = 0;
    for (name, path) in xlsx_sheets(&mut z) {
        out.push(format!("[Bảng {name}]"));
        for r in xlsx_rows(&mut z, &path, &shared, &ds, 20000) {
            let vals: Vec<&String> = r.iter().filter(|v| !v.is_empty()).collect();
            cells += vals.len();
            if !vals.is_empty() {
                out.push(vals.iter().map(|s| s.as_str()).collect::<Vec<_>>().join(" | "));
            }
            if cells > 20000 {
                out.push("…".into());
                return out.join("\n");
            }
        }
    }
    out.join("\n")
}

fn read_odf(p: &Path) -> String {
    let Some(mut z) = open_zip(p) else { return String::new() };
    zip_text(&mut z, "content.xml", XML_LIMIT).map(|x| xml::paragraphs(&x, &["p", "h"], true)).unwrap_or_default()
}

/// Đọc chữ PDF; thư viện PDF có thể lỗi/panic với file hỏng -> bắt lại, trả rỗng.
fn read_pdf(p: &Path, max_chars: usize) -> (String, Option<usize>) {
    let path = p.to_path_buf();
    let r = std::panic::catch_unwind(move || {
        let doc = lopdf::Document::load(&path).ok()?;
        let pages: Vec<u32> = doc.get_pages().keys().copied().collect();
        let n = pages.len();
        let mut out = String::new();
        for pg in pages {
            if let Ok(t) = doc.extract_text(&[pg]) {
                out.push_str(&t);
                out.push('\n');
            }
            if out.len() > max_chars * 2 {
                break;
            }
        }
        Some((out, n))
    });
    match r {
        Ok(Some((t, n))) => (t, Some(n)),
        _ => (String::new(), None),
    }
}

fn read_rtf(data: &str) -> String {
    static A: OnceLock<Regex> = OnceLock::new();
    static U: OnceLock<Regex> = OnceLock::new();
    static P: OnceLock<Regex> = OnceLock::new();
    static G: OnceLock<Regex> = OnceLock::new();
    static C: OnceLock<Regex> = OnceLock::new();
    let s = re(r"\\'([0-9a-fA-F]{2})", &A).replace_all(data, |c: &regex::Captures| cp1252(u8::from_str_radix(&c[1], 16).unwrap_or(32)).to_string());
    let s = re(r"\\u(-?\d+)\??", &U).replace_all(&s, |c: &regex::Captures| {
        char::from_u32((c[1].parse::<i64>().unwrap_or(32).rem_euclid(65536)) as u32).unwrap_or(' ').to_string()
    });
    let s = re(r"\\pard?", &P).replace_all(&s, "\n");
    let s = re(r"\{\\\*[^{}]*\}", &G).replace_all(&s, "");
    let s = re(r"\\[a-zA-Z]+-?\d* ?", &C).replace_all(&s, "");
    s.replace(['{', '}'], "")
}

fn strip_html(s: &str) -> String {
    static S: OnceLock<Regex> = OnceLock::new();
    static B: OnceLock<Regex> = OnceLock::new();
    static T: OnceLock<Regex> = OnceLock::new();
    let s = re(r"(?is)<script.*?</script>|<style.*?</style>", &S).replace_all(s, " ");
    let s = re(r"(?i)<br\s*/?>|</p>|</div>|</h\d>|</li>|</tr>", &B).replace_all(&s, "\n");
    let s = re(r"<[^>]+>", &T).replace_all(&s, " ");
    xml::unescape(&s.replace("&nbsp;", " "))
}

fn binary_strings(data: &[u8]) -> String {
    let u: Vec<u16> = data.chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect();
    let txt: String = String::from_utf16_lossy(&u);
    static R: OnceLock<Regex> = OnceLock::new();
    let rx = re(r"[\wÀ-ỹ][\w\sÀ-ỹ.,;:!?()%/\-]{20,}", &R);
    let parts: Vec<&str> = rx.find_iter(&txt).map(|m| m.as_str()).collect();
    if !parts.is_empty() {
        return parts.join("\n");
    }
    let mut out = vec![];
    let mut cur = Vec::new();
    for &b in data {
        if (0x20..0x7f).contains(&b) { cur.push(b) } else {
            if cur.len() >= 20 { out.push(String::from_utf8_lossy(&cur).into_owned()); }
            cur.clear();
        }
    }
    out.join("\n")
}

fn read_limited(p: &Path, n: usize) -> Vec<u8> {
    let mut v = Vec::new();
    if let Ok(f) = fs::File::open(p) {
        let _ = f.take(n as u64).read_to_end(&mut v);
    }
    v
}

fn read_eml(p: &Path) -> String {
    let raw = decode_bytes(&read_limited(p, 8 << 20));
    let (head, body) = raw.split_once("\r\n\r\n").or_else(|| raw.split_once("\n\n")).unwrap_or((&raw, ""));
    let hv = |k: &str| head.lines().find(|l| l.to_lowercase().starts_with(&format!("{k}:"))).map(|l| l[k.len() + 1..].trim().to_string()).unwrap_or_default();
    let body = if body.contains("<html") || body.contains("<HTML") { strip_html(body) } else { body.to_string() };
    format!("Tiêu đề: {}\nTừ: {}\n{}", hv("subject"), hv("from"), body)
}

pub fn extract_text(path: &Path, max_chars: usize) -> String {
    let ext = crate::scanner::ext_of(&path.to_string_lossy());
    let e = ext.as_str();
    let text = if TEXT_EXT.contains(&e) {
        decode_bytes(&read_limited(path, max_chars * 4))
    } else if HTML_EXT.contains(&e) {
        strip_html(&decode_bytes(&read_limited(path, max_chars * 6)))
    } else {
        match e {
            ".docx" | ".docm" | ".dotx" | ".dotm" => read_docx(path),
            ".pptx" | ".pptm" => read_pptx(path),
            ".xlsx" | ".xlsm" | ".xltx" | ".xltm" => read_xlsx(path),
            ".odt" | ".ods" | ".odp" => read_odf(path),
            ".pdf" => read_pdf(path, max_chars).0,
            ".rtf" => read_rtf(&decode_bytes(&read_limited(path, max_chars * 4))),
            ".eml" => read_eml(path),
            ".doc" | ".xls" | ".ppt" | ".dot" => binary_strings(&read_limited(path, 8 << 20)),
            _ => return String::new(),
        }
    };
    static WS: OnceLock<Regex> = OnceLock::new();
    static NL: OnceLock<Regex> = OnceLock::new();
    let t = re(r"[ \t\u{a0}]+", &WS).replace_all(&text, " ");
    let t = re(r"\n\s*\n+", &NL).replace_all(&t, "\n");
    t.trim().chars().take(max_chars).collect()
}

fn office_props(z: &mut Zip, meta: &mut Map<String, Value>) {
    if let Some(x) = zip_text(z, "docProps/core.xml", 1 << 20) {
        let mut cur = "";
        for t in xml::tokens(&x) {
            match t {
                Tok::Start(n, _) => cur = n,
                Tok::End(_) => cur = "",
                Tok::Text(s) if !s.trim().is_empty() => match cur {
                    "title" => { meta.insert("tieu_de_tl".into(), json!(s.trim())); }
                    "creator" => { meta.insert("tac_gia".into(), json!(s.trim())); }
                    _ => {}
                },
                _ => {}
            }
        }
    }
    if let Some(x) = zip_text(z, "docProps/app.xml", 1 << 20) {
        let mut cur = "";
        for t in xml::tokens(&x) {
            match t {
                Tok::Start(n, _) => cur = n,
                Tok::End(_) => cur = "",
                Tok::Text(s) if (cur == "Pages" || cur == "Slides") && s.trim().chars().all(|c| c.is_ascii_digit()) && !s.trim().is_empty() => {
                    meta.insert("so_trang".into(), json!(format!("{} trang", s.trim())));
                }
                _ => {}
            }
        }
    }
}

#[derive(Default, Debug, Clone)]
pub struct ImageInfo {
    pub format: String,
    pub width: u64,
    pub height: u64,
    pub taken: String,
    pub camera: String,
}

pub fn image_info(path: &Path) -> ImageInfo {
    let mut info = ImageInfo::default();
    let head = read_limited(path, 64);
    if let Ok(t) = imagesize::image_type(&head) {
        use imagesize::ImageType as T;
        info.format = match t {
            T::Jpeg => "JPEG", T::Png => "PNG", T::Gif => "GIF", T::Bmp => "BMP", T::Webp => "WEBP",
            T::Tiff => "TIFF", T::Ico => "ICO", T::Heif(_) => "HEIF", _ => "",
        }.to_string();
    }
    if let Ok(sz) = imagesize::size(path) {
        info.width = sz.width as u64;
        info.height = sz.height as u64;
    }
    if path.to_string_lossy().to_lowercase().ends_with(".svg") {
        info.format = "SVG".into();
    }
    if let Ok(f) = fs::File::open(path) {
        let mut br = std::io::BufReader::new(f);
        if let Ok(ex) = exif::Reader::new().read_from_container(&mut br) {
            let ascii = |tag| ex.get_field(tag, exif::In::PRIMARY).and_then(|f| match &f.value {
                exif::Value::Ascii(v) => v.first().map(|b| String::from_utf8_lossy(b).trim().trim_end_matches('\0').to_string()),
                _ => None,
            });
            let taken = ascii(exif::Tag::DateTimeOriginal).or_else(|| ascii(exif::Tag::DateTime)).unwrap_or_default();
            if !taken.is_empty() {
                info.taken = chrono::NaiveDateTime::parse_from_str(&taken.chars().take(19).collect::<String>(), "%Y:%m:%d %H:%M:%S")
                    .map(|d| d.format("%d/%m/%Y %H:%M").to_string()).unwrap_or(taken);
            }
            let make = ascii(exif::Tag::Make).unwrap_or_default();
            let model = ascii(exif::Tag::Model).unwrap_or_default();
            info.camera = if !make.is_empty() && model.starts_with(&make) { model } else { format!("{make} {model}").trim().to_string() };
        }
    }
    info
}

pub fn describe_image(info: &ImageInfo, ext: &str) -> String {
    let fmt = if info.format.is_empty() { ext.trim_start_matches('.').to_uppercase() } else { info.format.clone() };
    let mut parts = vec![format!("Ảnh {fmt}")];
    if info.width > 0 {
        let mp = (info.width * info.height) as f64 / 1e6;
        parts.push(format!("{}×{} px{}", info.width, info.height, if mp >= 0.5 { format!(" ({mp:.1} MP)") } else { String::new() }));
    }
    if !info.taken.is_empty() {
        parts.push(format!("chụp lúc {}", info.taken));
    }
    if !info.camera.is_empty() {
        parts.push(format!("thiết bị: {}", info.camera));
    }
    parts.join(", ") + "."
}

/// Số trang / sheet, tác giả, tiêu đề; ảnh: kích thước, ngày chụp, thiết bị.
pub fn extract_meta(path: &Path) -> (Map<String, Value>, Option<ImageInfo>) {
    let ext = crate::scanner::ext_of(&path.to_string_lossy());
    let mut meta = Map::new();
    let mut img = None;
    match ext.as_str() {
        ".docx" | ".docm" | ".dotx" | ".dotm" | ".pptx" | ".pptm" => {
            if let Some(mut z) = open_zip(path) { office_props(&mut z, &mut meta) }
        }
        ".xlsx" | ".xlsm" | ".xltx" | ".xltm" => {
            if let Some(mut z) = open_zip(path) {
                office_props(&mut z, &mut meta);
                let n = xlsx_sheets(&mut z).len();
                if n > 0 { meta.insert("so_trang".into(), json!(format!("{n} sheet"))); }
            }
        }
        ".pdf" => {
            if let (_, Some(n)) = read_pdf_pages(path) { meta.insert("so_trang".into(), json!(format!("{n} trang"))); }
        }
        e if crate::scanner::is_image(e) => {
            let im = image_info(path);
            if im.width > 0 { meta.insert("kich_thuoc_anh".into(), json!(format!("{}×{} px", im.width, im.height))); }
            if !im.taken.is_empty() { meta.insert("ngay_chup".into(), json!(im.taken)); }
            if !im.camera.is_empty() { meta.insert("thiet_bi".into(), json!(im.camera)); }
            img = Some(im);
        }
        _ => {}
    }
    (meta, img)
}

fn read_pdf_pages(p: &Path) -> (String, Option<usize>) {
    let path = p.to_path_buf();
    match std::panic::catch_unwind(move || lopdf::Document::load(&path).ok().map(|d| d.get_pages().len())) {
        Ok(n) => (String::new(), n),
        Err(_) => (String::new(), None),
    }
}
