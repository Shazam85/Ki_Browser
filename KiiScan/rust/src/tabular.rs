//! Đọc bảng từ Excel (.xlsx/.xlsm) hoặc CSV (tự nhận dấu phân cách , ; tab) — dùng khi nhập danh sách hồ sơ.
use std::path::Path;

pub fn read_table(path: &Path) -> Result<Vec<Vec<String>>, String> {
    let ext = crate::scanner::ext_of(&path.to_string_lossy());
    if ext == ".csv" || ext == ".txt" || ext == ".tsv" {
        let data = std::fs::read(path).map_err(|e| e.to_string())?;
        return Ok(parse_csv(&crate::extract::decode_bytes(&data)));
    }
    let f = std::fs::File::open(path).map_err(|e| e.to_string())?;
    let mut z = zip::ZipArchive::new(f).map_err(|_| "File không phải Excel .xlsx hợp lệ (file .xls cũ hãy lưu lại thành .xlsx)".to_string())?;
    let shared = shared(&mut z);
    let ds = crate::extract::xlsx_date_styles(&mut z);
    let sheets = crate::extract::xlsx_sheets(&mut z);
    let first = sheets.first().map(|s| s.1.clone()).unwrap_or_else(|| "xl/worksheets/sheet1.xml".into());
    Ok(crate::extract::xlsx_rows(&mut z, &first, &shared, &ds, 2_000_000))
}

fn shared(z: &mut zip::ZipArchive<std::fs::File>) -> Vec<String> {
    use crate::xml::Tok;
    let mut out = vec![];
    if let Some(x) = crate::extract::zip_text(z, "xl/sharedStrings.xml", 256 << 20) {
        let mut cur: Option<String> = None;
        let mut in_t = false;
        let mut in_rph = false;
        for t in crate::xml::tokens(&x) {
            match t {
                Tok::Start("si", _) => cur = Some(String::new()),
                Tok::Empty("si", _) => out.push(String::new()),
                Tok::End("si") => out.push(cur.take().unwrap_or_default()),
                Tok::Start("rPh", _) => in_rph = true,
                Tok::End("rPh") => in_rph = false,
                Tok::Start("t", _) => in_t = true,
                Tok::End("t") => in_t = false,
                Tok::Text(s) if in_t && !in_rph => { if let Some(c) = cur.as_mut() { c.push_str(&s); } }
                _ => {}
            }
        }
    }
    out
}

pub fn parse_csv(text: &str) -> Vec<Vec<String>> {
    let sample: String = text.lines().take(5).collect::<Vec<_>>().join("\n");
    let delim = [';', '\t', ','].into_iter().max_by_key(|d| sample.matches(*d).count()).unwrap_or(',');
    let mut rows = vec![];
    let mut row = vec![];
    let mut cell = String::new();
    let mut inq = false;
    let mut chars = text.chars().peekable();
    while let Some(c) = chars.next() {
        if inq {
            if c == '"' {
                if chars.peek() == Some(&'"') { cell.push('"'); chars.next(); } else { inq = false; }
            } else { cell.push(c); }
        } else if c == '"' && cell.is_empty() {
            inq = true;
        } else if c == delim {
            row.push(std::mem::take(&mut cell).trim().to_string());
        } else if c == '\n' || c == '\r' {
            if c == '\r' && chars.peek() == Some(&'\n') { chars.next(); }
            row.push(std::mem::take(&mut cell).trim().to_string());
            if row.iter().any(|x| !x.is_empty()) { rows.push(std::mem::take(&mut row)); } else { row.clear(); }
        } else {
            cell.push(c);
        }
    }
    row.push(cell.trim().to_string());
    if row.iter().any(|x| !x.is_empty()) { rows.push(row); }
    rows
}

#[cfg(test)]
mod tests {
    #[test]
    fn csv() {
        let r = super::parse_csv("\u{feff}Mã hồ sơ;Doanh nghiệp;Ghi chú\nC-1;\"Omega; Ltd\";\"a \"\"b\"\"\"\n\n");
        assert_eq!(r.len(), 2);
        assert_eq!(r[1], vec!["C-1", "Omega; Ltd", "a \"b\""]);
    }
}
