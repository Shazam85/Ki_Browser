//! Dữ liệu người dùng: một file JSON, ghi kiểu "file tạm rồi đổi tên" để không hỏng khi mất điện.
use serde::{Deserialize, Serialize};
use std::{fs, path::PathBuf, time::SystemTime};

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct Page {
    #[serde(rename = "t", default)]
    pub title: String,
    #[serde(rename = "u", default)]
    pub url: String,
    #[serde(rename = "d", default)]
    pub time: i64,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default)]
pub struct Data {
    pub favorites: Vec<Page>,
    pub history: Vec<Page>,
    pub links: Vec<Page>,
    pub tabs: Vec<Page>,
    pub pinned: Vec<usize>,
    pub active: usize,
    pub engine: String,
    pub theme: String,
    pub block_ads: bool,
    pub favbar: bool,
    pub news: bool,
    pub background: bool,
    pub sleep_min: u64,
    pub import_offered: bool,
    pub sync: SyncMeta,
    /// Mã tiện ích do WebView2 cấp -> mã trên cửa hàng (tên thư mục).
    pub exts: std::collections::BTreeMap<String, String>,
}

/// Ghi nhớ của phần đồng bộ (mã đăng nhập KHÔNG nằm ở đây mà ở `auth.bin`, mã hóa bằng DPAPI).
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct SyncMeta {
    pub account: Option<Account>,
    /// Tài khoản và dấu thời gian của bản trên mây đã nhận lần trước.
    pub seen_account: String,
    pub seen: String,
    /// Có thay đổi trên máy chưa đẩy lên.
    pub dirty: bool,
    pub device_id: String,
    pub sent_seen: Vec<String>,
    pub tabs_sent: String,
    pub last: i64,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize, PartialEq)]
pub struct Account {
    pub email: String,
    pub name: String,
    #[serde(default)]
    pub picture: String,
}

impl Default for Data {
    fn default() -> Self {
        let l = |t: &str, u: &str| Page { title: t.into(), url: u.into(), time: 0 };
        Self {
            favorites: vec![],
            history: vec![],
            links: vec![
                l("Google", "https://www.google.com"),
                l("YouTube", "https://www.youtube.com"),
                l("Facebook", "https://www.facebook.com"),
                l("Gmail", "https://mail.google.com"),
                l("Zalo", "https://chat.zalo.me"),
                l("VnExpress", "https://vnexpress.net"),
                l("Tuổi Trẻ", "https://tuoitre.vn"),
                l("Google Dịch", "https://translate.google.com/?sl=vi&tl=en"),
                l("Wikipedia", "https://vi.wikipedia.org"),
                l("Shopee", "https://shopee.vn"),
                l("Copilot", "https://copilot.microsoft.com"),
                l("Claude", "https://claude.ai"),
            ],
            tabs: vec![],
            pinned: vec![],
            active: 0,
            engine: "google".into(),
            theme: "system".into(),
            block_ads: true,
            favbar: true,
            news: true,
            background: true,
            sleep_min: 30,
            import_offered: false,
            exts: Default::default(),
            sync: SyncMeta { dirty: true, ..Default::default() },
        }
    }
}

pub fn now() -> i64 {
    SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).map_or(0, |d| d.as_millis() as i64)
}

/// `%LOCALAPPDATA%\KiiRust` – tách khỏi bản cũ nên hai bản cài song song không ảnh hưởng nhau.
pub fn dir() -> PathBuf {
    let base = std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(std::env::temp_dir);
    base.join("KiiRust")
}

impl Data {
    pub fn load() -> Self {
        let f = dir().join("data.json");
        let Ok(raw) = fs::read_to_string(&f) else { return Self::default() };
        serde_json::from_str(&raw).unwrap_or_else(|_| {
            // Giữ lại file hỏng để còn cứu được, không ghi đè.
            let _ = fs::rename(&f, dir().join(format!("data.hong-{}.json", now())));
            Self::default()
        })
    }

    pub fn save(&self) {
        let d = dir();
        let _ = fs::create_dir_all(&d);
        let tmp = d.join("data.tmp");
        if let Ok(s) = serde_json::to_string(self) {
            if fs::write(&tmp, s).is_ok() {
                let _ = fs::rename(&tmp, d.join("data.json"));
            }
        }
    }

    pub fn visit(&mut self, url: &str, title: &str) {
        if !(url.starts_with("http://") || url.starts_with("https://")) {
            return;
        }
        self.history.retain(|p| p.url != url);
        let title = if title.is_empty() { url } else { title };
        self.history.insert(0, Page { title: title.into(), url: url.into(), time: now() });
        self.history.truncate(5000);
    }

    /// Trả về số mục thật sự được thêm.
    pub fn merge(into: &mut Vec<Page>, from: Vec<Page>) -> usize {
        let mut seen: std::collections::HashSet<String> = into.iter().map(|p| p.url.clone()).collect();
        let before = into.len();
        into.extend(from.into_iter().filter(|p| crate::net::is_web(&p.url) && seen.insert(p.url.clone())));
        into.len() - before
    }

    pub fn suggest(&self, q: &str) -> Vec<&Page> {
        let q = q.trim().to_lowercase();
        if q.is_empty() {
            return vec![];
        }
        let mut seen = std::collections::HashSet::new();
        let hit = |p: &&Page| p.url.to_lowercase().contains(&q) || p.title.to_lowercase().contains(&q);
        self.favorites.iter().chain(&self.history).filter(hit).filter(|p| seen.insert(&p.url)).take(6).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn p(t: &str, u: &str) -> Page {
        Page { title: t.into(), url: u.into(), time: 0 }
    }
    #[test]
    fn history_and_merge() {
        let mut d = Data::default();
        d.visit("https://a.vn", "A");
        d.visit("https://b.vn", "");
        d.visit("https://a.vn", "A2");
        d.visit("about:blank", "x");
        assert_eq!(d.history.len(), 2);
        assert_eq!(d.history[0].title, "A2");
        assert_eq!(d.history[1].title, "https://b.vn");
        let n = Data::merge(&mut d.favorites, vec![p("A", "https://a.vn"), p("A", "https://a.vn"), p("X", "javascript:x")]);
        assert_eq!((n, d.favorites.len()), (1, 1));
        assert_eq!(d.suggest("A.VN").len(), 1);
    }
    #[test]
    fn old_file_with_missing_fields_loads() {
        let d: Data = serde_json::from_str(r#"{"engine":"bing"}"#).unwrap();
        assert_eq!(d.engine, "bing");
        assert!(d.block_ads && !d.links.is_empty());
    }
}
