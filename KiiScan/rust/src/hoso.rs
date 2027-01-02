//! Hồ sơ cấp phép / thủ tục hành chính: tiếp nhận -> thẩm định -> chờ bổ sung -> trình ký -> cấp phép / từ chối.
//! Hạn theo ngày làm việc; thời gian chờ bổ sung không tính vào hạn; nhật ký thay đổi từng hồ sơ.
use crate::calendar::Calendar;
use crate::config::Config;
use crate::db::Db;
use crate::hanhchinh::fold;
use crate::timeutil::{self as tu, from_iso, iso, parse_date};
use chrono::NaiveDate;
use rusqlite::params;
use std::collections::BTreeMap;

pub const TRANG_THAI: [&str; 7] = ["Mới tiếp nhận", "Đang thẩm định", "Chờ bổ sung", "Trình ký", "Đã cấp phép", "Từ chối", "Rút hồ sơ"];
pub const DONE: [&str; 3] = ["Đã cấp phép", "Từ chối", "Rút hồ sơ"];
pub const KENH: [&str; 4] = ["Trực tiếp", "Trực tuyến", "Bưu chính", "Liên thông"];
pub const UU_TIEN: [&str; 3] = ["Thường", "Khẩn", "Hỏa tốc"];

/// (khóa, nhãn, độ rộng, bí danh tiêu đề cột khi nhập Excel — viết không dấu)
pub const FIELDS: &[(&str, &str, f32, &[&str])] = &[
    ("ma_ho_so", "Mã hồ sơ", 1.3, &["ma ho so", "so ho so", "ma hs", "so hs", "so bien nhan", "ma"]),
    ("doanh_nghiep", "Tổ chức / Doanh nghiệp", 2.4, &["ten doanh nghiep", "doanh nghiep", "ten to chuc", "to chuc", "nha dau tu", "chu ho so", "nguoi nop", "ten"]),
    ("ma_so_dn", "Mã số DN / MST", 1.2, &["ma so doanh nghiep", "ma so thue", "ma so dn", "msdn", "mst"]),
    ("linh_vuc", "Lĩnh vực", 1.5, &["linh vuc"]),
    ("thu_tuc", "Thủ tục", 2.4, &["ten thu tuc", "thu tuc hanh chinh", "thu tuc", "loai thu tuc", "noi dung"]),
    ("kenh", "Kênh nộp", 0.9, &["kenh tiep nhan", "hinh thuc nop", "kenh"]),
    ("uu_tien", "Ưu tiên", 0.7, &["do khan", "uu tien"]),
    ("ngay_nhan", "Ngày nhận", 1.0, &["ngay tiep nhan", "ngay nhan", "ngay nop"]),
    ("so_ngay", "Thời hạn (ngày LV)", 0.8, &["thoi han giai quyet", "so ngay xu ly", "thoi han", "so ngay"]),
    ("han_xl", "Hạn xử lý", 1.0, &["han giai quyet", "han xu ly", "ngay hen tra", "hen tra", "han"]),
    ("trang_thai", "Trạng thái", 1.2, &["trang thai", "tinh trang"]),
    ("can_bo", "Cán bộ thụ lý", 1.3, &["can bo thu ly", "can bo", "nguoi xu ly", "chuyen vien", "thu ly"]),
    ("ngay_hoan_thanh", "Ngày hoàn thành", 1.0, &["ngay hoan thanh", "ngay tra ket qua", "ngay giai quyet", "ngay xong"]),
    ("so_giay_phep", "Số giấy phép / GCN", 1.3, &["so giay phep", "so giay chung nhan", "so gcn", "so gp"]),
    ("ngay_cap", "Ngày cấp", 1.0, &["ngay cap"]),
    ("han_giay_phep", "Hiệu lực GP đến", 1.0, &["han giay phep", "hieu luc den", "ngay het han", "het han"]),
    ("thu_muc", "Thư mục hồ sơ", 2.0, &["thu muc", "duong dan"]),
    ("ghi_chu", "Ghi chú", 1.8, &["ghi chu"]),
];
pub const DATE_FIELDS: [&str; 5] = ["ngay_nhan", "han_xl", "ngay_hoan_thanh", "ngay_cap", "han_giay_phep"];

/// Thủ tục mẫu & thời hạn GỢI Ý (ngày làm việc) — cơ quan cần đối chiếu quy định hiện hành.
pub const THU_TUC_MAU: &[(&str, &str, i64)] = &[
    ("Đăng ký thành lập doanh nghiệp", "Doanh nghiệp", 3),
    ("Đăng ký thay đổi nội dung đăng ký doanh nghiệp", "Doanh nghiệp", 3),
    ("Thông báo thay đổi nội dung đăng ký doanh nghiệp", "Doanh nghiệp", 3),
    ("Đăng ký hoạt động chi nhánh / văn phòng đại diện", "Doanh nghiệp", 3),
    ("Cấp Giấy chứng nhận đăng ký đầu tư", "Đầu tư", 15),
    ("Điều chỉnh Giấy chứng nhận đăng ký đầu tư", "Đầu tư", 10),
    ("Chấp thuận chủ trương đầu tư", "Đầu tư", 35),
    ("Đăng ký góp vốn, mua cổ phần của nhà đầu tư nước ngoài", "Đầu tư", 15),
    ("Đăng ký thành viên Trung tâm tài chính quốc tế", "Trung tâm tài chính quốc tế", 15),
    ("Cấp phép tham gia cơ chế thử nghiệm (sandbox) tại TTTC quốc tế", "Trung tâm tài chính quốc tế", 30),
    ("Cấp phép hoạt động dịch vụ tài chính tại TTTC quốc tế", "Trung tâm tài chính quốc tế", 30),
    ("Cấp giấy phép xây dựng", "Xây dựng - Quy hoạch", 20),
    ("Cấp giấy phép môi trường", "Môi trường", 30),
    ("Cấp giấy phép lao động cho người nước ngoài", "Lao động - Việc làm", 5),
    ("Cấp giấy phép kinh doanh (hoạt động mua bán hàng hóa)", "Thương mại - Công thương", 10),
    ("Thủ tục khác", "", 10),
];

pub fn label(k: &str) -> &'static str {
    FIELDS.iter().find(|f| f.0 == k).map(|f| f.1).unwrap_or("")
}

pub fn is_done(st: &str) -> bool {
    DONE.contains(&st)
}

/// "yyyy-mm-dd" từ nhiều kiểu ngày; rỗng nếu không hợp lệ.
pub fn to_iso(s: &str) -> String {
    parse_date(s).map(iso).unwrap_or_default()
}

pub fn vn(isod: &str) -> String {
    from_iso(isod).map(tu::fmt_date).unwrap_or_default()
}

#[derive(Clone, Debug, Default)]
pub struct HoSo {
    pub id: i64,
    pub v: BTreeMap<String, String>,
}

impl HoSo {
    pub fn g(&self, k: &str) -> &str {
        self.v.get(k).map(|s| s.as_str()).unwrap_or("")
    }
    pub fn d(&self, k: &str) -> Option<NaiveDate> {
        from_iso(self.g(k))
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Copy)]
pub enum Tt { QuaHan, HomNay, SapHan, TrongHan, TamDung, TruocHan, DungHan, TreHan }

pub struct TtOut {
    pub code: Tt,
    pub label: String,
}

#[derive(Default)]
pub struct CanhBao {
    pub qua_han: Vec<(HoSo, String)>,
    pub hom_nay: Vec<(HoSo, String)>,
    pub sap_han: Vec<(HoSo, String)>,
    pub cho_bo_sung: Vec<(HoSo, String)>,
    pub gp: Vec<(HoSo, i64)>,
}

pub struct ImportResult {
    pub them: usize,
    pub cap_nhat: usize,
    pub bo_qua: usize,
    pub loi: Vec<String>,
    pub cot: Vec<String>,
}

pub struct Store<'a> {
    pub db: &'a Db,
    pub cfg: &'a Config,
    pub cal: Calendar,
}

const COLS: [&str; 19] = ["ma_ho_so", "doanh_nghiep", "ma_so_dn", "linh_vuc", "thu_tuc", "kenh", "uu_tien", "ngay_nhan", "so_ngay", "han_xl", "trang_thai",
    "can_bo", "ngay_hoan_thanh", "so_giay_phep", "ngay_cap", "han_giay_phep", "thu_muc", "ghi_chu", "tam_dung_tu"];

impl<'a> Store<'a> {
    pub fn new(db: &'a Db, cfg: &'a Config) -> Store<'a> {
        Store { db, cfg, cal: Calendar::new(cfg) }
    }

    pub fn thu_tuc_list(&self) -> Vec<(String, String, i64)> {
        let v = self.cfg.arr("hoso.thu_tuc");
        if v.is_empty() {
            THU_TUC_MAU.iter().map(|(a, b, c)| (a.to_string(), b.to_string(), *c)).collect()
        } else {
            v.iter().map(|t| (t["ten"].as_str().unwrap_or("").to_string(), t["linh_vuc"].as_str().unwrap_or("").to_string(),
                t["so_ngay"].as_i64().unwrap_or(0))).filter(|t| !t.0.is_empty()).collect()
        }
    }

    pub fn tinh_han(&self, nhan: &str, so_ngay: &str) -> String {
        match (from_iso(nhan), so_ngay.trim().parse::<i64>()) {
            (Some(d), Ok(n)) => iso(self.cal.add_working_days(d, n)),
            _ => String::new(),
        }
    }

    pub fn new_code(&self, nhan_iso: &str) -> String {
        let day = if nhan_iso.is_empty() { iso(tu::today()) } else { nhan_iso.to_string() }.replace('-', "");
        let prefix = self.cfg.s_or("hoso.tien_to_ma", "HS");
        let like = format!("{prefix}-{day}-%");
        let mut n = 0;
        if let Ok(mut st) = self.db.conn.prepare("SELECT ma_ho_so FROM hoso WHERE ma_ho_so LIKE ?") {
            if let Ok(it) = st.query_map([like], |r| r.get::<_, String>(0)) {
                for m in it.flatten() {
                    if let Some(x) = m.rsplit('-').next().and_then(|x| x.parse::<i64>().ok()) { n = n.max(x); }
                }
            }
        }
        format!("{prefix}-{day}-{:03}", n + 1)
    }

    fn row(r: &rusqlite::Row) -> rusqlite::Result<HoSo> {
        let mut v = BTreeMap::new();
        for c in COLS {
            let val: Option<rusqlite::types::Value> = r.get(c)?;
            let s = match val {
                Some(rusqlite::types::Value::Text(t)) => t,
                Some(rusqlite::types::Value::Integer(i)) => i.to_string(),
                Some(rusqlite::types::Value::Real(f)) => f.to_string(),
                _ => String::new(),
            };
            v.insert(c.to_string(), s);
        }
        Ok(HoSo { id: r.get("id")?, v })
    }

    fn query(&self, sql: &str, p: &[&dyn rusqlite::ToSql]) -> Vec<HoSo> {
        self.db.conn.prepare(sql).and_then(|mut st| st.query_map(p, Self::row).map(|it| it.flatten().collect())).unwrap_or_default()
    }

    pub fn get(&self, id: i64) -> Option<HoSo> {
        self.query("SELECT * FROM hoso WHERE id=?", &[&id]).pop()
    }

    pub fn get_by_code(&self, ma: &str) -> Option<HoSo> {
        self.query("SELECT * FROM hoso WHERE ma_ho_so=?", &[&ma]).pop()
    }

    pub fn all(&self) -> Vec<HoSo> {
        self.query("SELECT * FROM hoso ORDER BY ngay_nhan DESC, id DESC", &[])
    }

    fn log(&self, id: i64, ma: &str, action: &str, content: &str) {
        let who = { let a = self.cfg.s("report.author"); if a.is_empty() { std::env::var("USERNAME").or_else(|_| std::env::var("USER")).unwrap_or_default() } else { a } };
        let _ = self.db.conn.execute("INSERT INTO hoso_log(hoso_id, ma_ho_so, thoi_gian, nguoi, hanh_dong, noi_dung) VALUES (?,?,?,?,?,?)",
            params![id, ma, tu::now_ts(), who, action, content]);
    }

    fn clean(data: &BTreeMap<String, String>) -> Result<BTreeMap<String, String>, String> {
        let mut out = BTreeMap::new();
        for (k, v) in data {
            if !FIELDS.iter().any(|f| f.0 == k) { continue; }
            let v = v.trim().to_string();
            let v = if DATE_FIELDS.contains(&k.as_str()) {
                if v.is_empty() { v } else { let x = to_iso(&v); if x.is_empty() { return Err(format!("{} không hợp lệ: “{v}” (dùng dd/mm/yyyy)", label(k))); } x }
            } else if k == "so_ngay" {
                if v.is_empty() { v } else { v.parse::<f64>().map(|f| (f as i64).to_string()).map_err(|_| format!("Thời hạn không hợp lệ: “{v}”"))? }
            } else { v };
            out.insert(k.clone(), v);
        }
        Ok(out)
    }

    pub fn save(&self, data: &BTreeMap<String, String>, id: Option<i64>, action: Option<&str>) -> Result<i64, String> {
        self.save_at(data, id, action, tu::today())
    }

    pub fn save_at(&self, data: &BTreeMap<String, String>, id: Option<i64>, action: Option<&str>, today: NaiveDate) -> Result<i64, String> {
        let data = Self::clean(data)?;
        let old = match id { Some(i) => self.get(i), None => data.get("ma_ho_so").filter(|m| !m.is_empty()).and_then(|m| self.get_by_code(m)) };
        let mut m: BTreeMap<String, String> = old.as_ref().map(|o| o.v.clone()).unwrap_or_default();
        for (k, v) in &data { m.insert(k.clone(), v.clone()); }
        let get = |m: &BTreeMap<String, String>, k: &str| m.get(k).cloned().unwrap_or_default();
        if get(&m, "ngay_nhan").is_empty() { m.insert("ngay_nhan".into(), iso(today)); }
        if get(&m, "ma_ho_so").is_empty() { let c = self.new_code(&get(&m, "ngay_nhan")); m.insert("ma_ho_so".into(), c); }
        if get(&m, "trang_thai").is_empty() { m.insert("trang_thai".into(), TRANG_THAI[0].into()); }
        let tt = self.thu_tuc_list().into_iter().find(|t| t.0 == get(&m, "thu_tuc"));
        if get(&m, "so_ngay").is_empty() {
            if let Some(t) = &tt { m.insert("so_ngay".into(), t.2.to_string()); }
        }
        if get(&m, "linh_vuc").is_empty() {
            if let Some(t) = &tt { m.insert("linh_vuc".into(), t.1.clone()); }
        }
        let recalc = get(&m, "han_xl").is_empty() || (old.is_some() && !data.contains_key("han_xl") && ["ngay_nhan", "so_ngay"].iter().any(|k|
            data.contains_key(*k) && data.get(*k).cloned().unwrap_or_default() != old.as_ref().unwrap().g(k)));
        if recalc {
            let h = self.tinh_han(&get(&m, "ngay_nhan"), &get(&m, "so_ngay"));
            m.insert("han_xl".into(), h);
        }
        self.side_effects(old.as_ref(), &mut m, today);
        let now = tu::now_ts();
        let vals: Vec<rusqlite::types::Value> = COLS.iter().map(|c| {
            let s = get(&m, c);
            if *c == "so_ngay" { s.parse::<i64>().map(rusqlite::types::Value::Integer).unwrap_or(rusqlite::types::Value::Null) } else { rusqlite::types::Value::Text(s) }
        }).collect();
        let id = if let Some(o) = &old {
            let sql = format!("UPDATE hoso SET {}, sua_luc=? WHERE id=?", COLS.iter().map(|c| format!("{c}=?")).collect::<Vec<_>>().join(", "));
            let mut p = vals.clone();
            p.push(now.into());
            p.push(o.id.into());
            self.db.conn.execute(&sql, rusqlite::params_from_iter(p)).map_err(|e| e.to_string())?;
            let changes: Vec<String> = FIELDS.iter().filter(|f| o.g(f.0) != get(&m, f.0))
                .map(|f| format!("{}: {} → {}", f.1, if o.g(f.0).is_empty() { "—" } else { o.g(f.0) }, { let x = get(&m, f.0); if x.is_empty() { "—".to_string() } else { x } })).collect();
            if !changes.is_empty() { self.log(o.id, &get(&m, "ma_ho_so"), action.unwrap_or("Cập nhật"), &changes.join("; ")); }
            o.id
        } else {
            let sql = format!("INSERT INTO hoso({}, tao_luc, sua_luc) VALUES ({})", COLS.join(", "), vec!["?"; COLS.len() + 2].join(","));
            let mut p = vals.clone();
            p.push(now.into());
            p.push(now.into());
            self.db.conn.execute(&sql, rusqlite::params_from_iter(p)).map_err(|e| if e.to_string().contains("UNIQUE") { format!("Mã hồ sơ {} đã tồn tại", get(&m, "ma_ho_so")) } else { e.to_string() })?;
            let id = self.db.conn.last_insert_rowid();
            self.log(id, &get(&m, "ma_ho_so"), action.unwrap_or("Tiếp nhận"), &format!("{} — {}; hạn {}", get(&m, "thu_tuc"), get(&m, "doanh_nghiep"), vn(&get(&m, "han_xl"))));
            id
        };
        Ok(id)
    }

    fn side_effects(&self, old: Option<&HoSo>, m: &mut BTreeMap<String, String>, today: NaiveDate) {
        let new_st = m.get("trang_thai").cloned().unwrap_or_default();
        let old_st = old.map(|o| o.g("trang_thai").to_string()).unwrap_or_default();
        if new_st == "Chờ bổ sung" && old_st != "Chờ bổ sung" {
            m.insert("tam_dung_tu".into(), iso(today));
        }
        if old_st == "Chờ bổ sung" && new_st != "Chờ bổ sung" {
            if let (Some(p), Some(h)) = (m.get("tam_dung_tu").and_then(|x| from_iso(x)), m.get("han_xl").and_then(|x| from_iso(x))) {
                if self.cfg.b_or("hoso.dung_dong_ho_khi_bo_sung", true) {
                    let paused = self.cal.working_days_between(p, today);
                    if paused > 0 {
                        m.insert("han_xl".into(), iso(self.cal.add_working_days(h, paused)));
                        let note = format!("{} [Gia hạn {paused} ngày LV do chờ bổ sung]", m.get("ghi_chu").cloned().unwrap_or_default());
                        m.insert("ghi_chu".into(), note.trim().to_string());
                    }
                }
            }
            m.insert("tam_dung_tu".into(), String::new());
        }
        let empty = |m: &BTreeMap<String, String>, k: &str| m.get(k).map(|x| x.is_empty()).unwrap_or(true);
        if is_done(&new_st) && empty(m, "ngay_hoan_thanh") { m.insert("ngay_hoan_thanh".into(), iso(today)); }
        if new_st == "Đã cấp phép" && empty(m, "ngay_cap") { let v = m.get("ngay_hoan_thanh").cloned().unwrap_or_else(|| iso(today)); m.insert("ngay_cap".into(), v); }
        if !is_done(&new_st) && is_done(&old_st) { m.insert("ngay_hoan_thanh".into(), String::new()); }
    }

    pub fn delete(&self, id: i64) {
        if let Some(r) = self.get(id) {
            self.log(id, r.g("ma_ho_so"), "Xóa", &serde_json::to_string(&r.v).unwrap_or_default());
            let _ = self.db.conn.execute("DELETE FROM hoso WHERE id=?", [id]);
        }
    }

    pub fn history(&self, id: Option<i64>, limit: i64) -> Vec<(f64, String, String, String, String)> {
        let sql = if id.is_some() { "SELECT thoi_gian, ma_ho_so, nguoi, hanh_dong, noi_dung FROM hoso_log WHERE hoso_id=? ORDER BY id DESC LIMIT ?" }
            else { "SELECT thoi_gian, ma_ho_so, nguoi, hanh_dong, noi_dung FROM hoso_log WHERE ?=? ORDER BY id DESC LIMIT ?" };
        let map = |r: &rusqlite::Row| Ok((r.get::<_, f64>(0)?, r.get::<_, Option<String>>(1)?.unwrap_or_default(), r.get::<_, Option<String>>(2)?.unwrap_or_default(),
            r.get::<_, Option<String>>(3)?.unwrap_or_default(), r.get::<_, Option<String>>(4)?.unwrap_or_default()));
        let res = match id {
            Some(i) => self.db.conn.prepare(sql).and_then(|mut s| s.query_map(params![i, limit], map).map(|it| it.flatten().collect())),
            None => self.db.conn.prepare(sql).and_then(|mut s| s.query_map(params![1, 1, limit], map).map(|it| it.flatten().collect())),
        };
        res.unwrap_or_default()
    }

    pub fn tinh_trang(&self, r: &HoSo, reference: NaiveDate) -> TtOut {
        let han = r.d("han_xl");
        let warn = self.cfg.i("hoso.canh_bao_truoc_ngay", 2);
        let done = r.d("ngay_hoan_thanh");
        let st = r.g("trang_thai");
        let o = |code, label: String| TtOut { code, label };
        if let (true, Some(dd)) = (is_done(st), done) {
            if dd <= reference {
                return match han {
                    None => o(Tt::DungHan, "Hoàn thành".into()),
                    Some(h) if dd < h => o(Tt::TruocHan, "Trước hạn".into()),
                    Some(h) if dd == h => o(Tt::DungHan, "Đúng hạn".into()),
                    Some(h) => o(Tt::TreHan, format!("Quá hạn {} ngày LV", self.cal.working_days_between(h, dd))),
                };
            }
        }
        if st == "Chờ bổ sung" {
            return o(Tt::TamDung, "Tạm dừng — chờ bổ sung".into());
        }
        let Some(h) = han else { return o(Tt::TrongHan, "Chưa có hạn".into()) };
        let left = self.cal.working_days_between(reference, h);
        if h < reference { return o(Tt::QuaHan, format!("Quá hạn {} ngày LV", (-left).max(1))); }
        if h == reference { return o(Tt::HomNay, "Đến hạn hôm nay".into()); }
        if left <= warn { return o(Tt::SapHan, format!("Sắp đến hạn (còn {left} ngày LV)")); }
        o(Tt::TrongHan, format!("Trong hạn (còn {left} ngày LV)"))
    }

    pub fn gp_sap_het_han(&self, reference: NaiveDate) -> Vec<(HoSo, i64)> {
        let days = self.cfg.i("hoso.canh_bao_gp_truoc_ngay", 60);
        let mut v: Vec<(HoSo, i64)> = self.query("SELECT * FROM hoso WHERE han_giay_phep IS NOT NULL AND han_giay_phep<>''", &[]).into_iter()
            .filter_map(|r| r.d("han_giay_phep").map(|h| { let d = (h - reference).num_days(); (r, d) })).filter(|(_, d)| *d <= days).collect();
        v.sort_by(|a, b| a.0.g("han_giay_phep").cmp(b.0.g("han_giay_phep")));
        v
    }

    pub fn canh_bao(&self, reference: NaiveDate) -> CanhBao {
        let mut cb = CanhBao::default();
        for r in self.all().into_iter().filter(|r| !is_done(r.g("trang_thai"))) {
            let t = self.tinh_trang(&r, reference);
            match t.code {
                Tt::QuaHan => cb.qua_han.push((r, t.label)),
                Tt::HomNay => cb.hom_nay.push((r, t.label)),
                Tt::SapHan => cb.sap_han.push((r, t.label)),
                Tt::TamDung => cb.cho_bo_sung.push((r, t.label)),
                _ => {}
            }
        }
        cb.gp = self.gp_sap_het_han(reference);
        cb
    }

    pub fn import_rows(&self, rows: &[Vec<String>]) -> Result<ImportResult, String> {
        let mut found = None;
        for (i, r) in rows.iter().take(10).enumerate() {
            let m = map_header(r);
            if m.len() >= 2 { found = Some((i, m)); break; }
        }
        let (hi, mapping) = found.ok_or("Không tìm thấy dòng tiêu đề (cần có ít nhất 2 cột như: Mã hồ sơ, Tên doanh nghiệp, Thủ tục, Ngày nhận, Hạn xử lý, Trạng thái…)")?;
        let mut res = ImportResult { them: 0, cap_nhat: 0, bo_qua: 0, loi: vec![], cot: mapping.values().map(|k| label(k).to_string()).collect() };
        let _ = self.db.conn.execute_batch("BEGIN");
        for (n, r) in rows.iter().enumerate().skip(hi + 1) {
            let mut data: BTreeMap<String, String> = BTreeMap::new();
            for (ci, k) in &mapping {
                if let Some(v) = r.get(*ci) { data.insert(k.to_string(), v.trim().to_string()); }
            }
            if data.values().all(|v| v.is_empty()) { continue; }
            if ["doanh_nghiep", "ma_ho_so", "thu_tuc"].iter().all(|k| data.get(*k).map(|v| v.is_empty()).unwrap_or(true)) { res.bo_qua += 1; continue; }
            if let Some(st) = data.get("trang_thai").cloned() { data.insert("trang_thai".into(), match_status(&st)); }
            let existed = data.get("ma_ho_so").filter(|m| !m.is_empty()).map(|m| self.get_by_code(m).is_some()).unwrap_or(false);
            match self.save(&data, None, Some("Nhập từ Excel")) {
                Ok(_) => if existed { res.cap_nhat += 1 } else { res.them += 1 },
                Err(e) => res.loi.push(format!("dòng {}: {e}", n + 1)),
            }
        }
        let _ = self.db.conn.execute_batch("COMMIT");
        Ok(res)
    }

    pub fn export_rows(&self, rows: &[HoSo], reference: NaiveDate) -> (Vec<String>, Vec<Vec<String>>) {
        let mut header = vec!["STT".to_string()];
        header.extend(FIELDS.iter().filter(|f| f.0 != "thu_muc").map(|f| f.1.to_string()));
        header.push("Tình trạng hạn".into());
        let data = rows.iter().enumerate().map(|(i, r)| {
            let mut l = vec![(i + 1).to_string()];
            for f in FIELDS.iter().filter(|f| f.0 != "thu_muc") {
                l.push(if DATE_FIELDS.contains(&f.0) { vn(r.g(f.0)) } else { r.g(f.0).to_string() });
            }
            l.push(self.tinh_trang(r, reference).label);
            l
        }).collect();
        (header, data)
    }
}

pub fn map_header(row: &[String]) -> BTreeMap<usize, &'static str> {
    let mut aliases: Vec<(&str, &str)> = FIELDS.iter().flat_map(|f| f.3.iter().map(move |a| (*a, f.0))).collect();
    aliases.sort_by_key(|a| std::cmp::Reverse(a.0.len()));
    let mut out = BTreeMap::new();
    let mut used = std::collections::HashSet::new();
    for (i, cell) in row.iter().enumerate() {
        let f = fold(cell);
        if f.is_empty() { continue; }
        for (a, k) in &aliases {
            if used.contains(k) { continue; }
            if f == *a || (a.len() > 3 && f.contains(a)) || (f.len() > 3 && a.contains(f.as_str()) && f.len() + 2 >= a.len()) {
                out.insert(i, *k);
                used.insert(*k);
                break;
            }
        }
    }
    out
}

pub fn match_status(s: &str) -> String {
    let f = fold(s);
    const T: &[(&str, &str)] = &[("bo sung", "Chờ bổ sung"), ("tham dinh", "Đang thẩm định"), ("dang xu ly", "Đang thẩm định"), ("dang giai quyet", "Đang thẩm định"),
        ("trinh", "Trình ký"), ("tu choi", "Từ chối"), ("khong chap", "Từ chối"), ("rut", "Rút hồ sơ"), ("da cap", "Đã cấp phép"), ("hoan thanh", "Đã cấp phép"),
        ("da tra", "Đã cấp phép"), ("da giai quyet", "Đã cấp phép"), ("moi", "Mới tiếp nhận"), ("tiep nhan", "Mới tiếp nhận")];
    T.iter().find(|(k, _)| f.contains(k)).map(|(_, v)| v.to_string()).unwrap_or_else(|| if s.trim().is_empty() { TRANG_THAI[0].into() } else { s.trim().into() })
}
