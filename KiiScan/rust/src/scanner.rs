//! Quét thư mục / ổ đĩa: nhận diện file mới, đã sửa, đã xóa (cùng quy tắc với bản Python).
use crate::config::Config;
use crate::db::{normpath, root_prefix, Db};
use rusqlite::params;
use sha1::{Digest, Sha1};
use std::collections::HashSet;
use std::fs;
use std::io::Read;
use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};

pub const FILE_GROUPS: [(&str, &str, &[&str]); 4] = [
    ("word", "Word", &[".doc", ".docx", ".docm", ".dot", ".dotx", ".dotm"]),
    ("excel", "Excel", &[".xls", ".xlsx", ".xlsm", ".xlsb", ".xltx", ".xltm", ".csv"]),
    ("pdf", "PDF", &[".pdf"]),
    ("image", "Hình ảnh", &[".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".heif", ".svg", ".ico", ".jfif"]),
];

pub fn is_image(ext: &str) -> bool {
    FILE_GROUPS[3].2.contains(&ext)
}

/// Tập đuôi được quét; rỗng = mọi loại file.
pub fn allowed_extensions(cfg: &Config) -> HashSet<String> {
    let mut out = HashSet::new();
    if cfg.b("scan_all_types") {
        return out;
    }
    let groups = if cfg.get("scan_groups").is_some() { cfg.strs("scan_groups") } else { vec!["word".into(), "excel".into(), "pdf".into(), "image".into()] };
    for g in groups {
        if let Some((_, _, exts)) = FILE_GROUPS.iter().find(|x| x.0 == g) {
            out.extend(exts.iter().map(|s| s.to_string()));
        }
    }
    for e in cfg.strs("extra_ext").into_iter().chain(cfg.strs("include_ext")) {
        let e = e.trim().to_lowercase();
        if !e.is_empty() {
            out.insert(if e.starts_with('.') { e } else { format!(".{e}") });
        }
    }
    out
}

pub fn ext_of(name: &str) -> String {
    match name.rfind('.') {
        Some(i) if i > 0 => name[i..].to_lowercase(),
        _ => String::new(),
    }
}

#[derive(Default, Debug)]
pub struct ScanResult {
    pub scan_id: i64,
    pub total: usize,
    pub new: Vec<String>,
    pub modified: Vec<String>,
    pub deleted: Vec<String>,
    pub errors: Vec<String>,
    pub baseline_roots: Vec<String>,
    pub seconds: f64,
    pub cancelled: bool,
}

impl ScanResult {
    pub fn summary_text(&self) -> String {
        let mut s = format!(
            "Đã quét {} file trong {:.1} giây: {} mới, {} thay đổi, {} đã xóa",
            self.total, self.seconds, self.new.len(), self.modified.len(), self.deleted.len()
        );
        if !self.errors.is_empty() {
            s += &format!(", {} lỗi truy cập", self.errors.len());
        }
        if !self.baseline_roots.is_empty() {
            s += &format!(". Lần quét đầu (lập mốc) cho: {} — các lần quét sau sẽ phát hiện thay đổi", self.baseline_roots.join(", "));
        }
        if self.cancelled {
            s += " (ĐÃ DỪNG GIỮA CHỪNG)";
        }
        s
    }
}

fn hash_file(path: &Path, max_mb: i64) -> Option<String> {
    let meta = fs::metadata(path).ok()?;
    if meta.len() as i64 > max_mb * 1024 * 1024 {
        return None;
    }
    let mut f = fs::File::open(path).ok()?;
    let mut h = Sha1::new();
    let mut buf = vec![0u8; 1 << 16];
    loop {
        let n = f.read(&mut buf).ok()?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
    }
    Some(h.finalize().iter().map(|b| format!("{b:02x}")).collect())
}

fn secs(t: std::io::Result<std::time::SystemTime>) -> Option<f64> {
    t.ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).map(|d| d.as_secs_f64())
}

#[cfg(windows)]
fn hidden_attr(m: &fs::Metadata) -> bool {
    use std::os::windows::fs::MetadataExt;
    m.file_attributes() & (0x2 | 0x4) != 0 // HIDDEN | SYSTEM
}
#[cfg(not(windows))]
fn hidden_attr(_m: &fs::Metadata) -> bool {
    false
}

pub struct Scanner<'a> {
    cfg: &'a Config,
    db: &'a Db,
    exclude_dirs: HashSet<String>,
    include_ext: HashSet<String>,
    exclude_ext: HashSet<String>,
    exclude_prefix: Vec<String>,
    skip_hidden: bool,
    use_hash: bool,
    hash_max_mb: i64,
    error_dirs: HashSet<String>,
}

impl<'a> Scanner<'a> {
    pub fn new(cfg: &'a Config, db: &'a Db) -> Scanner<'a> {
        Scanner {
            cfg,
            db,
            exclude_dirs: cfg.strs("exclude_dirs").iter().map(|d| d.to_lowercase()).collect(),
            include_ext: allowed_extensions(cfg),
            exclude_ext: cfg.strs("exclude_ext").iter().map(|e| e.to_lowercase()).collect(),
            exclude_prefix: cfg.strs("exclude_prefix"),
            skip_hidden: cfg.b_or("skip_hidden", true),
            use_hash: cfg.b("use_hash"),
            hash_max_mb: cfg.i("hash_max_mb", 50),
            error_dirs: HashSet::new(),
        }
    }

    pub fn accept_file(&self, name: &str) -> bool {
        if self.exclude_prefix.iter().any(|p| !p.is_empty() && name.starts_with(p.as_str())) {
            return false;
        }
        let ext = ext_of(name);
        if self.exclude_ext.contains(&ext) {
            return false;
        }
        self.include_ext.is_empty() || self.include_ext.contains(&ext)
    }

    fn in_scope(&self, path: &str, root: &str) -> bool {
        let p = Path::new(path);
        if !self.accept_file(&p.file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default()) {
            return false;
        }
        let parent = p.parent().map(|x| x.to_string_lossy().to_string()).unwrap_or_default();
        let rel = parent.strip_prefix(&root_prefix(root)).unwrap_or("");
        !rel.split(std::path::MAIN_SEPARATOR).any(|part| {
            !part.is_empty() && (self.exclude_dirs.contains(&part.to_lowercase()) || (self.skip_hidden && part.starts_with('.')))
        })
    }

    pub fn scan(&mut self, folders: Option<Vec<String>>, progress: &dyn Fn(&str), stop: &AtomicBool, trigger: &str) -> ScanResult {
        let folders: Vec<String> = folders.unwrap_or_else(|| self.cfg.strs("folders")).iter().filter(|f| !f.trim().is_empty()).map(|f| normpath(f)).collect();
        let t0 = crate::timeutil::now_ts();
        let mut res = ScanResult::default();
        let _ = self.db.conn.execute("INSERT INTO scans(started, folders, trigger) VALUES(?,?,?)", params![t0, folders.join("|"), trigger]);
        res.scan_id = self.db.conn.last_insert_rowid();
        for root in &folders {
            if !Path::new(root).is_dir() {
                res.errors.push(format!("Không tìm thấy thư mục/ổ đĩa: {root}"));
                continue;
            }
            let baseline = !self.db.root_known(root);
            if baseline {
                res.baseline_roots.push(root.clone());
            }
            let _ = self.db.conn.execute_batch("BEGIN");
            let mut stack = vec![root.clone()];
            while let Some(dir) = stack.pop() {
                if stop.load(Ordering::Relaxed) {
                    break;
                }
                let rd = match fs::read_dir(&dir) {
                    Ok(r) => r,
                    Err(e) => {
                        res.errors.push(format!("{dir}: {e}"));
                        self.error_dirs.insert(root_prefix(&dir));
                        continue;
                    }
                };
                for entry in rd {
                    let entry = match entry {
                        Ok(e) => e,
                        Err(e) => {
                            res.errors.push(format!("{dir}: {e}"));
                            continue;
                        }
                    };
                    let name = entry.file_name().to_string_lossy().to_string();
                    let path = entry.path().to_string_lossy().to_string();
                    let ft = match entry.file_type() { Ok(t) => t, Err(_) => continue };
                    if ft.is_symlink() {
                        continue;
                    }
                    if ft.is_dir() {
                        if self.exclude_dirs.contains(&name.to_lowercase()) {
                            continue;
                        }
                        if self.skip_hidden {
                            if name.starts_with('.') {
                                continue;
                            }
                            if let Ok(m) = entry.metadata() {
                                if hidden_attr(&m) {
                                    continue;
                                }
                            }
                        }
                        stack.push(path);
                    } else if ft.is_file() {
                        if !self.accept_file(&name) {
                            continue;
                        }
                        let m = match entry.metadata() {
                            Ok(m) => m,
                            Err(e) => {
                                res.errors.push(format!("{path}: {e}"));
                                continue;
                            }
                        };
                        if self.skip_hidden && (name.starts_with('.') || hidden_attr(&m)) {
                            continue;
                        }
                        res.total += 1;
                        self.process(root, &path, &name, &m, res.scan_id, baseline, &mut res, t0);
                        if res.total % 200 == 0 {
                            progress(&format!("Đang quét {root} … {} file", res.total));
                        }
                    }
                }
            }
            if stop.load(Ordering::Relaxed) {
                res.cancelled = true;
                let _ = self.db.conn.execute_batch("COMMIT");
                break;
            }
            // file có trong CSDL nhưng không còn thấy -> đã xóa
            let prefix = root_prefix(root);
            let gone: Vec<(String, i64, f64)> = self
                .db
                .conn
                .prepare("SELECT path, size, mtime FROM files WHERE substr(path,1,?)=? AND deleted=0 AND last_scan<>?")
                .and_then(|mut st| {
                    st.query_map(params![prefix.chars().count() as i64, prefix, res.scan_id], |r| {
                        Ok((r.get(0)?, r.get::<_, Option<i64>>(1)?.unwrap_or(0), r.get::<_, Option<f64>>(2)?.unwrap_or(0.0)))
                    })
                    .map(|it| it.filter_map(Result::ok).collect())
                })
                .unwrap_or_default();
            for (p, size, mtime) in gone {
                if self.error_dirs.iter().any(|d| p.starts_with(d.as_str())) {
                    continue;
                }
                let _ = self.db.conn.execute("UPDATE files SET deleted=1, last_change=? WHERE path=?", params![t0, p]);
                if !self.in_scope(&p, root) {
                    continue;
                }
                let _ = self.db.conn.execute(
                    "INSERT INTO events(scan_id,path,kind,time,size,mtime) VALUES(?,?,?,?,?,?)",
                    params![res.scan_id, p, "deleted", t0, size, mtime],
                );
                res.deleted.push(p);
            }
            self.db.touch_root(root);
            let _ = self.db.conn.execute_batch("COMMIT");
        }
        res.seconds = crate::timeutil::now_ts() - t0;
        let _ = self.db.conn.execute(
            "UPDATE scans SET finished=?, n_total=?, n_new=?, n_modified=?, n_deleted=?, n_errors=?, baseline=? WHERE id=?",
            params![crate::timeutil::now_ts(), res.total as i64, res.new.len() as i64, res.modified.len() as i64,
                    res.deleted.len() as i64, res.errors.len() as i64, !res.baseline_roots.is_empty() as i64, res.scan_id],
        );
        crate::log::info(&res.summary_text());
        for e in res.errors.iter().take(50) {
            crate::log::warn(e);
        }
        res
    }

    #[allow(clippy::too_many_arguments)]
    fn process(&self, root: &str, path: &str, name: &str, m: &fs::Metadata, scan_id: i64, baseline: bool, res: &mut ScanResult, now: f64) {
        let ext = ext_of(name);
        let size = m.len() as i64;
        let mtime = secs(m.modified()).unwrap_or(0.0);
        let birth = secs(m.created());
        let ctime = match birth {
            Some(b) => b,
            None => mtime,
        };
        let ctime = if cfg!(windows) { ctime } else { ctime.min(mtime) };
        let old = self.db.get_file(path);
        match old {
            Some(ref o) if !o.deleted => {
                let mut changed = o.size != size || (o.mtime - mtime).abs() > 0.001;
                let mut h = o.hash.clone();
                if changed && self.use_hash {
                    h = hash_file(Path::new(path), self.hash_max_mb);
                    if h.is_some() && o.hash.is_some() && h == o.hash {
                        changed = false;
                    }
                }
                if changed {
                    let _ = self.db.conn.execute(
                        "UPDATE files SET size=?, mtime=?, ctime=?, hash=?, last_seen=?, last_scan=?, last_change=?, change_count=change_count+1, root=? WHERE path=?",
                        params![size, mtime, ctime, h, now, scan_id, now, root, path],
                    );
                    self.event(scan_id, path, "modified", now, size, mtime);
                    res.modified.push(path.to_string());
                } else {
                    let _ = self.db.conn.execute("UPDATE files SET last_seen=?, last_scan=?, mtime=?, root=? WHERE path=?", params![now, scan_id, mtime, root, path]);
                }
            }
            _ => {
                let h = if self.use_hash { hash_file(Path::new(path), self.hash_max_mb) } else { None };
                let _ = self.db.conn.execute(
                    "INSERT OR REPLACE INTO files(path, root, name, ext, size, mtime, ctime, hash, first_seen, last_seen, last_scan, last_change, change_count, deleted) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0,0)",
                    params![path, root, name, ext, size, mtime, ctime, h, now, now, scan_id, now],
                );
                if !baseline {
                    self.event(scan_id, path, "new", now, size, mtime);
                    res.new.push(path.to_string());
                }
            }
        }
    }

    fn event(&self, scan_id: i64, path: &str, kind: &str, t: f64, size: i64, mtime: f64) {
        let _ = self.db.conn.execute("INSERT INTO events(scan_id,path,kind,time,size,mtime) VALUES(?,?,?,?,?,?)", params![scan_id, path, kind, t, size, mtime]);
    }
}

pub fn list_drives() -> Vec<String> {
    if cfg!(windows) {
        (b'A'..=b'Z').map(|c| format!("{}:\\", c as char)).filter(|d| Path::new(d).exists()).collect()
    } else {
        let mut v = vec!["/".to_string()];
        if let Some(h) = std::env::var_os("HOME") {
            v.push(h.to_string_lossy().to_string());
        }
        for base in ["/media", "/mnt", "/Volumes"] {
            if let Ok(rd) = fs::read_dir(base) {
                let mut xs: Vec<String> = rd.filter_map(|e| e.ok()).map(|e| e.path().to_string_lossy().to_string()).collect();
                xs.sort();
                v.extend(xs);
            }
        }
        v
    }
}
