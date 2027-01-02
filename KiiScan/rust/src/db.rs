//! CSDL SQLite (data/kiiscan.db) — cùng lược đồ với bản Python để dùng chung dữ liệu.
use rusqlite::{params, Connection, OptionalExtension, Row};
use std::path::{Path, PathBuf, MAIN_SEPARATOR};

const SCHEMA: &str = r#"
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY, root TEXT, name TEXT, ext TEXT, size INTEGER, mtime REAL, ctime REAL,
    hash TEXT, first_seen REAL, last_seen REAL, last_scan INTEGER, last_change REAL,
    change_count INTEGER DEFAULT 0, deleted INTEGER DEFAULT 0, summary TEXT, keywords TEXT,
    word_count INTEGER, summary_mtime REAL, summary_engine TEXT
);
CREATE INDEX IF NOT EXISTS idx_files_root ON files(root);
CREATE INDEX IF NOT EXISTS idx_files_mtime ON files(mtime);
CREATE INDEX IF NOT EXISTS idx_files_ctime ON files(ctime);
CREATE TABLE IF NOT EXISTS roots (path TEXT PRIMARY KEY, first_scan REAL, last_scan REAL);
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT, started REAL, finished REAL, folders TEXT, trigger TEXT,
    n_total INTEGER, n_new INTEGER, n_modified INTEGER, n_deleted INTEGER, n_errors INTEGER, baseline INTEGER
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, scan_id INTEGER, path TEXT, kind TEXT, time REAL, size INTEGER, mtime REAL
);
CREATE INDEX IF NOT EXISTS idx_events_time ON events(time);
CREATE TABLE IF NOT EXISTS hoso (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_ho_so TEXT UNIQUE, doanh_nghiep TEXT, ma_so_dn TEXT, linh_vuc TEXT, thu_tuc TEXT,
    kenh TEXT, uu_tien TEXT, ngay_nhan TEXT, so_ngay INTEGER, han_xl TEXT, trang_thai TEXT,
    can_bo TEXT, ngay_hoan_thanh TEXT, so_giay_phep TEXT, ngay_cap TEXT, han_giay_phep TEXT,
    thu_muc TEXT, ghi_chu TEXT, tam_dung_tu TEXT, tao_luc REAL, sua_luc REAL
);
CREATE INDEX IF NOT EXISTS idx_hoso_nhan ON hoso(ngay_nhan);
CREATE TABLE IF NOT EXISTS hoso_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, hoso_id INTEGER, ma_ho_so TEXT,
    thoi_gian REAL, nguoi TEXT, hanh_dong TEXT, noi_dung TEXT
);
"#;

#[derive(Clone, Debug, Default)]
pub struct FileRec {
    pub path: String,
    pub root: String,
    pub name: String,
    pub ext: String,
    pub size: i64,
    pub mtime: f64,
    pub ctime: Option<f64>,
    pub hash: Option<String>,
    pub change_count: i64,
    pub deleted: bool,
    pub summary: Option<String>,
    pub keywords: Option<String>,
    pub word_count: Option<i64>,
    pub summary_mtime: Option<f64>,
    pub summary_engine: Option<String>,
    pub meta: Option<String>,
}

impl FileRec {
    fn from_row(r: &Row) -> rusqlite::Result<FileRec> {
        Ok(FileRec {
            path: r.get("path")?,
            root: r.get::<_, Option<String>>("root")?.unwrap_or_default(),
            name: r.get::<_, Option<String>>("name")?.unwrap_or_default(),
            ext: r.get::<_, Option<String>>("ext")?.unwrap_or_default(),
            size: r.get::<_, Option<i64>>("size")?.unwrap_or(0),
            mtime: r.get::<_, Option<f64>>("mtime")?.unwrap_or(0.0),
            ctime: r.get("ctime")?,
            hash: r.get("hash")?,
            change_count: r.get::<_, Option<i64>>("change_count")?.unwrap_or(0),
            deleted: r.get::<_, Option<i64>>("deleted")?.unwrap_or(0) != 0,
            summary: r.get("summary")?,
            keywords: r.get("keywords")?,
            word_count: r.get("word_count")?,
            summary_mtime: r.get("summary_mtime")?,
            summary_engine: r.get("summary_engine")?,
            meta: r.get("meta")?,
        })
    }
}

#[derive(Clone, Debug, Default)]
pub struct ScanRow {
    pub id: i64,
    pub started: f64,
    pub n_total: i64,
    pub n_new: i64,
    pub n_modified: i64,
    pub n_deleted: i64,
    pub trigger: String,
    pub baseline: bool,
}

#[derive(Clone, Debug, Default)]
pub struct EventRow {
    pub path: String,
    pub kind: String,
    pub time: f64,
    pub size: i64,
    pub name: String,
    pub ext: String,
}

pub struct Db {
    pub conn: Connection,
    pub path: PathBuf,
}

/// Tiền tố thư mục gốc (có dấu phân cách ở cuối), như _root_prefix của bản Python.
pub fn root_prefix(root: &str) -> String {
    let mut r = normpath(root);
    if !r.ends_with(MAIN_SEPARATOR) {
        r.push(MAIN_SEPARATOR);
    }
    r
}

/// Chuẩn hóa đường dẫn kiểu os.path.normpath (bỏ "./", dấu phân cách thừa, "/" ở cuối).
pub fn normpath(p: &str) -> String {
    let mut s = p.trim().to_string();
    if cfg!(windows) {
        s = s.replace('/', "\\");
    }
    let sep = MAIN_SEPARATOR;
    let double = format!("{sep}{sep}");
    let unc = cfg!(windows) && s.starts_with(&double);
    while s.contains(&double) {
        s = s.replace(&double, &sep.to_string());
    }
    if unc {
        s.insert(0, sep);
    }
    let dot = format!("{sep}.{sep}");
    while s.contains(&dot) {
        s = s.replace(&dot, &sep.to_string());
    }
    let is_root = s.len() <= 1 || (cfg!(windows) && s.len() <= 3 && s.as_bytes().get(1) == Some(&b':'));
    if !is_root {
        while s.ends_with(sep) {
            s.pop();
        }
    }
    s
}

impl Db {
    pub fn open_default() -> rusqlite::Result<Db> {
        let p = crate::config::data_path("kiiscan.db");
        let old = p.with_file_name("kiscan.db"); // dữ liệu bản KiScan cũ
        if !p.exists() && old.exists() {
            let _ = std::fs::rename(&old, &p);
        }
        Db::open(&p)
    }

    pub fn open(path: &Path) -> rusqlite::Result<Db> {
        let conn = Connection::open(path)?;
        conn.busy_timeout(std::time::Duration::from_secs(30))?;
        let _ = conn.pragma_update(None, "journal_mode", "WAL");
        conn.execute_batch(SCHEMA)?;
        let has_meta: bool = conn
            .prepare("PRAGMA table_info(files)")?
            .query_map([], |r| r.get::<_, String>(1))?
            .filter_map(Result::ok)
            .any(|c| c == "meta");
        if !has_meta {
            conn.execute("ALTER TABLE files ADD COLUMN meta TEXT", [])?;
        }
        Ok(Db { conn, path: path.to_path_buf() })
    }

    pub fn get_file(&self, path: &str) -> Option<FileRec> {
        self.conn.query_row("SELECT * FROM files WHERE path=?", [path], FileRec::from_row).optional().ok().flatten()
    }

    pub fn root_known(&self, root: &str) -> bool {
        self.conn.query_row("SELECT 1 FROM roots WHERE path=?", [root], |_| Ok(())).optional().ok().flatten().is_some()
    }

    pub fn touch_root(&self, root: &str) {
        let now = crate::timeutil::now_ts();
        let _ = self.conn.execute(
            "INSERT INTO roots(path, first_scan, last_scan) VALUES(?,?,?) ON CONFLICT(path) DO UPDATE SET last_scan=excluded.last_scan",
            params![root, now, now],
        );
    }

    #[allow(clippy::too_many_arguments)]
    pub fn save_summary(&self, path: &str, summary: &str, keywords: &str, wc: i64, mtime: f64, engine: &str, meta: &str) {
        let _ = self.conn.execute(
            "UPDATE files SET summary=?, keywords=?, word_count=?, summary_mtime=?, summary_engine=?, meta=? WHERE path=?",
            params![summary, keywords, wc, mtime, engine, meta, path],
        );
    }

    /// File còn tồn tại, tạo hoặc sửa trong [s, e), thuộc các thư mục gốc (trống = tất cả).
    pub fn files_active_between(&self, roots: &[String], s: f64, e: f64) -> Vec<FileRec> {
        let mut sql = String::from("SELECT * FROM files WHERE deleted=0 AND ((ctime>=?1 AND ctime<?2) OR (mtime>=?1 AND mtime<?2))");
        let prefixes: Vec<String> = roots.iter().map(|r| root_prefix(r)).collect();
        if !prefixes.is_empty() {
            let c: Vec<String> = (0..prefixes.len()).map(|i| format!("substr(path,1,length(?{}))=?{}", i + 3, i + 3)).collect();
            sql.push_str(&format!(" AND ({})", c.join(" OR ")));
        }
        let mut stmt = match self.conn.prepare(&sql) { Ok(s) => s, Err(_) => return vec![] };
        let mut vals: Vec<rusqlite::types::Value> = vec![s.into(), e.into()];
        vals.extend(prefixes.into_iter().map(rusqlite::types::Value::from));
        stmt.query_map(rusqlite::params_from_iter(vals), FileRec::from_row)
            .map(|it| it.filter_map(Result::ok).collect())
            .unwrap_or_default()
    }

    pub fn events_between(&self, s: f64, e: f64, kind: &str, roots: &[String]) -> Vec<EventRow> {
        let prefixes: Vec<String> = roots.iter().map(|r| root_prefix(r)).collect();
        let mut stmt = match self.conn.prepare("SELECT path, kind, time, size FROM events WHERE time>=? AND time<? AND kind=? ORDER BY time") {
            Ok(s) => s,
            Err(_) => return vec![],
        };
        stmt.query_map(params![s, e, kind], |r| {
            Ok(EventRow { path: r.get(0)?, kind: r.get(1)?, time: r.get(2)?, size: r.get::<_, Option<i64>>(3)?.unwrap_or(0), ..Default::default() })
        })
        .map(|it| it.filter_map(Result::ok).filter(|ev| prefixes.is_empty() || prefixes.iter().any(|p| ev.path.starts_with(p))).collect())
        .unwrap_or_default()
    }

    pub fn recent_scans(&self, limit: i64) -> Vec<ScanRow> {
        let mut stmt = match self.conn.prepare("SELECT id, started, n_total, n_new, n_modified, n_deleted, trigger, baseline FROM scans ORDER BY id DESC LIMIT ?") {
            Ok(s) => s,
            Err(_) => return vec![],
        };
        stmt.query_map([limit], |r| {
            Ok(ScanRow {
                id: r.get(0)?,
                started: r.get::<_, Option<f64>>(1)?.unwrap_or(0.0),
                n_total: r.get::<_, Option<i64>>(2)?.unwrap_or(0),
                n_new: r.get::<_, Option<i64>>(3)?.unwrap_or(0),
                n_modified: r.get::<_, Option<i64>>(4)?.unwrap_or(0),
                n_deleted: r.get::<_, Option<i64>>(5)?.unwrap_or(0),
                trigger: r.get::<_, Option<String>>(6)?.unwrap_or_default(),
                baseline: r.get::<_, Option<i64>>(7)?.unwrap_or(0) != 0,
            })
        })
        .map(|it| it.filter_map(Result::ok).collect())
        .unwrap_or_default()
    }

    pub fn scan_events(&self, scan_id: i64) -> Vec<EventRow> {
        let mut stmt = match self.conn.prepare(
            "SELECT e.path, e.kind, e.time, e.size, f.name, f.ext FROM events e LEFT JOIN files f ON f.path=e.path WHERE scan_id=? ORDER BY kind, e.path",
        ) {
            Ok(s) => s,
            Err(_) => return vec![],
        };
        stmt.query_map([scan_id], |r| {
            Ok(EventRow {
                path: r.get(0)?,
                kind: r.get(1)?,
                time: r.get::<_, Option<f64>>(2)?.unwrap_or(0.0),
                size: r.get::<_, Option<i64>>(3)?.unwrap_or(0),
                name: r.get::<_, Option<String>>(4)?.unwrap_or_default(),
                ext: r.get::<_, Option<String>>(5)?.unwrap_or_default(),
            })
        })
        .map(|it| it.filter_map(Result::ok).collect())
        .unwrap_or_default()
    }
}
