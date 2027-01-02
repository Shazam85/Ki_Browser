//! Đồng bộ qua thư mục ẩn của ứng dụng trong Google Drive, CÙNG định dạng với Kii trên Android (`ki_sync.json`).
//!
//! Bản Rust chỉ sửa các mục nó hiểu; mọi mục khác trong file (Bộ sưu tập, địa chỉ, lịch sử, cài đặt của
//! bản khác…) được giữ nguyên.
//!
//! - máy này không có thay đổi: lấy nguyên bản trên mây, kể cả mục đã xóa ở máy khác;
//! - cả hai cùng đổi: danh sách cộng dồn, cài đặt giữ của máy này;
//! - lần đầu với một tài khoản: luôn cộng dồn.
use crate::{auth::{form, Fail, Session}, http, net, store::{now, Data, Page}};
use serde::Serialize;
use serde_json::{json, Map, Value};

const FILE: &str = "ki_sync.json";
const DAY: i64 = 86_400_000;

#[derive(Clone, Serialize, Debug, PartialEq)]
pub struct Received {
    pub url: String,
    pub title: String,
    pub from: String,
}

#[derive(Clone, Serialize, Debug)]
pub struct Device {
    pub id: String,
    pub name: String,
    pub time: i64,
    pub tabs: Vec<Page>,
}

pub struct Job {
    pub data: Data,
    pub tabs: Vec<Page>,
    pub device_name: String,
    /// Tab gửi tới máy khác, chưa ghi lên mây.
    pub outbox: Vec<Value>,
}

pub struct Done {
    pub data: Data,
    pub received: Vec<Received>,
    pub devices: Vec<Device>,
    /// Số mục đầu của `outbox` đã lên mây.
    pub sent: usize,
}

pub fn outgoing(to: &str, from: &str, p: &Page) -> Value {
    json!({ "id": crate::auth::random(9).unwrap_or_else(|_| now().to_string()), "to": to, "from": from, "u": p.url, "t": p.title, "d": now() })
}

// ------------------------------------------------------------------ Google Drive
fn fail(what: &str, r: &http::Reply) -> Fail {
    let why = r.json()["error"]["message"].as_str().unwrap_or("").to_string();
    Fail::Msg(format!("Google Drive không {what} được ({}) {why}", r.status))
}

fn find(s: &mut Session) -> Result<Option<String>, Fail> {
    let t = s.access()?;
    let u = format!("{}?{}", s.google.drive, form(&[("spaces", "appDataFolder"), ("q", &format!("name = '{FILE}'")), ("fields", "files(id)")]));
    let r = http::send(http::Req { token: Some(&t), ..http::Req::get(&u) })?;
    if r.status != 200 {
        return Err(fail("đọc", &r));
    }
    Ok(r.json()["files"][0]["id"].as_str().map(Into::into))
}

fn read(s: &mut Session, id: &str) -> Result<Value, Fail> {
    let t = s.access()?;
    let u = format!("{}/{id}?alt=media", s.google.drive);
    let r = http::send(http::Req { token: Some(&t), limit: 64 << 20, ..http::Req::get(&u) })?;
    if r.status != 200 {
        return Err(fail("đọc", &r));
    }
    if r.body.iter().all(u8::is_ascii_whitespace) {
        return Ok(Value::Null);
    }
    // File lạ hoặc hỏng: báo lỗi, KHÔNG ghi đè dữ liệu của các máy khác.
    serde_json::from_slice::<Map<String, Value>>(&r.body).map(Value::Object)
        .map_err(|_| Fail::Msg("File đồng bộ trên Google Drive không đọc được; Kii giữ nguyên, không ghi đè".into()))
}

fn write(s: &mut Session, id: Option<&str>, v: &Value) -> Result<(), Fail> {
    let t = s.access()?;
    let body = v.to_string();
    let r = match id {
        Some(id) => http::send(http::Req {
            method: "PATCH", token: Some(&t), body: Some(("application/json; charset=utf-8", body.as_bytes())),
            ..http::Req::get(&format!("{}/{id}?uploadType=media", s.google.upload))
        })?,
        None => {
            let b = format!("kii{}", crate::auth::random(12)?);
            let meta = json!({ "name": FILE, "parents": ["appDataFolder"] });
            let kind = "Content-Type: application/json; charset=UTF-8\r\n\r\n";
            let m = format!("--{b}\r\n{kind}{meta}\r\n--{b}\r\n{kind}{body}\r\n--{b}--");
            http::send(http::Req {
                method: "POST", token: Some(&t), body: Some((&format!("multipart/related; boundary={b}"), m.as_bytes())),
                ..http::Req::get(&format!("{}?uploadType=multipart&fields=id", s.google.upload))
            })?
        }
    };
    if r.status == 200 { Ok(()) } else { Err(fail("ghi", &r)) }
}

// ------------------------------------------------------------------ gộp dữ liệu
fn pages(v: &Value) -> Vec<Page> {
    v.as_array().into_iter().flatten().filter_map(|e| serde_json::from_value::<Page>(e.clone()).ok())
        .filter(|p| net::is_web(&p.url)).collect()
}
fn links(v: &Value) -> Vec<Page> {
    v.as_array().into_iter().flatten().filter_map(|e| {
        let url = e["u"].as_str().filter(|u| net::is_web(u))?;
        Some(Page { title: e["n"].as_str().unwrap_or(url).into(), url: url.into(), time: 0 })
    }).collect()
}

pub fn apply(d: &mut Data, r: &Value, merge: bool, keep_settings: bool) {
    let st = &r["settings"];
    if st.is_object() && !keep_settings {
        if let Some(e) = st["engine"].as_str().filter(|e| net::ENGINES.iter().any(|x| x.0 == *e)) {
            d.engine = e.into();
        }
        if let Some(t) = st["theme"].as_str().filter(|t| ["system", "light", "dark"].contains(t)) {
            d.theme = t.into();
        }
        for (k, to) in [("tracking", &mut d.block_ads), ("favbar", &mut d.favbar), ("news", &mut d.news)] {
            *to = st[k].as_bool().unwrap_or(*to);
        }
        d.sleep_min = st["sleep"].as_u64().unwrap_or(d.sleep_min);
        if let Some(b) = st["bgmode"].as_str() {
            d.background = b != "none";
        }
    }
    for (key, to, from) in [("bookmarks", &mut d.favorites, pages(&r["bookmarks"])), ("quickLinks", &mut d.links, links(&r["quickLinks"]))] {
        if r[key].is_array() {
            if merge {
                Data::merge(to, from);
            } else {
                *to = from;
            }
        }
    }
}

/// Ghi phần của bản Rust đè lên bản trên mây, giữ nguyên mọi mục khác.
pub fn overlay(base: &Value, d: &Data) -> Value {
    let mut out = base.as_object().cloned().unwrap_or_default();
    let mut st = base["settings"].as_object().cloned().unwrap_or_default();
    let bg = match (d.background, base["settings"]["bgmode"].as_str()) {
        (false, _) => "none",
        (true, Some("custom")) => "custom",
        _ => "bing",
    };
    for (k, v) in [
        ("engine", json!(d.engine)), ("theme", json!(d.theme)), ("tracking", json!(d.block_ads)), ("favbar", json!(d.favbar)),
        ("news", json!(d.news)), ("sleep", json!(d.sleep_min)), ("bgmode", json!(bg)),
    ] {
        st.insert(k.into(), v);
    }
    // Mục không phải trang web (bản Rust không hiện) vẫn được giữ trên mây.
    let other = |k: &str| base[k].as_array().cloned().unwrap_or_default().into_iter()
        .filter(|e| !e["u"].as_str().is_some_and(net::is_web)).collect::<Vec<_>>();
    let fav: Vec<Value> = d.favorites.iter().map(|p| json!(p)).chain(other("bookmarks")).collect();
    let ql: Vec<Value> = d.links.iter().map(|p| json!({ "n": p.title, "u": p.url })).chain(other("quickLinks")).collect();
    for (k, v) in [("version", json!(1)), ("device", json!("windows")), ("settings", Value::Object(st)), ("bookmarks", json!(fav)), ("quickLinks", json!(ql))] {
        out.insert(k.into(), v);
    }
    Value::Object(out)
}

pub fn run(s: &mut Session, job: Job) -> Result<Done, Fail> {
    let Job { mut data, tabs, device_name, outbox } = job;
    let account = data.sync.account.clone().ok_or(Fail::SignedOut)?.email;
    let first = data.sync.seen_account != account;
    let dirty = data.sync.dirty || first;
    let me = data.sync.device_id.clone();
    let id = find(s)?;
    let remote = match &id {
        Some(i) => read(s, i)?,
        None => Value::Null,
    };
    let stamp = remote["updatedAt"].as_str().unwrap_or("").to_string();
    let known = !first && stamp == data.sync.seen;

    // Tab gửi giữa các máy: nhận phần của mình, dọn mục quá 7 ngày, thêm phần mới gửi.
    let (mut received, mut sent, mut changed) = (vec![], vec![], !outbox.is_empty());
    for e in remote["sent"].as_array().into_iter().flatten() {
        if e["d"].as_i64().unwrap_or(0) < now() - 7 * DAY {
            changed = true;
        } else if e["to"] == me.as_str() {
            changed = true;
            let (k, u) = (e["id"].as_str().unwrap_or(""), e["u"].as_str().unwrap_or(""));
            if (u.starts_with("https://") || u.starts_with("http://")) && !data.sync.sent_seen.iter().any(|x| x == k) {
                data.sync.sent_seen.push(k.into());
                received.push(Received { url: u.into(), title: e["t"].as_str().unwrap_or(u).into(), from: e["from"].as_str().unwrap_or("thiết bị khác").into() });
            }
        } else {
            sent.push(e.clone());
        }
    }
    let extra = data.sync.sent_seen.len().saturating_sub(200);
    data.sync.sent_seen.drain(..extra);
    let n = outbox.len();
    sent.extend(outbox);

    let mut devices: Map<String, Value> = remote["devices"].as_object().cloned().unwrap_or_default();
    devices.retain(|k, v| *k != me && v["t"].as_i64().unwrap_or(0) > now() - 30 * DAY);
    let list = devices.iter().map(|(k, v)| Device {
        id: k.clone(), name: v["n"].as_str().unwrap_or(k).into(), time: v["t"].as_i64().unwrap_or(0), tabs: pages(&v["tabs"]),
    }).collect();

    if !remote.is_null() && !known {
        apply(&mut data, &remote, dirty, dirty && !first);
    }
    let mine: Vec<Value> = tabs.iter().filter(|t| t.url.starts_with("http")).map(|t| json!({ "t": t.title, "u": t.url })).collect();
    let mine_key = Value::from(mine.clone()).to_string();
    data.sync.seen = stamp;
    if dirty || remote.is_null() || changed || mine_key != data.sync.tabs_sent {
        let mut out = overlay(&remote, &data);
        devices.insert(me, json!({ "n": device_name, "t": now(), "tabs": mine }));
        let new = format!("{}-{}", now(), crate::auth::random(4)?);
        out["sent"] = json!(sent);
        out["devices"] = Value::Object(devices);
        out["updatedAt"] = json!(new);
        write(s, id.as_deref(), &out)?;
        data.sync.seen = new;
        data.sync.tabs_sent = mine_key;
    }
    data.sync.seen_account = account;
    data.sync.dirty = false;
    data.sync.last = now();
    Ok(Done { data, received, devices: list, sent: n })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{auth::Google, store::Account};
    use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine};
    use sha2::{Digest, Sha256};
    use std::{collections::HashMap, io::{BufRead, BufReader, Read, Write}, net::{TcpListener, TcpStream}, sync::{Arc, Mutex}, thread, time::Duration};

    #[derive(Default)]
    struct Cloud { file: Option<String>, challenge: String, revoked: bool }

    /// Google giả: kiểm tra PKCE, mã truy cập, rồi lưu đúng một file.
    fn fake() -> (Google, Arc<Mutex<Cloud>>) {
        let l = TcpListener::bind("127.0.0.1:0").unwrap();
        let base = format!("http://{}", l.local_addr().unwrap());
        let c = Arc::new(Mutex::new(Cloud::default()));
        let c2 = c.clone();
        thread::spawn(move || for s in l.incoming().flatten() { serve(s, &c2) });
        let g = |p: &str| format!("{base}{p}");
        (Google { client_id: "id".into(), client_secret: "bi-mat".into(), auth: g("/auth"), token: g("/token"), userinfo: g("/me"), drive: g("/files"), upload: g("/upload") }, c)
    }
    fn serve(s: TcpStream, c: &Mutex<Cloud>) {
        let mut r = BufReader::new(&s);
        let mut line = String::new();
        r.read_line(&mut line).unwrap();
        let (mut len, mut bearer) = (0, String::new());
        loop {
            let mut h = String::new();
            r.read_line(&mut h).unwrap();
            if h.trim().is_empty() { break }
            let (k, v) = h.split_once(':').unwrap();
            match k.to_lowercase().as_str() { "content-length" => len = v.trim().parse().unwrap(), "authorization" => bearer = v.trim().into(), _ => {} }
        }
        let mut body = vec![0; len];
        r.read_exact(&mut body).unwrap();
        let body = String::from_utf8(body).unwrap();
        let mut w = line.split(' ');
        let (m, p) = (w.next().unwrap(), w.next().unwrap());
        let mut c = c.lock().unwrap();
        let (code, out) = if p == "/token" {
            let f: HashMap<String, String> = url::form_urlencoded::parse(body.as_bytes()).into_owned().collect();
            assert_eq!(f["client_secret"], "bi-mat");
            if c.revoked { (400, r#"{"error":"invalid_grant"}"#.into()) }
            else if f["grant_type"] == "authorization_code" {
                assert_eq!(URL_SAFE_NO_PAD.encode(Sha256::digest(&f["code_verifier"])), c.challenge);
                assert_eq!(f["code"], "ma-dang-nhap");
                (200, r#"{"access_token":"A","refresh_token":"R","expires_in":3600}"#.into())
            } else { assert_eq!(f["refresh_token"], "R"); (200, r#"{"access_token":"A","expires_in":3600}"#.into()) }
        } else if bearer != "Bearer A" { (401, "{}".into()) }
        else if p == "/me" { (200, r#"{"email":"a@b.vn","name":"Người Thử"}"#.into()) }
        else if m == "GET" && p.starts_with("/files?") { (200, if c.file.is_some() { r#"{"files":[{"id":"F"}]}"#.into() } else { r#"{"files":[]}"#.into() }) }
        else if m == "GET" { assert!(p.starts_with("/files/F")); (200, c.file.clone().unwrap()) }
        else if m == "PATCH" { c.file = Some(body); (200, "{}".into()) }
        else {
            let part = body.split("\r\n\r\n").nth(2).unwrap();
            c.file = Some(part[..part.rfind("\r\n--").unwrap()].into());
            (200, r#"{"id":"F"}"#.into())
        };
        let _ = write!(&s, "HTTP/1.1 {code} X\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{out}", out.len());
    }

    fn visit(u: &str) -> String {
        http::send(http::Req::get(u)).unwrap().text()
    }
    fn login(g: &Google, c: &Arc<Mutex<Cloud>>) -> (Session, Account) {
        let c = c.clone();
        Session::sign_in(g.clone(), move |u| {
            let u = url::Url::parse(u).unwrap();
            let q: HashMap<String, String> = u.query_pairs().into_owned().collect();
            assert!(q["scope"].contains("drive.appdata"));
            c.lock().unwrap().challenge = q["code_challenge"].clone();
            thread::spawn(move || {
                // Trang lạ đoán cổng: bị bỏ qua.
                assert!(visit(&format!("{}/?code=gia&state=sai", q["redirect_uri"])).contains("Không tìm thấy"));
                assert!(visit(&format!("{}/?{}", q["redirect_uri"], form(&[("state", &q["state"]), ("code", "ma-dang-nhap")]))).contains("thành công"));
            });
        }, Duration::from_secs(20)).unwrap_or_else(|e| panic!("{e:?}"))
    }
    fn p(t: &str, u: &str) -> Page { Page { title: t.into(), url: u.into(), time: 1 } }
    fn device(id: &str, a: &Account) -> Data {
        let mut d = Data { links: vec![], ..Data::default() };
        d.sync.account = Some(a.clone());
        d.sync.device_id = id.into();
        d
    }
    fn go(s: &mut Session, d: &Data, outbox: Vec<Value>) -> Done {
        run(s, Job { data: d.clone(), tabs: vec![p("Tab", "https://tab.vn")], device_name: format!("Máy {}", d.sync.device_id), outbox }).unwrap_or_else(|e| panic!("{e:?}"))
    }
    fn urls(d: &Data) -> Vec<&str> { d.favorites.iter().map(|p| p.url.as_str()).collect() }

    #[test]
    fn two_machines_and_android() {
        let (g, c) = fake();
        let (mut s, acc) = login(&g, &c);
        assert_eq!((acc.email.as_str(), acc.name.as_str(), s.refresh.as_str()), ("a@b.vn", "Người Thử", "R"));
        // Điện thoại Android đã đồng bộ trước, có các mục bản Rust không hiểu.
        c.lock().unwrap().file = Some(json!({
            "version": 1, "updatedAt": "2026-12-30T00:00:00Z",
            "settings": { "engine": "coccoc", "sidebar": false, "theme": "dark", "sleep": 15, "bgmode": "custom" },
            "bookmarks": [{"t":"Điện thoại","u":"https://dt.vn","d":9},{"t":"lạ","u":"about:x","d":9}],
            "quickLinks": [{"n":"Q","u":"https://q.vn"}],
            "collections": {"Công việc": [{"t":"C","u":"https://c.vn","d":1}]}, "addresses": [{"id":"z"}],
            "devices": {"dt": {"n":"Android","t": now(), "tabs":[{"t":"M","u":"https://m.vn"}]}},
            "sent": [{"id":"1","to":"A","from":"Android","u":"https://gui.vn","t":"Gửi","d": now()},{"id":"2","to":"A","u":"javascript:x","d": now()}]
        }).to_string());
        // Máy A, lần đầu: cộng dồn, nhận cài đặt, nhận tab gửi tới.
        let mut a = device("A", &acc);
        a.favorites = vec![p("PC", "https://pc.vn")];
        let r = go(&mut s, &a, vec![]);
        a = r.data;
        assert_eq!(urls(&a), ["https://pc.vn", "https://dt.vn"]);
        assert_eq!((a.engine.as_str(), a.theme.as_str(), a.sleep_min, a.links.len()), ("coccoc", "dark", 15, 1));
        assert_eq!(r.received, [Received { url: "https://gui.vn".into(), title: "Gửi".into(), from: "Android".into() }]);
        assert_eq!((r.devices.len(), r.devices[0].tabs[0].url.as_str()), (1, "https://m.vn"));
        let f: Value = serde_json::from_str(c.lock().unwrap().file.as_ref().unwrap()).unwrap();
        assert_eq!(f["collections"]["Công việc"][0]["u"], "https://c.vn");
        assert_eq!(f["addresses"][0]["id"], "z");
        assert_eq!((&f["settings"]["sidebar"], &f["settings"]["bgmode"]), (&json!(false), &json!("custom")));
        assert_eq!(f["bookmarks"].as_array().unwrap().len(), 3);
        assert_eq!(f["sent"], json!([]));
        assert!(f["devices"]["A"]["tabs"][0]["u"] == "https://tab.vn" && f["devices"]["dt"].is_object());
        // Không đổi gì -> không ghi lại.
        let before = c.lock().unwrap().file.clone();
        a = go(&mut s, &a, vec![]).data;
        assert_eq!(c.lock().unwrap().file, before);
        // Máy B nhận; A xóa một mục và gửi tab cho B; B thấy mục bị xóa và nhận tab.
        let mut b = go(&mut s, &device("B", &acc), vec![]).data;
        assert_eq!(b.favorites.len(), 2);
        a = go(&mut s, &a, vec![]).data;
        a.favorites.remove(0);
        a.sync.dirty = true;
        let r = go(&mut s, &a, vec![outgoing("B", "Máy A", &p("X", "https://x.vn"))]);
        assert_eq!(r.sent, 1);
        let r = go(&mut s, &b, vec![]);
        b = r.data;
        assert_eq!(urls(&b), ["https://dt.vn"]);
        assert_eq!(r.received[0].from, "Máy A");
        assert!(go(&mut s, &b, vec![]).received.is_empty());
        // Cả hai cùng đổi -> cộng dồn, cài đặt giữ của máy đang đẩy.
        a = r_data(go(&mut s, &a, vec![]));
        b = r_data(go(&mut s, &b, vec![]));
        a = r_data(go(&mut s, &a, vec![]));
        a.favorites.push(p("A", "https://moi-a.vn")); a.sync.dirty = true;
        b.favorites.push(p("B", "https://moi-b.vn")); b.engine = "bing".into(); b.sync.dirty = true;
        go(&mut s, &a, vec![]);
        b = r_data(go(&mut s, &b, vec![]));
        assert_eq!((b.favorites.len(), b.engine.as_str()), (3, "bing"));
    }
    fn r_data(d: Done) -> Data { d.data }

    #[test]
    fn never_overwrites_unreadable_file_and_detects_revoked_login() {
        let (g, c) = fake();
        let (mut s, acc) = login(&g, &c);
        c.lock().unwrap().file = Some("<html>hỏng".into());
        let job = |d: &Data| Job { data: d.clone(), tabs: vec![], device_name: "m".into(), outbox: vec![] };
        let d = device("A", &acc);
        assert!(matches!(run(&mut s, job(&d)), Err(Fail::Msg(_))));
        assert_eq!(c.lock().unwrap().file.as_deref(), Some("<html>hỏng"));
        c.lock().unwrap().revoked = true;
        assert_eq!(run(&mut Session::resume(g, "R".into()), job(&d)).err(), Some(Fail::SignedOut));
    }
}
