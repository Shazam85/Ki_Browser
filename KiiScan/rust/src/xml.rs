//! Bộ tách XML tối giản cho file Office (docx/xlsx/pptx/odt): nhanh, không cấp phát cây DOM.
#[derive(Debug, PartialEq)]
pub enum Tok<'a> {
    Start(&'a str, &'a str),
    Empty(&'a str, &'a str),
    End(&'a str),
    Text(String),
}

/// Tên cục bộ (bỏ tiền tố namespace "w:", "a:" …).
fn local(name: &str) -> &str {
    name.rsplit(':').next().unwrap_or(name)
}

pub fn unescape(s: &str) -> String {
    if !s.contains('&') {
        return s.to_string();
    }
    let mut out = String::with_capacity(s.len());
    let mut rest = s;
    while let Some(i) = rest.find('&') {
        out.push_str(&rest[..i]);
        let after = &rest[i + 1..];
        match after.find(';') {
            Some(e) if e <= 10 => {
                let ent = &after[..e];
                let ch = match ent {
                    "amp" => Some('&'),
                    "lt" => Some('<'),
                    "gt" => Some('>'),
                    "quot" => Some('"'),
                    "apos" => Some('\''),
                    _ if ent.starts_with("#x") || ent.starts_with("#X") => u32::from_str_radix(&ent[2..], 16).ok().and_then(char::from_u32),
                    _ if ent.starts_with('#') => ent[1..].parse().ok().and_then(char::from_u32),
                    _ => None,
                };
                match ch {
                    Some(c) => {
                        out.push(c);
                        rest = &after[e + 1..];
                    }
                    None => {
                        out.push('&');
                        rest = after;
                    }
                }
            }
            _ => {
                out.push('&');
                rest = after;
            }
        }
    }
    out.push_str(rest);
    out
}

pub struct Tokens<'a> {
    s: &'a str,
    pos: usize,
}

pub fn tokens(s: &str) -> Tokens<'_> {
    Tokens { s, pos: 0 }
}

impl<'a> Iterator for Tokens<'a> {
    type Item = Tok<'a>;
    fn next(&mut self) -> Option<Tok<'a>> {
        loop {
            let rest = &self.s[self.pos..];
            if rest.is_empty() {
                return None;
            }
            if !rest.starts_with('<') {
                let end = rest.find('<').unwrap_or(rest.len());
                self.pos += end;
                return Some(Tok::Text(unescape(&rest[..end])));
            }
            if rest.starts_with("<!--") {
                self.pos += rest.find("-->").map(|i| i + 3).unwrap_or(rest.len());
                continue;
            }
            if rest.starts_with("<![CDATA[") {
                let end = rest.find("]]>").unwrap_or(rest.len());
                self.pos += (end + 3).min(rest.len());
                return Some(Tok::Text(rest[9..end].to_string()));
            }
            if rest.starts_with("<?") || rest.starts_with("<!") {
                self.pos += rest.find('>').map(|i| i + 1).unwrap_or(rest.len());
                continue;
            }
            // thẻ: tìm '>' ngoài dấu nháy
            let bytes = rest.as_bytes();
            let mut i = 1;
            let mut q = 0u8;
            while i < bytes.len() {
                let c = bytes[i];
                if q != 0 {
                    if c == q {
                        q = 0;
                    }
                } else if c == b'"' || c == b'\'' {
                    q = c;
                } else if c == b'>' {
                    break;
                }
                i += 1;
            }
            let inner = &rest[1..i.min(rest.len())];
            self.pos += (i + 1).min(rest.len());
            if let Some(n) = inner.strip_prefix('/') {
                return Some(Tok::End(local(n.trim())));
            }
            let (body, empty) = match inner.strip_suffix('/') {
                Some(b) => (b, true),
                None => (inner, false),
            };
            let split = body.find(|c: char| c.is_whitespace()).unwrap_or(body.len());
            let name = local(&body[..split]);
            let attrs = &body[split..];
            return Some(if empty { Tok::Empty(name, attrs) } else { Tok::Start(name, attrs) });
        }
    }
}

/// Giá trị thuộc tính (so khớp tên cục bộ, vd "r:id" khớp "id" khi full=false).
pub fn attr(attrs: &str, name: &str) -> Option<String> {
    let mut rest = attrs;
    loop {
        rest = rest.trim_start();
        let eq = rest.find('=')?;
        let key = rest[..eq].trim();
        let after = rest[eq + 1..].trim_start();
        let q = after.chars().next()?;
        if q != '"' && q != '\'' {
            return None;
        }
        let end = after[1..].find(q)? + 1;
        let val = &after[1..end];
        if key == name || (!name.contains(':') && local(key) == name && !key.starts_with("xmlns")) {
            return Some(unescape(val));
        }
        rest = &after[end + 1..];
    }
}

/// Lấy chữ theo đoạn (<w:p>, <a:p>, <text:p>, <text:h>); odf = lấy mọi chữ trong đoạn.
pub fn paragraphs(xml: &str, para_tags: &[&str], odf: bool) -> String {
    let mut out: Vec<String> = Vec::new();
    let mut depth = 0usize;
    let mut in_t = 0usize;
    let mut buf = String::new();
    for t in tokens(xml) {
        match t {
            Tok::Start(n, _) => {
                if para_tags.contains(&n) {
                    if depth == 0 {
                        buf.clear();
                    }
                    depth += 1;
                } else if depth > 0 && n == "t" {
                    in_t += 1;
                } else if depth > 0 && n == "tab" {
                    buf.push('\t');
                }
            }
            Tok::Empty(n, _) => {
                if depth > 0 {
                    match n {
                        "tab" => buf.push('\t'),
                        "br" | "cr" | "line-break" => buf.push(' '),
                        "s" if odf => buf.push(' '),
                        _ => {}
                    }
                }
            }
            Tok::End(n) => {
                if para_tags.contains(&n) && depth > 0 {
                    depth -= 1;
                    if depth == 0 {
                        let line = buf.trim().to_string();
                        if !line.is_empty() && out.last() != Some(&line) {
                            out.push(line);
                        }
                        buf.clear();
                    }
                } else if n == "t" && in_t > 0 {
                    in_t -= 1;
                }
            }
            Tok::Text(s) => {
                if depth > 0 && (odf || in_t > 0) {
                    buf.push_str(&s);
                }
            }
        }
    }
    out.join("\n")
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn docx_like() {
        let x = r#"<?xml version="1.0"?><w:document><w:body><w:p><w:r><w:t>Xin &amp; chào</w:t></w:r><w:r><w:tab/><w:t xml:space="preserve"> bạn</w:t></w:r></w:p><w:p/><w:p><w:r><w:t>Đoạn 2 &#x1EA0;</w:t></w:r></w:p></w:body></w:document>"#;
        assert_eq!(paragraphs(x, &["p"], false), "Xin & chào\t bạn\nĐoạn 2 Ạ");
        assert_eq!(attr(r#" name="Sheet 1" r:id='rId2'"#, "name").as_deref(), Some("Sheet 1"));
        assert_eq!(attr(r#" name="Sheet 1" r:id='rId2'"#, "r:id").as_deref(), Some("rId2"));
    }
}
