//! Đăng nhập Google: OAuth 2.0 + PKCE qua trình duyệt mặc định và địa chỉ 127.0.0.1, như Google khuyến nghị.
//! Mã làm mới (refresh token) được Windows mã hóa theo tài khoản người dùng (DPAPI).
use crate::{http, store::{self, Account}};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine};
use sha2::{Digest, Sha256};
use std::{
    collections::HashMap, fs, io::{BufRead, BufReader, Write}, net::TcpListener,
    time::{Duration, Instant},
};

const SCOPES: &str = "openid email profile https://www.googleapis.com/auth/drive.appdata";

/// Các địa chỉ của Google; bài kiểm thử thay bằng máy chủ giả.
#[derive(Clone)]
pub struct Google {
    pub client_id: String,
    pub client_secret: String,
    pub auth: String,
    pub token: String,
    pub userinfo: String,
    pub drive: String,
    pub upload: String,
}

impl Google {
    /// Mã ứng dụng truyền lúc build (GitHub Secrets), không nằm trong mã nguồn.
    pub fn real() -> Option<Self> {
        let id = option_env!("KI_GOOGLE_CLIENT_ID").filter(|s| !s.is_empty())?;
        Some(Self {
            client_id: id.into(),
            client_secret: option_env!("KI_GOOGLE_CLIENT_SECRET").unwrap_or("").into(),
            auth: "https://accounts.google.com/o/oauth2/v2/auth".into(),
            token: "https://oauth2.googleapis.com/token".into(),
            userinfo: "https://openidconnect.googleapis.com/v1/userinfo".into(),
            drive: "https://www.googleapis.com/drive/v3/files".into(),
            upload: "https://www.googleapis.com/upload/drive/v3/files".into(),
        })
    }
}

#[derive(Clone)]
pub struct Session {
    pub google: Google,
    pub refresh: String,
    access: String,
    expires: Instant,
}

#[derive(Debug, PartialEq)]
pub enum Fail {
    /// Google đã thu hồi hoặc hết hạn phiên: phải đăng nhập lại.
    SignedOut,
    Msg(String),
}
impl From<String> for Fail {
    fn from(s: String) -> Self {
        Fail::Msg(s)
    }
}

pub fn random(n: usize) -> Result<String, String> {
    let mut b = vec![0u8; n];
    getrandom::fill(&mut b).map_err(|e| e.to_string())?;
    Ok(URL_SAFE_NO_PAD.encode(b))
}

pub fn form(pairs: &[(&str, &str)]) -> String {
    url::form_urlencoded::Serializer::new(String::new()).extend_pairs(pairs).finish()
}

impl Session {
    pub fn resume(google: Google, refresh: String) -> Self {
        Self { google, refresh, access: String::new(), expires: Instant::now() }
    }

    fn request<'a>(google: &'a Google, mut pairs: Vec<(&'a str, &'a str)>) -> Result<serde_json::Value, Fail> {
        pairs.push(("client_id", &google.client_id));
        if !google.client_secret.is_empty() {
            pairs.push(("client_secret", &google.client_secret));
        }
        let body = form(&pairs);
        let r = http::send(http::Req {
            method: "POST",
            body: Some(("application/x-www-form-urlencoded", body.as_bytes())),
            ..http::Req::get(&google.token)
        })?;
        let j = r.json();
        if j["access_token"].is_string() {
            return Ok(j);
        }
        if j["error"] == "invalid_grant" {
            return Err(Fail::SignedOut);
        }
        // Chỉ nêu mã lỗi, không in nội dung trả lời (có thể chứa mã bí mật).
        Err(Fail::Msg(format!("Google từ chối ({}): {}", r.status, j["error"].as_str().unwrap_or("không rõ"))))
    }

    fn keep(&mut self, j: &serde_json::Value) {
        self.access = j["access_token"].as_str().unwrap_or("").into();
        self.expires = Instant::now() + Duration::from_secs(j["expires_in"].as_u64().unwrap_or(3600).saturating_sub(120));
        if let Some(r) = j["refresh_token"].as_str() {
            self.refresh = r.into();
        }
    }

    pub fn access(&mut self) -> Result<String, Fail> {
        if self.access.is_empty() || Instant::now() >= self.expires {
            let refresh = self.refresh.clone();
            let j = Self::request(&self.google, vec![("grant_type", "refresh_token"), ("refresh_token", &refresh)])?;
            self.keep(&j);
        }
        Ok(self.access.clone())
    }

    /// Mở trang đăng nhập bằng `open`, chờ tối đa `wait` rồi đổi mã lấy phiên.
    pub fn sign_in(google: Google, open: impl FnOnce(&str), wait: Duration) -> Result<(Self, Account), Fail> {
        let io = |e: std::io::Error| Fail::Msg(format!("Không mở được cổng đăng nhập: {e}"));
        let server = TcpListener::bind("127.0.0.1:0").map_err(io)?;
        server.set_nonblocking(true).map_err(io)?;
        let redirect = format!("http://127.0.0.1:{}", server.local_addr().map_err(io)?.port());
        let (verifier, state) = (random(48)?, random(18)?);
        let challenge = URL_SAFE_NO_PAD.encode(Sha256::digest(&verifier));
        open(&format!("{}?{}", google.auth, form(&[
            ("client_id", &google.client_id), ("redirect_uri", &redirect), ("response_type", "code"),
            ("scope", SCOPES), ("code_challenge", &challenge), ("code_challenge_method", "S256"),
            ("state", &state), ("access_type", "offline"), ("prompt", "consent select_account"),
        ])));
        let code = Self::wait_code(&server, &state, Instant::now() + wait)?;
        let j = Self::request(&google, vec![
            ("grant_type", "authorization_code"), ("code", &code), ("redirect_uri", &redirect), ("code_verifier", &verifier),
        ])?;
        let mut s = Self::resume(google, String::new());
        s.keep(&j);
        if s.refresh.is_empty() {
            return Err(Fail::Msg("Google không cấp phiên lâu dài, hãy thử lại".into()));
        }
        if !j["scope"].as_str().unwrap_or("drive.appdata").contains("drive.appdata") {
            return Err(Fail::Msg("Bạn chưa đánh dấu cho phép Kii lưu dữ liệu trong Google Drive. Hãy đăng nhập lại và chọn ô đó".into()));
        }
        let u = http::send(http::Req { token: Some(&s.access), ..http::Req::get(&s.google.userinfo) })?.json();
        let email = u["email"].as_str().unwrap_or("").to_string();
        if email.is_empty() {
            return Err(Fail::Msg("Không đọc được địa chỉ email của tài khoản".into()));
        }
        let name = u["name"].as_str().unwrap_or(&email).to_string();
        Ok((s, Account { email, name, picture: u["picture"].as_str().unwrap_or("").into() }))
    }

    fn wait_code(server: &TcpListener, state: &str, until: Instant) -> Result<String, Fail> {
        while Instant::now() < until {
            let Ok((c, _)) = server.accept() else {
                std::thread::sleep(Duration::from_millis(100));
                continue;
            };
            let _ = c.set_nonblocking(false);
            let _ = c.set_read_timeout(Some(Duration::from_secs(3)));
            let mut line = String::new();
            let mut r = BufReader::new(&c);
            if r.read_line(&mut line).is_err() {
                continue;
            }
            // Đọc nốt phần đầu để trình duyệt không báo ngắt kết nối.
            let mut h = String::new();
            while r.read_line(&mut h).is_ok_and(|n| n > 2) && h.len() < 32_768 {}
            let path = line.split(' ').nth(1).unwrap_or("/");
            let q: HashMap<String, String> = url::Url::parse(&format!("http://x{path}"))
                .map(|u| u.query_pairs().into_owned().collect()).unwrap_or_default();
            // Chỉ nhận phản hồi mang đúng mã `state`; trang lạ gọi vào cổng này bị bỏ qua.
            let ours = q.get("state").is_some_and(|s| s == state);
            let (title, note) = match (ours, q.contains_key("code")) {
                (true, true) => ("Đăng nhập Kii thành công", "Bạn có thể đóng trang này và quay lại Kii."),
                (true, false) => ("Chưa đăng nhập", "Bạn có thể đóng trang này."),
                _ => ("Không tìm thấy", ""),
            };
            let body = format!("<!doctype html><meta charset=utf-8><title>Kii</title><body style=\"font:16px Segoe UI;text-align:center;padding-top:20vh\"><h2>{title}</h2><p>{note}");
            let _ = write!(&c, "HTTP/1.1 {}\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                if ours { "200 OK" } else { "404 Not Found" }, body.len());
            if ours {
                return q.get("code").cloned().ok_or_else(|| Fail::Msg("Bạn đã hủy đăng nhập".into()));
            }
        }
        Err(Fail::Msg("Hết thời gian chờ đăng nhập".into()))
    }
}

fn file() -> std::path::PathBuf {
    store::dir().join("auth.bin")
}
pub fn save(refresh: &str) -> Result<(), String> {
    let b = protect(refresh.as_bytes(), true).ok_or("Windows không mã hóa được phiên đăng nhập")?;
    let _ = fs::create_dir_all(store::dir());
    fs::write(file(), b).map_err(|e| e.to_string())
}
pub fn load() -> Option<String> {
    String::from_utf8(protect(&fs::read(file()).ok()?, false)?).ok()
}
pub fn forget() {
    let _ = fs::remove_file(file());
}

#[cfg(windows)]
fn protect(data: &[u8], encrypt: bool) -> Option<Vec<u8>> {
    use windows::{core::PCWSTR, Win32::{Foundation::{LocalFree, HLOCAL}, Security::Cryptography::*}};
    let input = CRYPT_INTEGER_BLOB { cbData: data.len() as u32, pbData: data.as_ptr() as *mut u8 };
    let mut out = CRYPT_INTEGER_BLOB::default();
    unsafe {
        if encrypt {
            CryptProtectData(&input, PCWSTR::null(), None, None, None, CRYPTPROTECT_UI_FORBIDDEN, &mut out).ok()?;
        } else {
            CryptUnprotectData(&input, None, None, None, None, CRYPTPROTECT_UI_FORBIDDEN, &mut out).ok()?;
        }
        let v = std::slice::from_raw_parts(out.pbData, out.cbData as usize).to_vec();
        LocalFree(Some(HLOCAL(out.pbData as *mut _)));
        Some(v)
    }
}
#[cfg(not(windows))]
fn protect(_: &[u8], _: bool) -> Option<Vec<u8>> {
    None // không bao giờ lưu mã đăng nhập dạng chữ thường
}

#[cfg(test)]
mod tests {
    use super::*;
    /// Chạy trên máy build (`--ignored`): gọi Google thật. Phiên giả phải bị trả "invalid_grant";
    /// "invalid_client" nghĩa là mã ứng dụng trong bản build sai.
    #[test]
    #[ignore]
    fn real_google_accepts_this_build() {
        let g = Google::real().expect("bản build chưa có mã đăng nhập Google");
        let files = http::send(http::Req::get(&g.drive)).expect("không kết nối được Google Drive");
        assert!(matches!(files.status, 401 | 403), "Drive trả {}", files.status);
        assert_eq!(Session::resume(g, "phien-gia".into()).access(), Err(Fail::SignedOut));
    }
}
