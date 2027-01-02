//! Hiểu nội dung gõ ở thanh địa chỉ và danh sách chặn quảng cáo.
use url::Url;

pub const ENGINES: [(&str, &str, &str); 4] = [
    ("google", "Google", "https://www.google.com/search?q="),
    ("coccoc", "Cốc Cốc", "https://coccoc.com/search?query="),
    ("bing", "Bing", "https://www.bing.com/search?q="),
    ("duckduckgo", "DuckDuckGo", "https://duckduckgo.com/?q="),
];

/// Địa chỉ được phép mở từ dòng lệnh, tiến trình khác hoặc giao diện.
pub fn is_web(u: &str) -> bool {
    Url::parse(u).is_ok_and(|u| matches!(u.scheme(), "http" | "https" | "file"))
}

pub fn resolve(input: &str, engine: &str) -> Option<String> {
    let s = input.trim();
    if s.is_empty() {
        return None;
    }
    if s.contains("://") && is_web(s) {
        return Some(s.to_string());
    }
    let host = s.split(['/', '?', '#']).next().unwrap_or("");
    let name = host.split(':').next().unwrap_or("");
    let port_ok = host.split_once(':').is_none_or(|(_, p)| p.parse::<u16>().is_ok());
    if !s.contains(char::is_whitespace) && port_ok {
        if name == "localhost" || name.parse::<std::net::Ipv4Addr>().is_ok() {
            return Some(format!("http://{s}"));
        }
        let tld = name.rsplit('.').next().unwrap_or("");
        if name.contains('.') && !name.starts_with('.') && tld.len() >= 2 && tld.chars().all(char::is_alphabetic) {
            let u = format!("https://{s}");
            if is_web(&u) {
                return Some(u);
            }
        }
    }
    let prefix = ENGINES.iter().find(|e| e.0 == engine).unwrap_or(&ENGINES[0]).2;
    let q: String = url::form_urlencoded::byte_serialize(s.as_bytes()).collect();
    Some(format!("{prefix}{q}"))
}

pub const AD_HOSTS: &[&str] = &[
    "doubleclick.net", "googlesyndication.com", "googleadservices.com", "google-analytics.com",
    "adservice.google.com", "scorecardresearch.com", "adnxs.com", "taboola.com", "outbrain.com",
    "criteo.com", "criteo.net", "amazon-adsystem.com", "ads-twitter.com", "hotjar.com", "moatads.com",
    "pubmatic.com", "rubiconproject.com", "googletagservices.com", "casalemedia.com", "openx.net",
    "adform.net", "smartadserver.com", "teads.tv", "quantserve.com", "mgid.com", "popads.net",
    "propellerads.com", "yieldmo.com", "sharethrough.com", "admicro.vn", "eclick.vn", "yomedia.vn",
    "ambientplatform.vn", "adtimaserver.vn",
];

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn omnibox() {
        let r = |s| resolve(s, "google").unwrap();
        assert_eq!(r("vnexpress.net"), "https://vnexpress.net");
        assert_eq!(r(" https://a.vn/x?y=1 "), "https://a.vn/x?y=1");
        assert_eq!(r("localhost:3000/a"), "http://localhost:3000/a");
        assert_eq!(r("192.168.1.1"), "http://192.168.1.1");
        assert_eq!(r("thời tiết"), "https://www.google.com/search?q=th%E1%BB%9Di+ti%E1%BA%BFt");
        assert!(r("3.14").starts_with("https://www.google.com/search"));
        assert!(r("javascript:alert(1)").starts_with("https://www.google.com/search"));
        assert!(r("a.b:c").starts_with("https://www.google.com/search"));
        assert!(resolve("a b", "coccoc").unwrap().starts_with("https://coccoc.com/"));
        assert_eq!(resolve("  ", "google"), None);
    }
    #[test]
    fn web_only() {
        assert!(is_web("https://a.vn"));
        assert!(!is_web("javascript:alert(1)"));
        assert!(!is_web("--flag"));
        assert!(!is_web("C:\\x.html"));
    }
}
