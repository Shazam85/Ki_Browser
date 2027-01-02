//! Ảnh nền Bing và tin tức RSS cho trang chủ. Chạy ở luồng riêng; lỗi mạng chỉ làm thiếu tin.
use serde::Serialize;
use std::{thread, time::Duration};

#[derive(Serialize, Clone, Debug, PartialEq)]
pub struct News {
    pub title: String,
    pub link: String,
    pub source: String,
    pub image: String,
}

fn get(url: &str) -> Option<String> {
    let agent: ureq::Agent = ureq::Agent::config_builder()
        .timeout_global(Some(Duration::from_secs(15)))
        .tls_config(ureq::tls::TlsConfig::builder().provider(ureq::tls::TlsProvider::NativeTls).build())
        .build()
        .into();
    let mut r = agent.get(url).header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Kii").call().ok()?;
    r.body_mut().with_config().limit(4 << 20).read_to_string().ok()
}

pub fn bing() -> Option<(String, String)> {
    let v: serde_json::Value =
        serde_json::from_str(&get("https://www.bing.com/HPImageArchive.aspx?format=js&idx=0&n=1&mkt=vi-VN")?).ok()?;
    let i = &v["images"][0];
    Some((format!("https://www.bing.com{}", i["url"].as_str()?), i["copyright"].as_str().unwrap_or("").into()))
}

pub fn news() -> Vec<News> {
    let feeds = [
        ("VnExpress", "https://vnexpress.net/rss/tin-moi-nhat.rss"),
        ("Tuổi Trẻ", "https://tuoitre.vn/rss/tin-moi-nhat.rss"),
        ("Thanh Niên", "https://thanhnien.vn/rss/home.rss"),
    ];
    let jobs: Vec<_> = feeds.map(|(s, u)| thread::spawn(move || get(u).map(|x| parse(&x, s)).unwrap_or_default())).into();
    let lists: Vec<Vec<News>> = jobs.into_iter().map(|j| j.join().unwrap_or_default()).collect();
    let longest = lists.iter().map(Vec::len).max().unwrap_or(0);
    (0..longest).flat_map(|i| lists.iter().filter_map(move |l| l.get(i).cloned())).take(36).collect()
}

fn between<'a>(s: &'a str, a: &str, b: &str) -> Option<&'a str> {
    let i = s.find(a)? + a.len();
    Some(&s[i..i + s[i..].find(b)?])
}

fn tag<'a>(s: &'a str, t: &str) -> Option<&'a str> {
    let i = s.find(&format!("<{t}"))?;
    let v = between(&s[i..], ">", &format!("</{t}>"))?.trim();
    Some(v.strip_prefix("<![CDATA[").and_then(|x| x.strip_suffix("]]>")).unwrap_or(v).trim())
}

fn unescape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut rest = s;
    while let Some(i) = rest.find('&') {
        out.push_str(&rest[..i]);
        rest = &rest[i..];
        let end = rest.char_indices().take(12).find(|c| c.1 == ';').map(|c| c.0);
        let ch = end.and_then(|e| match &rest[1..e] {
            "amp" => Some('&'),
            "lt" => Some('<'),
            "gt" => Some('>'),
            "quot" => Some('"'),
            "apos" => Some('\''),
            "nbsp" => Some(' '),
            n => match n.strip_prefix("#x").or(n.strip_prefix("#X")) {
                Some(h) => u32::from_str_radix(h, 16).ok().and_then(char::from_u32),
                None => n.strip_prefix('#').and_then(|d| d.parse().ok()).and_then(char::from_u32),
            },
        });
        match (ch, end) {
            (Some(c), Some(e)) => {
                out.push(c);
                rest = &rest[e + 1..];
            }
            _ => {
                out.push('&');
                rest = &rest[1..];
            }
        }
    }
    out + rest
}

pub fn parse(xml: &str, source: &str) -> Vec<News> {
    xml.split("<item").skip(1).filter_map(|it| {
        let it = it.split("</item>").next()?;
        let title = unescape(tag(it, "title")?);
        let link = unescape(tag(it, "link")?);
        if title.is_empty() || !link.starts_with("https://") {
            return None;
        }
        let d = unescape(tag(it, "description").unwrap_or(""));
        let image = between(&d, "<img", ">")
            .and_then(|i| between(i, "src=\"", "\"").or_else(|| between(i, "src='", "'")))
            .or_else(|| it.find("<enclosure").and_then(|i| between(&it[i..], "url=\"", "\"")))
            .map(unescape)
            .filter(|u| u.starts_with("https://"))
            .unwrap_or_default();
        Some(News { title, link, source: source.into(), image })
    }).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rss() {
        let x = r#"<rss><channel><title>T</title><item><title><![CDATA[Giá &quot;vàng&quot; & bạc]]></title>
          <link>https://a.vn/1?x=1&amp;y=2</link><description><![CDATA[<a href="x"><img src="https://i.vn/a.jpg"></a> tin]]></description></item>
          <item><title>B&#7843;o</title><link>https://a.vn/2</link><enclosure url="https://i.vn/b.jpg"/></item>
          <item><title>xấu</title><link>javascript:alert(1)</link></item><item>"#;
        let n = parse(x, "A");
        assert_eq!(n.len(), 2);
        assert_eq!(n[0].title, "Giá \"vàng\" & bạc");
        assert_eq!(n[0].link, "https://a.vn/1?x=1&y=2");
        assert_eq!(n[0].image, "https://i.vn/a.jpg");
        assert_eq!((n[1].title.as_str(), n[1].image.as_str()), ("Bảo", "https://i.vn/b.jpg"));
    }
}
