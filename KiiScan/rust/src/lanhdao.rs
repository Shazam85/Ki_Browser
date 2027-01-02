//! Báo cáo lãnh đạo: tình hình, kết quả giải quyết hồ sơ (kỳ trước chuyển qua, mới tiếp nhận, trực tuyến,
//! trước hạn / đúng hạn / quá hạn, đang giải quyết), theo lĩnh vực, theo cán bộ, cảnh báo, văn bản trong kỳ.
use crate::config::{resolve, Config};
use crate::db::Db;
use crate::hoso::{is_done, label, vn, CanhBao, HoSo, Store, Tt, FIELDS};
use crate::report::{collect, md_table, output_name, pdf_options, s, write_outputs, WriteReq};
use crate::timeutil as tu;
use crate::xlsxw::Book;
use chrono::NaiveDate;
use serde_json::{json, Map, Value};
use std::path::{Path, PathBuf};

pub const COLS_KQ: [&str; 12] = ["Tổng số nhận", "Kỳ trước chuyển qua", "Mới tiếp nhận", "Trong đó trực tuyến", "Đã giải quyết", "Trước hạn",
    "Đúng hạn", "Quá hạn", "Đang giải quyết", "Còn trong hạn", "Đã quá hạn", "Tỷ lệ đúng hạn"];

#[derive(Default, Clone, Copy, Debug)]
pub struct Kq {
    pub tong: i64, pub ky_truoc: i64, pub moi: i64, pub truc_tuyen: i64, pub da_gq: i64, pub truoc_han: i64,
    pub dung_han: i64, pub qua_han: i64, pub dang_gq: i64, pub trong_han: i64, pub dang_qua_han: i64,
}

impl Kq {
    fn add(&mut self, o: &Kq) {
        self.tong += o.tong; self.ky_truoc += o.ky_truoc; self.moi += o.moi; self.truc_tuyen += o.truc_tuyen; self.da_gq += o.da_gq;
        self.truoc_han += o.truoc_han; self.dung_han += o.dung_han; self.qua_han += o.qua_han; self.dang_gq += o.dang_gq;
        self.trong_han += o.trong_han; self.dang_qua_han += o.dang_qua_han;
    }
    pub fn rate(&self) -> String {
        if self.da_gq == 0 { "—".into() } else { format!("{:.1}%", (self.truoc_han + self.dung_han) as f64 * 100.0 / self.da_gq as f64) }
    }
    pub fn row(&self, name: &str) -> Vec<Value> {
        let mut v = vec![s(name)];
        v.extend([self.tong, self.ky_truoc, self.moi, self.truc_tuyen, self.da_gq, self.truoc_han, self.dung_han, self.qua_han, self.dang_gq, self.trong_han, self.dang_qua_han].map(Value::from));
        v.push(s(&self.rate()));
        v
    }
}

pub struct ThongKe {
    pub tong: Kq,
    pub by_lv: Vec<(String, Kq)>,
    pub by_cb: Vec<(String, Kq)>,
    pub da_cap: Vec<HoSo>,
}

fn bucket(v: &mut Vec<(String, Kq)>, key: &str, c: &Kq) {
    match v.iter_mut().find(|x| x.0 == key) {
        Some(x) => x.1.add(c),
        None => { let mut k = Kq::default(); k.add(c); v.push((key.to_string(), k)) }
    }
}

pub fn thong_ke(store: &Store, start: NaiveDate, end: NaiveDate, today: NaiveDate) -> ThongKe {
    let reference = today.min(end);
    let mut t = ThongKe { tong: Kq::default(), by_lv: vec![], by_cb: vec![], da_cap: vec![] };
    let mut all = store.all();
    all.reverse(); // theo thứ tự nhận cũ -> mới cho bảng ổn định
    for r in all {
        let Some(nhan) = r.d("ngay_nhan") else { continue };
        if nhan > end { continue; }
        let xong = if is_done(r.g("trang_thai")) { r.d("ngay_hoan_thanh") } else { None };
        if matches!(xong, Some(x) if x < start) { continue; }
        let mut c = Kq { tong: 1, ..Default::default() };
        if nhan < start { c.ky_truoc = 1 } else {
            c.moi = 1;
            if r.g("kenh").to_lowercase().starts_with("trực tuyến") { c.truc_tuyen = 1; }
        }
        match xong {
            Some(x) if x <= end => {
                c.da_gq = 1;
                match store.tinh_trang(&r, end).code {
                    Tt::TruocHan => c.truoc_han = 1,
                    Tt::DungHan => c.dung_han = 1,
                    _ => c.qua_han = 1,
                }
                if r.g("trang_thai") == "Đã cấp phép" { t.da_cap.push(r.clone()); }
            }
            _ => {
                c.dang_gq = 1;
                match r.d("han_xl") {
                    Some(h) if h < reference && r.g("trang_thai") != "Chờ bổ sung" => c.dang_qua_han = 1,
                    _ => c.trong_han = 1,
                }
            }
        }
        bucket(&mut t.by_lv, if r.g("linh_vuc").is_empty() { "(Chưa phân loại)" } else { r.g("linh_vuc") }, &c);
        bucket(&mut t.by_cb, if r.g("can_bo").is_empty() { "(Chưa giao)" } else { r.g("can_bo") }, &c);
        t.tong.add(&c);
    }
    t
}

pub const HS_HEAD: [&str; 7] = ["Mã hồ sơ", "Tổ chức / DN", "Thủ tục", "Cán bộ", "Ngày nhận", "Hạn xử lý", "Tình trạng"];

fn hs_line(r: &HoSo, st: &str) -> Vec<Value> {
    vec![s(r.g("ma_ho_so")), s(r.g("doanh_nghiep")), s(r.g("thu_tuc")), s(r.g("can_bo")), s(&vn(r.g("ngay_nhan"))), s(&vn(r.g("han_xl"))), s(st)]
}

pub struct VanBan {
    pub name: String,
    pub path: String,
    pub meta: Map<String, Value>,
}

pub struct LdCtx {
    pub title: String,
    pub label: String,
    pub start: NaiveDate,
    pub end: NaiveDate,
    pub reference: NaiveDate,
    pub tk: ThongKe,
    pub cb: CanhBao,
    pub so_moi_file: usize,
    pub so_sua_file: usize,
    pub van_ban: Vec<VanBan>,
    pub mat_khan: Vec<usize>,
    pub lv_vb: Vec<(String, i64)>,
    pub ngay_lap: String,
    pub don_vi: String,
}

pub fn build_context(cfg: &Config, db: &Db, kind: &str, start: Option<NaiveDate>, end: Option<NaiveDate>, today: NaiveDate) -> LdCtx {
    let (start, end) = tu::period_range(kind, if kind == "range" { None } else { start.or(Some(today)) }, start, end);
    let store = Store::new(db, cfg);
    let reference = today.min(end);
    let tk = thong_ke(&store, start, end, today);
    let cb = store.canh_bao(reference);
    let c = collect(cfg, db, start, end);
    let mut van_ban = vec![];
    let mut mat_khan = vec![];
    let mut lv: Vec<(String, i64)> = vec![];
    for (rec, _) in c.created.iter().chain(c.modified.iter()) {
        let meta: Map<String, Value> = rec.meta.as_deref().and_then(|m| serde_json::from_str(m).ok()).unwrap_or_default();
        let g = |k: &str| meta.get(k).and_then(|v| v.as_str()).unwrap_or("").to_string();
        for l in g("linh_vuc").split(", ").filter(|x| !x.is_empty()) {
            match lv.iter_mut().find(|x| x.0 == l) { Some(x) => x.1 += 1, None => lv.push((l.to_string(), 1)) }
        }
        let mk = !g("do_mat").is_empty() || !g("do_khan").is_empty();
        if !g("so_ky_hieu").is_empty() || !g("loai_van_ban").is_empty() || mk {
            if mk { mat_khan.push(van_ban.len()); }
            van_ban.push(VanBan { name: rec.name.clone(), path: rec.path.clone(), meta });
        }
    }
    lv.sort_by(|a, b| b.1.cmp(&a.1));
    let now = chrono::Local::now();
    LdCtx {
        title: cfg.s_or("hoso.tieu_de_bao_cao", "BÁO CÁO TÌNH HÌNH, KẾT QUẢ GIẢI QUYẾT HỒ SƠ"),
        label: tu::period_label(start, end), start, end, reference, tk, cb,
        so_moi_file: c.created.len(), so_sua_file: c.modified.len(), van_ban, mat_khan, lv_vb: lv,
        ngay_lap: format!("{}, {}", tu::vn_full(now.date_naive()), now.format("%H:%M")), don_vi: cfg.s("report.department"),
    }
}

fn kq_head(first: &str) -> Vec<String> {
    std::iter::once(first.to_string()).chain(COLS_KQ.iter().map(|x| x.to_string())).collect()
}

pub fn to_markdown(x: &LdCtx) -> String {
    let t = &x.tk.tong;
    let mut o = vec![format!("# {}", x.title), String::new()];
    if !x.don_vi.is_empty() { o.push(format!("**Đơn vị:** {}  ", x.don_vi)); }
    o.push(format!("**Kỳ báo cáo:** {}  ", x.label));
    o.push(format!("**Ngày lập:** {}", x.ngay_lap));
    o.push(String::new());
    let kv = |a: &str, b: String| vec![s(a), s(&b)];
    o.push("## I. Số liệu chính".into());
    o.push(String::new());
    o.push(md_table(&["Chỉ tiêu".into(), "Số lượng".into()], &[
        kv("Tổng số hồ sơ nhận giải quyết", t.tong.to_string()), kv("— Kỳ trước chuyển qua", t.ky_truoc.to_string()),
        kv("— Mới tiếp nhận trong kỳ", t.moi.to_string()), kv("— — trong đó nộp trực tuyến", t.truc_tuyen.to_string()),
        kv("Đã giải quyết", t.da_gq.to_string()), kv("— Trước hạn", t.truoc_han.to_string()), kv("— Đúng hạn", t.dung_han.to_string()),
        kv("— Quá hạn", t.qua_han.to_string()), kv("Đang giải quyết", t.dang_gq.to_string()), kv("— Còn trong hạn", t.trong_han.to_string()),
        kv("— Đã quá hạn", t.dang_qua_han.to_string()), kv("**Tỷ lệ giải quyết đúng hạn**", format!("**{}**", t.rate())),
        kv("Giấy phép / GCN đã cấp trong kỳ", x.tk.da_cap.len().to_string())]));
    o.push(String::new());
    o.push("## II. Kết quả theo lĩnh vực".into());
    o.push(String::new());
    if x.tk.by_lv.is_empty() { o.push("Không có hồ sơ trong kỳ.".into()) } else {
        let mut rows: Vec<Vec<Value>> = x.tk.by_lv.iter().map(|(k, v)| v.row(k)).collect();
        rows.push(t.row("**Tổng cộng**"));
        o.push(md_table(&kq_head("Lĩnh vực"), &rows));
    }
    o.push(String::new());
    o.push("## III. Kết quả theo cán bộ thụ lý".into());
    o.push(String::new());
    if x.tk.by_cb.is_empty() { o.push("Không có hồ sơ trong kỳ.".into()) } else {
        o.push(md_table(&kq_head("Cán bộ"), &x.tk.by_cb.iter().map(|(k, v)| v.row(k)).collect::<Vec<_>>()));
    }
    o.push(String::new());
    o.push(format!("## IV. Cảnh báo cần chỉ đạo (tính đến {})", tu::fmt_date(x.reference)));
    o.push(String::new());
    let head: Vec<String> = HS_HEAD.iter().map(|h| h.to_string()).collect();
    for (title, list) in [("Hồ sơ đã quá hạn", &x.cb.qua_han), ("Hồ sơ đến hạn hôm nay", &x.cb.hom_nay), ("Hồ sơ sắp đến hạn", &x.cb.sap_han), ("Hồ sơ đang chờ doanh nghiệp bổ sung", &x.cb.cho_bo_sung)] {
        o.push(format!("### {title} ({})", list.len()));
        o.push(String::new());
        o.push(if list.is_empty() { "Không có.".into() } else { md_table(&head, &list.iter().map(|(r, l)| hs_line(r, l)).collect::<Vec<_>>()) });
        o.push(String::new());
    }
    o.push(format!("### Giấy phép sắp hết hiệu lực / đã hết hiệu lực ({})", x.cb.gp.len()));
    o.push(String::new());
    o.push(if x.cb.gp.is_empty() { "Không có.".into() } else {
        md_table(&["Mã hồ sơ", "Tổ chức / DN", "Số giấy phép", "Hiệu lực đến", "Còn lại"].map(String::from),
            &x.cb.gp.iter().map(|(r, d)| vec![s(r.g("ma_ho_so")), s(r.g("doanh_nghiep")), s(r.g("so_giay_phep")), s(&vn(r.g("han_giay_phep"))),
                s(&if *d >= 0 { format!("{d} ngày") } else { format!("Đã hết hạn {} ngày", -d) })]).collect::<Vec<_>>())
    });
    o.push(String::new());
    if !x.tk.da_cap.is_empty() {
        o.push(format!("## V. Giấy phép / GCN đã cấp trong kỳ ({})", x.tk.da_cap.len()));
        o.push(String::new());
        o.push(md_table(&["Mã hồ sơ", "Tổ chức / DN", "Thủ tục", "Số giấy phép", "Ngày cấp", "Hiệu lực đến"].map(String::from),
            &x.tk.da_cap.iter().map(|r| vec![s(r.g("ma_ho_so")), s(r.g("doanh_nghiep")), s(r.g("thu_tuc")), s(r.g("so_giay_phep")), s(&vn(r.g("ngay_cap"))), s(&vn(r.g("han_giay_phep")))]).collect::<Vec<_>>()));
        o.push(String::new());
    }
    o.push("## VI. Văn bản, tài liệu trong kỳ".into());
    o.push(String::new());
    let so_vb = x.van_ban.iter().filter(|v| v.meta.contains_key("so_ky_hieu") || v.meta.contains_key("loai_van_ban")).count();
    o.push(format!("- File tạo mới: **{}**, chỉnh sửa: **{}**; nhận diện được **{}** văn bản hành chính (có số / ký hiệu).", x.so_moi_file, x.so_sua_file, so_vb));
    o.push(String::new());
    if !x.lv_vb.is_empty() {
        o.push(md_table(&["Lĩnh vực".into(), "Số văn bản / tài liệu".into()], &x.lv_vb.iter().map(|(k, n)| vec![s(k), json!(n)]).collect::<Vec<_>>()));
        o.push(String::new());
    }
    let m = |v: &VanBan, k: &str| v.meta.get(k).cloned().unwrap_or(s(""));
    if !x.mat_khan.is_empty() {
        o.push(format!("**Văn bản MẬT / KHẨN cần lưu ý ({}):**", x.mat_khan.len()));
        o.push(String::new());
        o.push(md_table(&["Số / ký hiệu", "Trích yếu", "Độ mật", "Độ khẩn", "File"].map(String::from),
            &x.mat_khan.iter().map(|i| { let v = &x.van_ban[*i]; vec![m(v, "so_ky_hieu"), m(v, "trich_yeu"), m(v, "do_mat"), m(v, "do_khan"), s(&v.name)] }).collect::<Vec<_>>()));
        o.push(String::new());
    }
    if so_vb > 0 {
        o.push("**Sổ văn bản nhận diện tự động:**".into());
        o.push(String::new());
        o.push(md_table(&["Số / ký hiệu", "Ngày", "Loại", "Cơ quan ban hành", "Trích yếu", "Lĩnh vực"].map(String::from),
            &x.van_ban.iter().filter(|v| v.meta.contains_key("so_ky_hieu") || v.meta.contains_key("loai_van_ban")).take(200)
                .map(|v| vec![m(v, "so_ky_hieu"), m(v, "ngay_ban_hanh"), m(v, "loai_van_ban"), m(v, "co_quan"), m(v, "trich_yeu"), m(v, "linh_vuc")]).collect::<Vec<_>>()));
        o.push(String::new());
    }
    o.push("## VII. Đề xuất, kiến nghị".into());
    o.push(String::new());
    o.push("- …".into());
    o.push(String::new());
    o.push("*Báo cáo được tạo tự động bởi KiiScan.*".into());
    o.join("\n")
}

fn widths_hs() -> Vec<f64> {
    let mut w = vec![6.0];
    w.extend(FIELDS.iter().filter(|f| f.0 != "thu_muc").map(|f| (f.2 as f64 * 12.0).min(40.0)));
    w.push(24.0);
    w
}

pub fn workbook<'a>(cfg: &'a Config, db: &'a Db, x: &'a LdCtx) -> impl Fn(&Path) -> Result<(), String> + 'a {
    move |path: &Path| {
        let store = Store::new(db, cfg);
        let mut b = Book::new(&cfg.s_or("report.accent_color", "#1F3864"));
        {
            let mut sh = b.sheet("Tổng hợp");
            sh.title(&x.title);
            sh.kv("Kỳ báo cáo", &x.label);
            if !x.don_vi.is_empty() { sh.kv("Đơn vị", &x.don_vi); }
            sh.kv("Ngày lập", &x.ngay_lap);
            sh.blank();
            let mut w = vec![22.0];
            w.extend([12.0; 12]);
            sh.table(&kq_head("Phạm vi"), &[x.tk.tong.row("Toàn đơn vị")], &w, false);
        }
        let mut w = vec![34.0];
        w.extend([12.0; 12]);
        let mut rows: Vec<Vec<Value>> = x.tk.by_lv.iter().map(|(k, v)| v.row(k)).collect();
        rows.push(x.tk.tong.row("Tổng cộng"));
        b.sheet("Theo lĩnh vực").table(&kq_head("Lĩnh vực"), &rows, &w, true);
        b.sheet("Theo cán bộ").table(&kq_head("Cán bộ"), &x.tk.by_cb.iter().map(|(k, v)| v.row(k)).collect::<Vec<_>>(), &w, true);
        let warn: Vec<Vec<Value>> = [&x.cb.qua_han, &x.cb.hom_nay, &x.cb.sap_han, &x.cb.cho_bo_sung].iter().flat_map(|l| l.iter().map(|(r, t)| hs_line(r, t))).collect();
        b.sheet("Cảnh báo").table(&HS_HEAD.map(String::from), &warn, &[18.0, 34.0, 40.0, 18.0, 12.0, 12.0, 26.0], true);
        b.sheet("GP sắp hết hạn").table(&["Mã hồ sơ", "Tổ chức / DN", "Số giấy phép", "Hiệu lực đến", "Còn (ngày)"].map(String::from),
            &x.cb.gp.iter().map(|(r, d)| vec![s(r.g("ma_ho_so")), s(r.g("doanh_nghiep")), s(r.g("so_giay_phep")), s(&vn(r.g("han_giay_phep"))), json!(d)]).collect::<Vec<_>>(),
            &[18.0, 34.0, 20.0, 14.0, 12.0], true);
        let (h, d) = store.export_rows(&store.all(), x.reference);
        b.sheet("Danh sách hồ sơ").table(&h, &d.iter().map(|r| crate::report::cells_to_values(r)).collect::<Vec<_>>(), &widths_hs(), true);
        if !x.van_ban.is_empty() {
            let m = |v: &VanBan, k: &str| v.meta.get(k).cloned().unwrap_or(s(""));
            b.sheet("Sổ văn bản").table(&["STT", "Số / ký hiệu", "Ngày ban hành", "Loại", "Cơ quan ban hành", "Trích yếu", "Độ mật", "Độ khẩn", "Lĩnh vực", "Mã số DN", "File", "Đường dẫn"].map(String::from),
                &x.van_ban.iter().enumerate().map(|(i, v)| vec![json!(i + 1), m(v, "so_ky_hieu"), m(v, "ngay_ban_hanh"), m(v, "loai_van_ban"), m(v, "co_quan"), m(v, "trich_yeu"),
                    m(v, "do_mat"), m(v, "do_khan"), m(v, "linh_vuc"), m(v, "ma_so_dn"), s(&v.name), s(&v.path)]).collect::<Vec<_>>(),
                &[6.0, 18.0, 13.0, 14.0, 30.0, 50.0, 9.0, 10.0, 26.0, 14.0, 30.0, 50.0], true);
        }
        b.save(path)
    }
}

pub struct LdResult {
    pub paths: Vec<PathBuf>,
    pub warnings: Vec<String>,
    pub summary: String,
    pub markdown: String,
}

pub fn build(cfg: &Config, db: &Db, kind: &str, start: Option<NaiveDate>, end: Option<NaiveDate>, formats: Option<Vec<String>>, today: NaiveDate) -> Result<LdResult, String> {
    let x = build_context(cfg, db, kind, start, end, today);
    let md = to_markdown(&x);
    let kieu = match kind { "day" => "Ngay", "week" | "last_week" => "Tuan", "month" | "last_month" => "Thang", _ => "GiaiDoan" };
    let base = output_name(&cfg.s("hoso.name_pattern"), kieu, x.start, x.end, "BaoCaoLanhDao_{kieu}_{nam}-W{tuan:02d}_{tu}_den_{den}");
    let formats: Vec<String> = formats.unwrap_or_else(|| { let f = cfg.strs("hoso.formats"); if f.is_empty() { vec!["xlsx".into(), "docx".into(), "pdf".into()] } else { f } })
        .into_iter().filter(|f| f != "csv").collect();
    let mut po = pdf_options(cfg, None, &format!("{} — lập lúc {}", x.title, chrono::Local::now().format("%d/%m/%Y %H:%M")));
    po.landscape = true;
    let (paths, warnings) = write_outputs(WriteReq { md: &md, title: &x.title, out_dir: resolve(&cfg.s_or("hoso.output_dir", "reports")), base, formats,
        overwrite: true, csv: None, xlsx: Some(Box::new(workbook(cfg, db, &x))), pdf: po, docx_font: crate::report::docx_font(cfg) })?;
    let t = x.tk.tong;
    let summary = format!("Kỳ: {} — nhận {} hồ sơ, đã giải quyết {} (đúng hạn {}), đang giải quyết {} ({} quá hạn)", x.label, t.tong, t.da_gq, t.rate(), t.dang_gq, t.dang_qua_han);
    crate::log::info(&format!("Đã lập báo cáo lãnh đạo {}: {}", x.label, paths.iter().map(|p| p.display().to_string()).collect::<Vec<_>>().join(", ")));
    Ok(LdResult { paths, warnings, summary, markdown: md })
}

pub fn export_list(cfg: &Config, db: &Db, rows: &[HoSo], formats: &[String], today: NaiveDate) -> Result<Vec<PathBuf>, String> {
    let store = Store::new(db, cfg);
    let (header, data) = store.export_rows(rows, today);
    let md = format!("# DANH SÁCH HỒ SƠ\n\nNgày xuất: {}\n\n{}\n", tu::vn_full(today), md_table(&header, &data.iter().map(|r| r.iter().map(|c| s(c)).collect()).collect::<Vec<_>>()));
    let mut po = pdf_options(cfg, None, "Danh sách hồ sơ");
    po.landscape = true;
    po.font_size = 8.0;
    let hh = header.clone();
    let dd = data.clone();
    let accent = cfg.s_or("report.accent_color", "#1F3864");
    let mk = move |p: &Path| {
        let mut b = Book::new(&accent);
        b.sheet("Hồ sơ").table(&hh, &dd.iter().map(|r| crate::report::cells_to_values(r)).collect::<Vec<_>>(), &widths_hs(), true);
        b.save(p)
    };
    let base = format!("DanhSachHoSo_{}", chrono::Local::now().format("%Y%m%d_%H%M%S"));
    write_outputs(WriteReq { md: &md, title: "Danh sách hồ sơ", out_dir: resolve(&cfg.s_or("hoso.output_dir", "reports")), base, formats: formats.to_vec(),
        overwrite: true, csv: None, xlsx: Some(Box::new(mk)), pdf: po, docx_font: crate::report::docx_font(cfg) }).map(|r| r.0)
}

pub fn canh_bao_text(cb: &CanhBao) -> String {
    let parts: Vec<String> = [(cb.qua_han.len(), "quá hạn"), (cb.hom_nay.len(), "đến hạn hôm nay"), (cb.sap_han.len(), "sắp đến hạn"),
        (cb.cho_bo_sung.len(), "chờ bổ sung"), (cb.gp.len(), "giấy phép sắp hết hiệu lực")].iter().filter(|x| x.0 > 0).map(|(n, l)| format!("{n} {l}")).collect();
    if parts.is_empty() { "Không có hồ sơ cần cảnh báo".into() } else { format!("Hồ sơ: {}", parts.join(", ")) }
}

#[allow(dead_code)]
pub fn field_label(k: &str) -> &'static str {
    label(k)
}
