//! Gọi HTTP có giới hạn thời gian và dung lượng. Trả về cả mã lỗi để nơi gọi tự quyết định.
use std::{io::Read, time::Duration};

pub const UA: &str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

pub struct Reply {
    pub status: u16,
    pub body: Vec<u8>,
}

impl Reply {
    pub fn text(&self) -> String {
        String::from_utf8_lossy(&self.body).into_owned()
    }
    pub fn json(&self) -> serde_json::Value {
        serde_json::from_slice(&self.body).unwrap_or_default()
    }
}

pub struct Req<'a> {
    pub method: &'a str,
    pub url: &'a str,
    pub token: Option<&'a str>,
    pub body: Option<(&'a str, &'a [u8])>,
    pub limit: u64,
}

impl<'a> Req<'a> {
    pub fn get(url: &'a str) -> Self {
        Self { method: "GET", url, token: None, body: None, limit: 8 << 20 }
    }
}

pub fn send(r: Req) -> Result<Reply, String> {
    let agent: ureq::Agent = ureq::Agent::config_builder()
        .timeout_global(Some(Duration::from_secs(90)))
        .timeout_connect(Some(Duration::from_secs(20)))
        .http_status_as_error(false)
        .tls_config(ureq::tls::TlsConfig::builder().provider(ureq::tls::TlsProvider::NativeTls)
            // Kho chứng chỉ của Windows (mặc định của ureq là danh sách đóng sẵn, từ chối máy chủ Google).
            .root_certs(ureq::tls::RootCerts::PlatformVerifier).build())
        .build()
        .into();
    let mut b = ureq::http::Request::builder().method(r.method).uri(r.url).header("User-Agent", UA);
    if let Some(t) = r.token {
        b = b.header("Authorization", format!("Bearer {t}"));
    }
    let res = match r.body {
        Some((kind, data)) => agent.run(b.header("Content-Type", kind).body(data).map_err(|e| e.to_string())?),
        None => agent.run(b.body(()).map_err(|e| e.to_string())?),
    };
    let mut res = res.map_err(|e| format!("lỗi mạng: {e}"))?;
    let status = res.status().as_u16();
    let mut body = vec![];
    res.body_mut().as_reader().take(r.limit + 1).read_to_end(&mut body).map_err(|e| format!("lỗi mạng: {e}"))?;
    if body.len() as u64 > r.limit {
        return Err("dữ liệu tải về quá lớn".into());
    }
    Ok(Reply { status, body })
}
