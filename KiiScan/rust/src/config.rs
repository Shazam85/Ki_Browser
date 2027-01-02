//! Cấu hình (data/config.json) — dùng chung định dạng với bản Python, giữ nguyên khóa lạ.
use serde_json::{json, Map, Value};
use std::fs;
use std::path::{Path, PathBuf};

pub const CONFIG_VERSION: i64 = 4;
const DEFAULTS: &str = include_str!("default_config.json");

pub const TPL_BAO_CAO: &str = include_str!("../../templates/mau_bao_cao.md");
pub const TPL_TOM_TAT: &str = include_str!("../../templates/mau_tom_tat.txt");

/// Thư mục chương trình (cạnh KiiScan.exe).
pub fn app_root() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|p| p.to_path_buf()))
        .unwrap_or_else(|| PathBuf::from("."))
}

pub fn data_dir() -> PathBuf {
    let d = std::env::var_os("KIISCAN_DATA")
        .or_else(|| std::env::var_os("KISCAN_DATA"))
        .map(PathBuf::from)
        .unwrap_or_else(|| app_root().join("data"));
    let _ = fs::create_dir_all(&d);
    d
}

pub fn data_path(rel: &str) -> PathBuf {
    let p = data_dir().join(rel);
    if let Some(parent) = p.parent() {
        let _ = fs::create_dir_all(parent);
    }
    p
}

/// Đường dẫn trong cấu hình: tương đối thì tính từ thư mục dữ liệu.
pub fn resolve(path: &str) -> PathBuf {
    if path.trim().is_empty() {
        return data_dir();
    }
    let p = PathBuf::from(path);
    if p.is_absolute() {
        p
    } else {
        data_dir().join(p)
    }
}

#[derive(Clone, Debug)]
pub struct Config(pub Value);

fn merge(defaults: &Value, current: &Value, key: &str) -> Value {
    match (defaults, current) {
        (Value::Object(d), Value::Object(c)) if key != "recurring" => {
            let mut out = d.clone();
            for (k, v) in c {
                let merged = match d.get(k) {
                    Some(dv) if dv.is_object() && v.is_object() => merge(dv, v, k),
                    _ => v.clone(),
                };
                out.insert(k.clone(), merged);
            }
            Value::Object(out)
        }
        _ => current.clone(),
    }
}

impl Config {
    pub fn defaults() -> Config {
        Config(serde_json::from_str(DEFAULTS).expect("default_config.json hợp lệ"))
    }

    pub fn file() -> PathBuf {
        data_path("config.json")
    }

    pub fn load() -> Config {
        let path = Self::file();
        let mut current = Value::Object(Map::new());
        if let Ok(text) = fs::read_to_string(&path) {
            match serde_json::from_str::<Value>(text.trim_start_matches('\u{feff}')) {
                Ok(v) if v.is_object() => current = v,
                _ => {
                    let _ = fs::copy(&path, path.with_extension("json.loi"));
                }
            }
        }
        let defaults = Self::defaults();
        let mut cfg = Config(merge(&defaults.0, &current, ""));
        ensure_templates();
        let old_ver = current.get("config_version").and_then(|v| v.as_i64()).unwrap_or(1);
        let is_new = current.as_object().map(|m| m.is_empty()).unwrap_or(true);
        if !is_new && old_ver < CONFIG_VERSION {
            cfg.migrate(old_ver, &current);
            let _ = cfg.save();
        }
        if !path.exists() {
            let _ = cfg.save();
        }
        cfg
    }

    fn migrate(&mut self, old_ver: i64, old: &Value) {
        if old_ver < 2 {
            self.set("include_ext", json!([]));
            self.set("scan_groups", json!(["word", "excel", "pdf", "image"]));
            let f = old.pointer("/report/formats");
            if f.is_none() || f == Some(&json!(["md", "html", "docx"])) {
                self.set("report.formats", json!(["xlsx", "docx", "pdf"]));
            }
        }
        if old_ver < 3 {
            let defaults = Self::defaults();
            let names: Vec<String> = self.arr("schedule.jobs").iter()
                .filter_map(|j| j.get("name").and_then(|n| n.as_str()).map(String::from)).collect();
            let mut jobs = self.arr("schedule.jobs");
            for j in defaults.arr("schedule.jobs") {
                let n = j.get("name").and_then(|n| n.as_str()).unwrap_or("");
                if !names.iter().any(|x| x == n) {
                    jobs.push(j.clone());
                }
            }
            self.set("schedule.jobs", Value::Array(jobs));
        }
        // mẫu báo cáo cũ thiếu các mục mới -> giữ bản cũ, chép mẫu mới
        let tpl = data_path("templates/mau_bao_cao.md");
        if let Ok(cur) = fs::read_to_string(&tpl) {
            if !cur.contains("hien_so_van_ban") {
                let _ = fs::write(data_path("templates/mau_bao_cao.v2.md"), cur);
                let _ = fs::write(&tpl, TPL_BAO_CAO);
            }
        }
        self.set("config_version", json!(CONFIG_VERSION));
    }

    pub fn save(&self) -> std::io::Result<()> {
        let path = Self::file();
        let tmp = path.with_extension("json.tmp");
        fs::write(&tmp, serde_json::to_string_pretty(&self.0).unwrap_or_default())?;
        fs::rename(&tmp, &path)
    }

    fn ptr(key: &str) -> String {
        format!("/{}", key.replace('.', "/"))
    }

    pub fn get(&self, key: &str) -> Option<&Value> {
        self.0.pointer(&Self::ptr(key))
    }

    pub fn s(&self, key: &str) -> String {
        match self.get(key) {
            Some(Value::String(s)) => s.clone(),
            Some(Value::Number(n)) => n.to_string(),
            _ => String::new(),
        }
    }

    pub fn s_or(&self, key: &str, def: &str) -> String {
        let v = self.s(key);
        if v.is_empty() { def.to_string() } else { v }
    }

    pub fn b(&self, key: &str) -> bool {
        match self.get(key) {
            Some(Value::Bool(b)) => *b,
            Some(Value::Number(n)) => n.as_f64().unwrap_or(0.0) != 0.0,
            _ => false,
        }
    }

    pub fn b_or(&self, key: &str, def: bool) -> bool {
        if self.get(key).is_some() { self.b(key) } else { def }
    }

    pub fn i(&self, key: &str, def: i64) -> i64 {
        match self.get(key) {
            Some(Value::Number(n)) => n.as_i64().or_else(|| n.as_f64().map(|f| f as i64)).unwrap_or(def),
            Some(Value::String(s)) => s.trim().parse().unwrap_or(def),
            _ => def,
        }
    }

    pub fn arr(&self, key: &str) -> Vec<Value> {
        self.get(key).and_then(|v| v.as_array()).cloned().unwrap_or_default()
    }

    pub fn strs(&self, key: &str) -> Vec<String> {
        self.arr(key).iter().filter_map(|v| v.as_str().map(String::from)).collect()
    }

    pub fn set(&mut self, key: &str, val: Value) {
        let parts: Vec<&str> = key.split('.').collect();
        let mut cur = &mut self.0;
        for p in &parts[..parts.len() - 1] {
            if !cur.get(*p).map(|v| v.is_object()).unwrap_or(false) {
                cur[*p] = json!({});
            }
            cur = cur.get_mut(*p).unwrap();
        }
        cur[parts[parts.len() - 1]] = val;
    }
}

pub fn ensure_templates() {
    for (name, body) in [("mau_bao_cao.md", TPL_BAO_CAO), ("mau_tom_tat.txt", TPL_TOM_TAT)] {
        let p = data_path(&format!("templates/{name}"));
        if !p.exists() {
            let _ = fs::write(&p, body);
        }
    }
}

pub fn read_template(name: &str, fallback: &str) -> String {
    let p = if Path::new(name).is_absolute() { PathBuf::from(name) } else { data_path(&format!("templates/{name}")) };
    fs::read_to_string(p).unwrap_or_else(|_| match name {
        "mau_bao_cao.md" => TPL_BAO_CAO.to_string(),
        "mau_tom_tat.txt" => TPL_TOM_TAT.to_string(),
        _ => fallback.to_string(),
    })
}
