//! Nhập Yêu thích từ trình duyệt khác và dữ liệu của Kii bản Flutter. Chỉ đọc file, không gửi đi đâu.
//! Mật khẩu: không đọc kho mật khẩu của trình duyệt khác (đã được mã hóa riêng cho chính trình duyệt đó).
use crate::store::Page;
use serde_json::Value;
use std::{fs, path::PathBuf};

#[derive(Default)]
pub struct Found {
    pub sources: Vec<String>,
    pub favorites: Vec<Page>,
    pub history: Vec<Page>,
}

fn env(k: &str) -> Option<PathBuf> {
    std::env::var_os(k).map(PathBuf::from)
}

fn profiles() -> Vec<(&'static str, PathBuf)> {
    let (Some(l), Some(r)) = (env("LOCALAPPDATA"), env("APPDATA")) else { return vec![] };
    let mut out = vec![];
    for (name, root) in [
        ("Google Chrome", l.join("Google/Chrome/User Data")),
        ("Microsoft Edge", l.join("Microsoft/Edge/User Data")),
        ("Cốc Cốc", l.join("CocCoc/Browser/User Data")),
        ("Brave", l.join("BraveSoftware/Brave-Browser/User Data")),
        ("Vivaldi", l.join("Vivaldi/User Data")),
        ("Opera", r.join("Opera Software/Opera Stable")),
    ] {
        let mut dirs = vec![root.clone()];
        if let Ok(rd) = fs::read_dir(&root) {
            dirs.extend(rd.flatten().map(|e| e.path()).filter(|p| p.is_dir()));
        }
        out.extend(dirs.into_iter().map(|d| d.join("Bookmarks")).filter(|f| f.is_file()).map(|f| (name, f)));
    }
    out
}

fn old_kii() -> Option<PathBuf> {
    Some(env("APPDATA")?.join("com.tenban/Ki/shared_preferences.json")).filter(|f| f.is_file())
}

/// Tên các nguồn có trên máy (để hỏi người dùng trước khi nhập).
pub fn sources() -> Vec<String> {
    let mut v: Vec<String> = old_kii().map(|_| "Kii bản cũ".to_string()).into_iter().collect();
    for (n, _) in profiles() {
        if !v.iter().any(|x| x == n) {
            v.push(n.into());
        }
    }
    v
}

pub fn run() -> Found {
    let mut f = Found { sources: sources(), ..Default::default() };
    if let Some(v) = old_kii().and_then(|p| fs::read_to_string(p).ok()).and_then(|s| serde_json::from_str::<Value>(&s).ok()) {
        f.favorites.extend(old_list(&v, "flutter.bookmarks"));
        f.history.extend(old_list(&v, "flutter.history"));
    }
    for (_, p) in profiles() {
        if let Ok(s) = fs::read_to_string(p) {
            f.favorites.extend(chromium(&s));
        }
    }
    f
}

fn old_list(v: &Value, key: &str) -> Vec<Page> {
    v[key].as_str().and_then(|s| serde_json::from_str(s).ok()).unwrap_or_default()
}

pub fn chromium(raw: &str) -> Vec<Page> {
    fn walk(n: &Value, out: &mut Vec<Page>, depth: u32) {
        if n["type"] == "url" {
            if let Some(u) = n["url"].as_str() {
                let us = n["date_added"].as_str().and_then(|s| s.parse::<i64>().ok()).unwrap_or(0);
                out.push(Page {
                    title: n["name"].as_str().unwrap_or(u).into(),
                    url: u.into(),
                    time: if us > 0 { us / 1000 - 11_644_473_600_000 } else { 0 },
                });
            }
        } else if depth < 64 {
            for c in n["children"].as_array().into_iter().flatten() {
                walk(c, out, depth + 1);
            }
        }
    }
    let mut out = vec![];
    if let Ok(v) = serde_json::from_str::<Value>(raw.trim_start_matches('\u{feff}')) {
        for k in ["bookmark_bar", "other", "synced"] {
            walk(&v["roots"][k], &mut out, 0);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reads_chromium_and_old_kii() {
        let b = chromium(r#"{"roots":{"bookmark_bar":{"type":"folder","children":[
            {"type":"url","name":"A","url":"https://a.vn","date_added":"13350000000000000"},
            {"type":"folder","name":"F","children":[{"type":"url","url":"https://b.vn"}]}]}}}"#);
        assert_eq!(b.len(), 2);
        assert!(b[0].time > 1_600_000_000_000);
        assert_eq!(b[1].title, "https://b.vn");
        assert!(chromium("hỏng").is_empty());
        let v: Value = serde_json::json!({"flutter.bookmarks": "[{\"t\":\"X\",\"u\":\"https://x.vn\",\"d\":5}]"});
        assert_eq!(old_list(&v, "flutter.bookmarks")[0].url, "https://x.vn");
        assert!(old_list(&v, "flutter.history").is_empty());
    }
}
