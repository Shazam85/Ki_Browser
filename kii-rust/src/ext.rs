//! Tải và giải nén tiện ích Chrome / Edge (.crx). Việc nạp vào WebView2 nằm ở `app`.
use crate::http;
use serde::Serialize;
use serde_json::Value;
use std::{fs, io::{Cursor, Read as _}, path::{Path, PathBuf}};

#[derive(Clone, Serialize, Debug, Default)]
pub struct Info {
    pub id: String,
    pub name: String,
    pub version: String,
    pub enabled: bool,
    /// Trang bật lên / trang cài đặt của tiện ích (đường dẫn trong gói).
    pub popup: String,
    pub options: String,
    /// Diễn giải quyền, để hỏi trước khi cài.
    pub access: Vec<String>,
}

pub fn dir() -> PathBuf {
    crate::store::dir().join("Extensions")
}

pub fn valid_id(s: &str) -> bool {
    s.len() == 32 && s.bytes().all(|b| (b'a'..=b'p').contains(&b))
}

/// Mã tiện ích trong link Chrome Web Store / Edge Add-ons, hoặc chính mã đó.
pub fn parse(link: &str) -> Option<(String, bool)> {
    let id = link.trim().split(['/', '?', '#', '=', '&']).find(|s| valid_id(s))?;
    Some((id.into(), link.contains("microsoftedge.microsoft.com")))
}

pub fn download(link: &str) -> Result<Info, String> {
    let (id, edge) = parse(link).ok_or("Không nhận ra tiện ích. Hãy dán link từ Chrome Web Store hoặc Edge Add-ons")?;
    let u = if edge {
        format!("https://edge.microsoft.com/extensionwebstorebase/v1/crx?response=redirect&x=id%3D{id}%26installsource%3Dondemand%26uc")
    } else {
        format!("https://clients2.google.com/service/update2/crx?response=redirect&prodversion=131.0&acceptformat=crx2,crx3&x=id%3D{id}%26uc")
    };
    let r = http::send(http::Req { limit: 120 << 20, ..http::Req::get(&u) })?;
    if r.status != 200 || r.body.is_empty() {
        return Err(format!("Cửa hàng không cho tải tiện ích này (mã {})", r.status));
    }
    let to = dir().join(&id);
    unpack(&r.body, &to)?;
    info(&to, &id)
}

/// Bỏ phần đầu CRX2/CRX3, trả về phần zip.
fn zip_part(b: &[u8]) -> Option<&[u8]> {
    if b.starts_with(b"PK") {
        return Some(b);
    }
    let n = |i: usize| Some(u32::from_le_bytes(b.get(i..i + 4)?.try_into().ok()?) as usize);
    if !b.starts_with(b"Cr24") {
        return None;
    }
    let at = match n(4)? {
        3 => 12usize.checked_add(n(8)?)?,
        2 => 16usize.checked_add(n(8)?)?.checked_add(n(12)?)?,
        _ => return None,
    };
    b.get(at..)
}

pub fn unpack(crx: &[u8], to: &Path) -> Result<(), String> {
    let bad = |_| "Gói tiện ích bị hỏng".to_string();
    let io = |e: std::io::Error| format!("Không ghi được tiện ích: {e}");
    let mut z = zip::ZipArchive::new(Cursor::new(zip_part(crx).ok_or("File tải về không phải gói tiện ích")?)).map_err(|_| bad(()))?;
    let tmp = to.with_extension("tmp");
    let _ = fs::remove_dir_all(&tmp);
    let mut total = 0u64;
    for i in 0..z.len() {
        let f = z.by_index(i).map_err(|_| bad(()))?;
        // `enclosed_name` chặn đường dẫn thoát ra ngoài thư mục ("..\\..\\x.exe").
        let name = f.enclosed_name().ok_or("Gói tiện ích chứa đường dẫn nguy hiểm")?;
        let top = name.components().next().map(|c| c.as_os_str().to_string_lossy().into_owned()).unwrap_or_default();
        if top.starts_with('_') && top != "_locales" {
            continue; // _metadata: WebView2 từ chối nạp nếu còn
        }
        let path = tmp.join(&name);
        if f.is_dir() {
            fs::create_dir_all(&path).map_err(io)?;
            continue;
        }
        if let Some(p) = path.parent() {
            fs::create_dir_all(p).map_err(io)?;
        }
        total += std::io::copy(&mut f.take(400 << 20), &mut fs::File::create(&path).map_err(io)?).map_err(io)?;
        if total > 400 << 20 {
            let _ = fs::remove_dir_all(&tmp);
            return Err("Gói tiện ích quá lớn".into());
        }
    }
    if !tmp.join("manifest.json").is_file() {
        let _ = fs::remove_dir_all(&tmp);
        return Err("Gói tiện ích thiếu manifest.json".into());
    }
    // Phần mềm diệt virus có thể đang giữ file vừa ghi -> thử lại trong khoảng 5 giây.
    for i in 0.. {
        let _ = fs::remove_dir_all(to);
        match fs::rename(&tmp, to) {
            Err(_) if i < 25 => std::thread::sleep(std::time::Duration::from_millis(200)),
            r => return r.map_err(io),
        }
    }
    unreachable!()
}

fn json(p: &Path) -> Option<Value> {
    serde_json::from_str(fs::read_to_string(p).ok()?.trim_start_matches('\u{feff}')).ok()
}

pub fn info(folder: &Path, id: &str) -> Result<Info, String> {
    let m = json(&folder.join("manifest.json")).ok_or("Không đọc được manifest.json của tiện ích")?;
    let s = |v: &Value| v.as_str().unwrap_or("").to_string();
    let mut name = s(&m["name"]);
    if let Some(k) = name.strip_prefix("__MSG_").and_then(|n| n.strip_suffix("__")) {
        let langs = ["vi".to_string(), s(&m["default_locale"]), "en".into()];
        name = langs.iter().filter(|l| !l.is_empty()).find_map(|l| {
            let v = json(&folder.join("_locales").join(l).join("messages.json"))?;
            v.as_object()?.iter().find(|(x, _)| x.eq_ignore_ascii_case(k))?.1["message"].as_str().map(Into::into)
        }).unwrap_or_else(|| id.to_string());
    }
    let action = ["action", "browser_action", "page_action"].iter().map(|k| &m[k]).find(|v| v.is_object()).unwrap_or(&Value::Null);
    let opt = if m["options_ui"]["page"].is_string() { &m["options_ui"]["page"] } else { &m["options_page"] };
    Ok(Info { id: id.into(), name, version: s(&m["version"]), enabled: true, popup: s(&action["default_popup"]), options: s(opt), access: access(&m) })
}

fn access(m: &Value) -> Vec<String> {
    let list = |v: &Value| v.as_array().into_iter().flatten().filter_map(|x| x.as_str().map(String::from)).collect::<Vec<_>>();
    let mut hosts = list(&m["host_permissions"]);
    for c in m["content_scripts"].as_array().into_iter().flatten() {
        hosts.extend(list(&c["matches"]));
    }
    let perms = list(&m["permissions"]);
    hosts.extend(perms.iter().filter(|p| p.contains("://") || *p == "<all_urls>").cloned());
    let mut out = vec![];
    if hosts.iter().any(|h| h == "<all_urls>" || h.contains("://*/")) {
        out.push("Đọc và thay đổi dữ liệu trên MỌI trang web".to_string());
    } else if !hosts.is_empty() {
        let mut h: Vec<String> = hosts.iter().filter_map(|h| Some(h.split("://").nth(1)?.split('/').next()?.trim_start_matches("*.").to_string())).collect();
        h.sort();
        h.dedup();
        out.push(format!("Đọc và thay đổi dữ liệu trên: {}", h.join(", ")));
    }
    for (k, t) in [
        ("cookies", "Đọc cookie (phiên đăng nhập)"), ("history", "Đọc lịch sử duyệt web"), ("tabs", "Xem các tab đang mở"), ("clipboardRead", "Đọc bộ nhớ tạm"),
        ("nativeMessaging", "Liên lạc với phần mềm khác trên máy"), ("downloads", "Quản lý tải xuống"), ("proxy", "Đổi đường truyền mạng (proxy)"), ("webRequest", "Theo dõi các yêu cầu mạng"),
    ] {
        if perms.iter().any(|p| p == k) {
            out.push(t.into());
        }
    }
    out
}

/// Địa chỉ trang trong gói tiện ích; None nếu đường dẫn lạ.
pub fn page(id: &str, path: &str) -> Option<String> {
    let ok = valid_id(id) && !path.is_empty() && !path.contains("..") && !path.contains("://");
    ok.then(|| format!("chrome-extension://{id}/{}", path.trim_start_matches('/')))
}

pub fn forget(store_id: &str) {
    if valid_id(store_id) {
        let _ = fs::remove_dir_all(dir().join(store_id));
    }
}


#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    const ID: &str = "eimadpbcbfnmbkopoojfekhnkhdbieeh";
    fn crx(files: &[(&str, &str)]) -> Vec<u8> {
        let mut z = zip::ZipWriter::new(Cursor::new(vec![]));
        for (n, t) in files {
            z.start_file(*n, zip::write::SimpleFileOptions::default()).unwrap();
            z.write_all(t.as_bytes()).unwrap();
        }
        let mut v = b"Cr24\x03\0\0\0\x05\0\0\0HEADE".to_vec();
        v.extend(z.finish().unwrap().into_inner());
        v
    }
    #[test]
    fn links() {
        assert_eq!(parse(&format!("https://chromewebstore.google.com/detail/dark-reader/{ID}?hl=vi")), Some((ID.into(), false)));
        assert!(parse(&format!("https://microsoftedge.microsoft.com/addons/detail/x/{ID}")).unwrap().1);
        assert!(parse("https://google.com").is_none());
    }
    #[test]
    fn unpack_and_describe() {
        let d = std::env::temp_dir().join(format!("kii-ext-{}", std::process::id())).join(ID);
        let m = r#"{"name":"__MSG_Ten__","default_locale":"en","version":"1.2","permissions":["cookies"],"host_permissions":["*://*/*"],"action":{"default_popup":"p.html"}}"#;
        unpack(&crx(&[("manifest.json", m), ("_metadata/x", "1"), ("_locales/en/messages.json", r#"{"ten":{"message":"Thử"}}"#)]), &d).unwrap();
        assert!(!d.join("_metadata").exists());
        let i = info(&d, ID).unwrap();
        assert_eq!((i.name.as_str(), i.version.as_str(), i.access.len()), ("Thử", "1.2", 2));
        assert_eq!(page(ID, &i.popup).unwrap(), format!("chrome-extension://{ID}/p.html"));
        assert!(page(ID, "../x").is_none());
        // Gói xấu không thoát ra ngoài và không phá bản đang dùng.
        assert!(unpack(&crx(&[("manifest.json", "{}"), ("../../thoat.txt", "x")]), &d).is_err());
        assert!(unpack(b"Cr24\x03\0\0\0\xff\xff\xff\xff", &d).is_err());
        assert!(d.join("manifest.json").is_file());
        fs::remove_dir_all(d.parent().unwrap()).unwrap();
    }
}
