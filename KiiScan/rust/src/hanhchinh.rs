//! Nhận diện văn bản hành chính (thể thức Nghị định 30/2020/NĐ-CP) + phân loại lĩnh vực.
use crate::config::Config;
use regex::Regex;
use serde_json::{Map, Value};
use std::sync::OnceLock;

const LOAI_VB: &[(&str, &str)] = &[
    ("NQ", "Nghị quyết"), ("QĐ", "Quyết định"), ("CT", "Chỉ thị"), ("QC", "Quy chế"), ("QYĐ", "Quy định"),
    ("TC", "Thông cáo"), ("TB", "Thông báo"), ("HD", "Hướng dẫn"), ("CTr", "Chương trình"), ("KH", "Kế hoạch"),
    ("PA", "Phương án"), ("ĐA", "Đề án"), ("DA", "Dự án"), ("BC", "Báo cáo"), ("BB", "Biên bản"),
    ("TTr", "Tờ trình"), ("HĐ", "Hợp đồng"), ("CV", "Công văn"), ("CĐ", "Công điện"), ("BGN", "Bản ghi nhớ"),
    ("BTT", "Bản thỏa thuận"), ("GUQ", "Giấy ủy quyền"), ("GM", "Giấy mời"), ("GGT", "Giấy giới thiệu"),
    ("GNP", "Giấy nghỉ phép"), ("PG", "Phiếu gửi"), ("PC", "Phiếu chuyển"), ("PB", "Phiếu báo"), ("TCV", "Thư công"),
    ("NĐ", "Nghị định"), ("TT", "Thông tư"), ("TTLT", "Thông tư liên tịch"), ("L", "Luật"), ("PL", "Pháp lệnh"),
    ("GP", "Giấy phép"), ("GCN", "Giấy chứng nhận"), ("GXN", "Giấy xác nhận"), ("GCNĐKĐT", "Giấy chứng nhận đăng ký đầu tư"),
    ("GCNĐKDN", "Giấy chứng nhận đăng ký doanh nghiệp"), ("QH", "Luật / Nghị quyết Quốc hội"),
];
const TEN_LOAI: &[&str] = &["NGHỊ QUYẾT", "QUYẾT ĐỊNH", "CHỈ THỊ", "THÔNG BÁO", "HƯỚNG DẪN", "KẾ HOẠCH", "BÁO CÁO",
    "BIÊN BẢN", "TỜ TRÌNH", "HỢP ĐỒNG", "CÔNG ĐIỆN", "GIẤY MỜI", "GIẤY PHÉP", "NGHỊ ĐỊNH", "THÔNG TƯ",
    "GIẤY CHỨNG NHẬN ĐĂNG KÝ ĐẦU TƯ", "GIẤY CHỨNG NHẬN ĐĂNG KÝ DOANH NGHIỆP", "GIẤY CHỨNG NHẬN", "GIẤY ỦY QUYỀN",
    "ĐỀ ÁN", "PHƯƠNG ÁN", "CHƯƠNG TRÌNH", "QUY CHẾ", "QUY ĐỊNH", "ĐƠN ĐỀ NGHỊ", "BẢN GHI NHỚ"];

pub const LINH_VUC: &[(&str, &[&str])] = &[
    ("Trung tâm tài chính quốc tế", &["trung tâm tài chính quốc tế", "tttc quốc tế", "international financial centre",
        "international financial center", "thành viên trung tâm", "cơ chế thử nghiệm", "sandbox",
        "cơ quan điều hành trung tâm", "cơ quan giám sát trung tâm"]),
    ("Đầu tư", &["đăng ký đầu tư", "chủ trương đầu tư", "dự án đầu tư", "nhà đầu tư", "vốn đầu tư",
        "giấy chứng nhận đăng ký đầu tư", "ưu đãi đầu tư", "đầu tư nước ngoài", "fdi", "ppp"]),
    ("Doanh nghiệp", &["đăng ký doanh nghiệp", "thành lập doanh nghiệp", "mã số doanh nghiệp", "vốn điều lệ",
        "điều lệ công ty", "công ty tnhh", "công ty cổ phần", "người đại diện theo pháp luật", "giải thể", "chi nhánh",
        "văn phòng đại diện", "hộ kinh doanh"]),
    ("Ngân hàng - Tín dụng", &["ngân hàng", "tổ chức tín dụng", "tín dụng", "cho vay", "ngoại hối", "tỷ giá"]),
    ("Chứng khoán - Trái phiếu", &["chứng khoán", "cổ phiếu", "trái phiếu", "niêm yết", "quỹ đầu tư", "phát hành"]),
    ("Bảo hiểm", &["bảo hiểm", "tái bảo hiểm"]),
    ("Tài sản số - Fintech", &["tài sản số", "tài sản mã hóa", "tiền mã hóa", "fintech", "blockchain", "ví điện tử",
        "thanh toán điện tử", "công nghệ tài chính"]),
    ("Thuế - Hải quan", &["thuế", "hải quan", "hoàn thuế", "mã số thuế"]),
    ("Xuất nhập khẩu - Logistics", &["xuất khẩu", "nhập khẩu", "logistics", "cảng", "kho ngoại quan", "khu phi thuế quan"]),
    ("Đất đai - Bất động sản", &["đất đai", "quyền sử dụng đất", "giao đất", "thuê đất", "bất động sản", "nhà ở", "định giá đất"]),
    ("Xây dựng - Quy hoạch", &["giấy phép xây dựng", "xây dựng", "quy hoạch", "công trình", "thẩm định thiết kế"]),
    ("Môi trường", &["môi trường", "đánh giá tác động môi trường", "giấy phép môi trường", "chất thải", "tín chỉ carbon"]),
    ("Lao động - Việc làm", &["giấy phép lao động", "người lao động nước ngoài", "lao động", "bảo hiểm xã hội", "tiền lương"]),
    ("Thương mại - Công thương", &["thương mại", "công thương", "bán lẻ", "nhượng quyền", "xúc tiến thương mại", "điện lực"]),
    ("Khoa học - Công nghệ", &["khoa học", "công nghệ", "chuyển đổi số", "sở hữu trí tuệ", "nhãn hiệu", "sáng chế"]),
    ("Y tế - Dược", &["y tế", "dược", "khám bệnh", "chữa bệnh", "trang thiết bị y tế"]),
    ("Giáo dục - Đào tạo", &["giáo dục", "đào tạo", "trường học", "cơ sở giáo dục"]),
    ("Văn hóa - Du lịch", &["du lịch", "lữ hành", "văn hóa", "lưu trú"]),
    ("Giao thông - Vận tải", &["giao thông", "vận tải", "đường bộ", "hàng không", "hàng hải"]),
    ("Nông nghiệp", &["nông nghiệp", "thủy sản", "lâm nghiệp", "chăn nuôi"]),
    ("Tổ chức - Cán bộ", &["tổ chức bộ máy", "cán bộ", "công chức", "viên chức", "biên chế", "bổ nhiệm", "thi đua"]),
    ("Tài chính - Ngân sách", &["ngân sách", "dự toán", "quyết toán", "tài sản công", "đầu tư công", "kinh phí"]),
];
const COQUAN_HINT: &[&str] = &["ỦY BAN", "UỶ BAN", "BỘ ", "SỞ ", "BAN ", "CỤC ", "TỔNG CỤC", "VĂN PHÒNG", "TRUNG TÂM",
    "CHÍNH PHỦ", "QUỐC HỘI", "NGÂN HÀNG", "HỘI ĐỒNG", "PHÒNG ", "CÔNG TY", "TẬP ĐOÀN", "CƠ QUAN", "UBND", "THANH TRA",
    "KHO BẠC", "TÒA ÁN", "VIỆN KIỂM SÁT", "ĐẠI HỌC"];

struct Rx {
    so: Regex, so_loose: Regex, ngay_chu: Regex, ngay_so: Regex, trich_yeu: Regex, vv: Regex, mst: Regex, han: Regex, tien: Regex,
}

fn rx() -> &'static Rx {
    static R: OnceLock<Rx> = OnceLock::new();
    R.get_or_init(|| Rx {
        so: Regex::new(r"(?:Số|SỐ|So)\s*[:.]?\s*(\d{1,6}(?:/\d{4})?/[A-ZĐa-zđ0-9][A-ZĐa-zđ0-9\-–/.&]*[A-ZĐa-zđ0-9])").unwrap(),
        so_loose: Regex::new(r"\b(\d{1,6}/(?:\d{4}/)?(?:[A-ZĐ]{1,10}[a-z]{0,2})(?:-[A-ZĐ0-9]{1,12}){0,4})\b").unwrap(),
        ngay_chu: Regex::new(r"(?i)ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})").unwrap(),
        ngay_so: Regex::new(r"(?i)ngày\s+(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})").unwrap(),
        trich_yeu: Regex::new(r"(?m)^\s*(?:V/v|Về việc|Về|V/V)\s*[:.]?\s*(.{5,250})$").unwrap(),
        vv: Regex::new(r"\b(?:V/v|V/V)\s*[:.]?\s*([^\n]{5,200})").unwrap(),
        mst: Regex::new(r"(?i)(?:mã số doanh nghiệp|mã số thuế|mã số dn|mst|msdn)\s*[:.]?\s*(\d{10}(?:-\d{3})?)").unwrap(),
        han: Regex::new(r"(?i)(?:trước ngày|chậm nhất (?:là )?ngày|hạn chót|thời hạn đến ngày|trước)\s+(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})").unwrap(),
        tien: Regex::new(r"(?i)(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*(nghìn tỷ đồng|tỷ đồng|triệu đồng|đồng|VNĐ|VND|USD|triệu USD|tỷ USD)").unwrap(),
    })
}

fn take_chars(s: &str, n: usize) -> &str {
    match s.char_indices().nth(n) { Some((i, _)) => &s[..i], None => s }
}

fn date_str(d: &str, m: &str, y: &str) -> String {
    match (d.parse::<u32>(), m.parse::<u32>(), y.parse::<u32>()) {
        (Ok(d), Ok(m), Ok(y)) if (1..=31).contains(&d) && (1..=12).contains(&m) && y > 1900 && y < 2200 => format!("{d:02}/{m:02}/{y}"),
        _ => String::new(),
    }
}

fn is_upper(s: &str) -> bool {
    s.chars().any(|c| c.is_uppercase()) && !s.chars().any(|c| c.is_lowercase())
}

fn capitalize(s: &str) -> String {
    let low = s.to_lowercase();
    let mut c = low.chars();
    match c.next() { Some(f) => f.to_uppercase().collect::<String>() + c.as_str(), None => String::new() }
}

fn loai_from_kh(kh: &str) -> String {
    for p in kh.split(['/', '-', '–']).skip(1) {
        if let Some((_, v)) = LOAI_VB.iter().find(|(k, _)| *k == p) {
            return v.to_string();
        }
    }
    String::new()
}

fn count(hay: &str, needle: &str) -> usize {
    if needle.is_empty() { 0 } else { hay.matches(needle).count() }
}

pub fn phan_loai_linh_vuc(text: &str, cfg: Option<&Config>, top: usize) -> Vec<String> {
    let custom: Vec<(String, Vec<String>)> = cfg.and_then(|c| c.get("linh_vuc")).and_then(|v| v.as_object())
        .map(|m| m.iter().map(|(k, v)| (k.clone(), v.as_array().map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect()).unwrap_or_default())).collect())
        .unwrap_or_default();
    let rules: Vec<(String, Vec<String>)> = if custom.is_empty() {
        LINH_VUC.iter().map(|(k, v)| (k.to_string(), v.iter().map(|s| s.to_string()).collect())).collect()
    } else { custom };
    let low = text.to_lowercase();
    let mut scores: Vec<(usize, String)> = rules.iter().filter_map(|(lv, kws)| {
        let mut s: usize = kws.iter().map(|k| count(&low, &k.to_lowercase()) * if k.chars().count() > 12 { 2 } else { 1 }).sum();
        s += 3 * count(&low, &lv.to_lowercase());
        if s > 0 { Some((s, lv.clone())) } else { None }
    }).collect();
    scores.sort_by(|a, b| b.cmp(a));
    let Some(best) = scores.first().map(|x| x.0) else { return vec![] };
    let thr = (best as f64 * 0.5).max(2.0);
    let out: Vec<String> = scores.iter().take(top).filter(|(s, _)| *s as f64 >= thr).map(|(_, l)| l.clone()).collect();
    if out.is_empty() { vec![scores[0].1.clone()] } else { out }
}

pub fn phan_tich(text: &str, name: &str, cfg: Option<&Config>) -> Map<String, Value> {
    let r = rx();
    let head = take_chars(text, 4000);
    let lines: Vec<&str> = head.lines().map(|l| l.trim()).filter(|l| !l.is_empty()).collect();
    let mut out: Vec<(&str, String)> = vec![];
    let get = |o: &Vec<(&str, String)>, k: &str| o.iter().find(|x| x.0 == k).map(|x| x.1.clone()).unwrap_or_default();

    let name_slash = name.replace('_', "/");
    let m = r.so.captures(head).or_else(|| r.so_loose.captures(head)).or_else(|| r.so_loose.captures(&name_slash));
    if let Some(c) = m {
        let kh = c[1].trim_end_matches('.').to_string();
        out.push(("loai_van_ban", loai_from_kh(&kh)));
        out.push(("so_ky_hieu", kh));
    }
    if get(&out, "loai_van_ban").is_empty() {
        'outer: for ln in lines.iter().take(25) {
            let up = ln.to_uppercase();
            for t in TEN_LOAI {
                let (ll, tl) = (ln.chars().count(), t.chars().count());
                if up.starts_with(t) && ll < tl + 40 && (*ln == up || is_upper(ln) || ll <= tl + 2) {
                    out.retain(|x| x.0 != "loai_van_ban");
                    out.push(("loai_van_ban", capitalize(t)));
                    break 'outer;
                }
            }
        }
    }
    if let Some(c) = r.ngay_chu.captures(head).or_else(|| r.ngay_so.captures(head)) {
        out.push(("ngay_ban_hanh", date_str(&c[1], &c[2], &c[3])));
    }
    let mut co_quan: Vec<String> = vec![];
    for ln in lines.iter().take(8) {
        let up = ln.to_uppercase();
        if up.contains("CỘNG HÒA") || up.contains("CỘNG HOÀ") || up.contains("ĐỘC LẬP") || up.starts_with("SỐ") {
            if !co_quan.is_empty() { break; }
            continue;
        }
        if is_upper(ln) && (!co_quan.is_empty() || COQUAN_HINT.iter().any(|h| up.starts_with(h) || up.contains(h))) {
            let v = ln.split("  ").next().unwrap_or("").trim().to_string();
            if !co_quan.contains(&v) { co_quan.push(v); }
        } else if !co_quan.is_empty() {
            break;
        }
        if co_quan.len() >= 3 { break; }
    }
    if !co_quan.is_empty() {
        out.push(("co_quan", co_quan.join(" – ")));
    }
    let ty = r.trich_yeu.captures(head);
    let vv = if ty.is_none() { r.vv.captures(head) } else { None };
    if let Some(c) = ty.as_ref().or(vv.as_ref()) {
        out.push(("trich_yeu", c[1].trim().trim_end_matches('.').to_string()));
        if vv.is_some() && get(&out, "loai_van_ban").is_empty() {
            out.retain(|x| x.0 != "loai_van_ban");
            out.push(("loai_van_ban", "Công văn".into()));
        }
    } else {
        let loai = get(&out, "loai_van_ban");
        if !loai.is_empty() {
            for (i, ln) in lines.iter().take(30).enumerate() {
                if ln.to_uppercase().starts_with(&loai.to_uppercase()) && i + 1 < lines.len() {
                    let nxt = lines[i + 1];
                    let n = nxt.chars().count();
                    let low = nxt.to_lowercase();
                    if n > 8 && n < 250 && !["căn cứ", "kính gửi", "số"].iter().any(|p| low.starts_with(p)) {
                        out.push(("trich_yeu", nxt.to_string()));
                    }
                    break;
                }
            }
        }
    }
    let up_lines: Vec<String> = lines.iter().take(40).map(|l| l.to_uppercase().trim_matches(|c| " *-:".contains(c)).to_string()).collect();
    let head_up = head.to_uppercase();
    for lvl in ["TUYỆT MẬT", "TỐI MẬT", "MẬT"] {
        if up_lines.iter().any(|l| l == lvl) || Regex::new(&format!(r"ĐỘ MẬT\s*:\s*{lvl}")).unwrap().is_match(&head_up) {
            out.push(("do_mat", capitalize(lvl)));
            break;
        }
    }
    for lvl in ["HỎA TỐC", "HOẢ TỐC", "THƯỢNG KHẨN", "KHẨN"] {
        if up_lines.iter().any(|l| l == lvl) || Regex::new(&format!(r"ĐỘ KHẨN\s*:\s*{lvl}")).unwrap().is_match(&head_up) {
            out.push(("do_khan", capitalize(&lvl.replace("HOẢ", "HỎA"))));
            break;
        }
    }
    let body = take_chars(text, 20000);
    if let Some(c) = r.mst.captures(body) { out.push(("ma_so_dn", c[1].to_string())); }
    if let Some(c) = r.han.captures(body) { out.push(("han_trong_vb", date_str(&c[1], &c[2], &c[3]))); }
    if let Some(c) = r.tien.captures(body) { out.push(("so_tien", format!("{} {}", &c[1], &c[2]))); }
    let top = cfg.map(|c| c.i("so_linh_vuc", 2)).unwrap_or(2).max(1) as usize;
    let lv = phan_loai_linh_vuc(&format!("{name}\n{}", take_chars(text, 30000)), cfg, top);
    if !lv.is_empty() { out.push(("linh_vuc", lv.join(", "))); }
    let mut m = Map::new();
    for (k, v) in out {
        if !v.is_empty() {
            m.insert(k.to_string(), Value::String(v));
        }
    }
    m
}

/// Bỏ dấu tiếng Việt, chữ thường, chỉ giữ a-z0-9 (so khớp tiêu đề cột khi nhập Excel).
pub fn fold(s: &str) -> String {
    const MAP: &[(&str, char)] = &[("àáảãạăằắẳẵặâầấẩẫậ", 'a'), ("èéẻẽẹêềếểễệ", 'e'), ("ìíỉĩị", 'i'),
        ("òóỏõọôồốổỗộơờớởỡợ", 'o'), ("ùúủũụưừứửữự", 'u'), ("ỳýỷỹỵ", 'y'), ("đ", 'd')];
    let mut out = String::new();
    let mut space = false;
    for c in s.to_lowercase().chars() {
        if ('\u{300}'..='\u{36f}').contains(&c) { continue; }
        let c = MAP.iter().find(|(set, _)| set.contains(c)).map(|(_, b)| *b).unwrap_or(c);
        if c.is_ascii_alphanumeric() {
            if space && !out.is_empty() { out.push(' '); }
            space = false;
            out.push(c);
        } else {
            space = true;
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    const QD: &str = "ỦY BAN NHÂN DÂN\nTHÀNH PHỐ ĐÀ NẴNG\nCỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\nĐộc lập - Tự do - Hạnh phúc\nSố: 1234/QĐ-UBND\nMẬT\nHỎA TỐC\nĐà Nẵng, ngày 15 tháng 3 năm 2026\nQUYẾT ĐỊNH\nVề việc cấp phép thành viên Trung tâm tài chính quốc tế cho Công ty TNHH Delta\nCăn cứ Nghị quyết số 222/2025/QH15; xét hồ sơ của Công ty TNHH Delta, mã số doanh nghiệp: 0401234567,\nvốn điều lệ 250 tỷ đồng. Thành viên Trung tâm tài chính quốc tế hoàn thành trước ngày 30/06/2026.\n";
    #[test]
    fn decision() {
        let m = phan_tich(QD, "qd.docx", None);
        let g = |k: &str| m.get(k).and_then(|v| v.as_str()).unwrap_or("").to_string();
        assert_eq!(g("so_ky_hieu"), "1234/QĐ-UBND");
        assert_eq!(g("loai_van_ban"), "Quyết định");
        assert_eq!(g("ngay_ban_hanh"), "15/03/2026");
        assert_eq!(g("co_quan"), "ỦY BAN NHÂN DÂN – THÀNH PHỐ ĐÀ NẴNG");
        assert!(g("trich_yeu").starts_with("cấp phép thành viên"));
        assert_eq!((g("do_mat"), g("do_khan")), ("Mật".into(), "Hỏa tốc".into()));
        assert_eq!((g("ma_so_dn"), g("han_trong_vb"), g("so_tien")), ("0401234567".into(), "30/06/2026".into(), "250 tỷ đồng".into()));
        assert!(g("linh_vuc").starts_with("Trung tâm tài chính quốc tế"));
        let m = phan_tich("Công văn số 56/SKHĐT-ĐKKD ngày 02/01/2026 V/v hướng dẫn đăng ký doanh nghiệp", "cv", None);
        assert_eq!(m.get("loai_van_ban").unwrap(), "Công văn");
        assert!(phan_tich("Danh sách mua văn phòng phẩm tháng này", "x", None).is_empty());
        assert_eq!(phan_loai_linh_vuc("Hồ sơ cấp giấy phép xây dựng công trình nhà xưởng", None, 2), vec!["Xây dựng - Quy hoạch"]);
        assert_eq!(fold("Ngày  Tiếp nhận (HS)"), "ngay tiep nhan hs");
    }
}
