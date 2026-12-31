"""Nhận diện văn bản hành chính (Nghị định 30/2020/NĐ-CP về công tác văn thư) và phân loại lĩnh vực.

Từ nội dung chữ của văn bản, lấy ra: số/ký hiệu, loại văn bản, ngày ban hành, cơ quan ban hành,
trích yếu, độ mật, độ khẩn, mã số doanh nghiệp, hạn xử lý ghi trong văn bản, số tiền / vốn, lĩnh vực.
Chỉ dùng biểu thức chính quy — chạy offline, nhanh.
"""
import re
import unicodedata

LOAI_VB = {  # chữ viết tắt trong ký hiệu -> tên loại văn bản
    "NQ": "Nghị quyết", "QĐ": "Quyết định", "CT": "Chỉ thị", "QC": "Quy chế", "QYĐ": "Quy định",
    "TC": "Thông cáo", "TB": "Thông báo", "HD": "Hướng dẫn", "CTr": "Chương trình", "KH": "Kế hoạch",
    "PA": "Phương án", "ĐA": "Đề án", "DA": "Dự án", "BC": "Báo cáo", "BB": "Biên bản",
    "TTr": "Tờ trình", "HĐ": "Hợp đồng", "CV": "Công văn", "CĐ": "Công điện", "BGN": "Bản ghi nhớ",
    "BTT": "Bản thỏa thuận", "GUQ": "Giấy ủy quyền", "GM": "Giấy mời", "GGT": "Giấy giới thiệu",
    "GNP": "Giấy nghỉ phép", "PG": "Phiếu gửi", "PC": "Phiếu chuyển", "PB": "Phiếu báo", "TCV": "Thư công",
    "NĐ": "Nghị định", "TT": "Thông tư", "TTLT": "Thông tư liên tịch", "L": "Luật", "PL": "Pháp lệnh",
    "GP": "Giấy phép", "GCN": "Giấy chứng nhận", "GXN": "Giấy xác nhận", "GCNĐKĐT": "Giấy chứng nhận đăng ký đầu tư",
    "GCNĐKDN": "Giấy chứng nhận đăng ký doanh nghiệp", "QH": "Luật / Nghị quyết Quốc hội",
}
TEN_LOAI = ["NGHỊ QUYẾT", "QUYẾT ĐỊNH", "CHỈ THỊ", "THÔNG BÁO", "HƯỚNG DẪN", "KẾ HOẠCH", "BÁO CÁO",
            "BIÊN BẢN", "TỜ TRÌNH", "HỢP ĐỒNG", "CÔNG ĐIỆN", "GIẤY MỜI", "GIẤY PHÉP", "NGHỊ ĐỊNH",
            "THÔNG TƯ", "GIẤY CHỨNG NHẬN ĐĂNG KÝ ĐẦU TƯ", "GIẤY CHỨNG NHẬN ĐĂNG KÝ DOANH NGHIỆP",
            "GIẤY CHỨNG NHẬN", "GIẤY ỦY QUYỀN", "ĐỀ ÁN", "PHƯƠNG ÁN", "CHƯƠNG TRÌNH", "QUY CHẾ",
            "QUY ĐỊNH", "ĐƠN ĐỀ NGHỊ", "BẢN GHI NHỚ"]

# Lĩnh vực -> từ khóa (chữ thường). Sửa / thêm trong Cài đặt: config["linh_vuc"].
LINH_VUC = {
    "Trung tâm tài chính quốc tế": ["trung tâm tài chính quốc tế", "tttc quốc tế", "international financial centre",
                                     "international financial center", "thành viên trung tâm", "cơ chế thử nghiệm",
                                     "sandbox", "cơ quan điều hành trung tâm", "cơ quan giám sát trung tâm"],
    "Đầu tư": ["đăng ký đầu tư", "chủ trương đầu tư", "dự án đầu tư", "nhà đầu tư", "vốn đầu tư",
               "giấy chứng nhận đăng ký đầu tư", "ưu đãi đầu tư", "đầu tư nước ngoài", "fdi", "ppp"],
    "Doanh nghiệp": ["đăng ký doanh nghiệp", "thành lập doanh nghiệp", "mã số doanh nghiệp", "vốn điều lệ",
                     "điều lệ công ty", "công ty tnhh", "công ty cổ phần", "người đại diện theo pháp luật",
                     "giải thể", "chi nhánh", "văn phòng đại diện", "hộ kinh doanh"],
    "Ngân hàng - Tín dụng": ["ngân hàng", "tổ chức tín dụng", "tín dụng", "cho vay", "ngoại hối", "tỷ giá"],
    "Chứng khoán - Trái phiếu": ["chứng khoán", "cổ phiếu", "trái phiếu", "niêm yết", "quỹ đầu tư", "phát hành"],
    "Bảo hiểm": ["bảo hiểm", "tái bảo hiểm"],
    "Tài sản số - Fintech": ["tài sản số", "tài sản mã hóa", "tiền mã hóa", "fintech", "blockchain",
                             "ví điện tử", "thanh toán điện tử", "công nghệ tài chính"],
    "Thuế - Hải quan": ["thuế", "hải quan", "hoàn thuế", "mã số thuế"],
    "Xuất nhập khẩu - Logistics": ["xuất khẩu", "nhập khẩu", "logistics", "cảng", "kho ngoại quan", "khu phi thuế quan"],
    "Đất đai - Bất động sản": ["đất đai", "quyền sử dụng đất", "giao đất", "thuê đất", "bất động sản", "nhà ở", "định giá đất"],
    "Xây dựng - Quy hoạch": ["giấy phép xây dựng", "xây dựng", "quy hoạch", "công trình", "thẩm định thiết kế"],
    "Môi trường": ["môi trường", "đánh giá tác động môi trường", "giấy phép môi trường", "chất thải", "tín chỉ carbon"],
    "Lao động - Việc làm": ["giấy phép lao động", "người lao động nước ngoài", "lao động", "bảo hiểm xã hội", "tiền lương"],
    "Thương mại - Công thương": ["thương mại", "công thương", "bán lẻ", "nhượng quyền", "xúc tiến thương mại", "điện lực"],
    "Khoa học - Công nghệ": ["khoa học", "công nghệ", "chuyển đổi số", "sở hữu trí tuệ", "nhãn hiệu", "sáng chế"],
    "Y tế - Dược": ["y tế", "dược", "khám bệnh", "chữa bệnh", "trang thiết bị y tế"],
    "Giáo dục - Đào tạo": ["giáo dục", "đào tạo", "trường học", "cơ sở giáo dục"],
    "Văn hóa - Du lịch": ["du lịch", "lữ hành", "văn hóa", "lưu trú"],
    "Giao thông - Vận tải": ["giao thông", "vận tải", "đường bộ", "hàng không", "hàng hải"],
    "Nông nghiệp": ["nông nghiệp", "thủy sản", "lâm nghiệp", "chăn nuôi"],
    "Tổ chức - Cán bộ": ["tổ chức bộ máy", "cán bộ", "công chức", "viên chức", "biên chế", "bổ nhiệm", "thi đua"],
    "Tài chính - Ngân sách": ["ngân sách", "dự toán", "quyết toán", "tài sản công", "đầu tư công", "kinh phí"],
}

_SO = re.compile(r"(?:Số|SỐ|So)\s*[:.]?\s*(\d{1,6}(?:/\d{4})?/[A-ZĐa-zđ0-9][A-ZĐa-zđ0-9\-–/.&]*[A-ZĐa-zđ0-9])")
_SO_LOOSE = re.compile(r"\b(\d{1,6}/(?:\d{4}/)?(?:[A-ZĐ]{1,10}[a-z]{0,2})(?:-[A-ZĐ0-9]{1,12}){0,4})\b")
_NGAY_CHU = re.compile(r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.I)
_NGAY_SO = re.compile(r"ngày\s+(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", re.I)
_TRICH_YEU = re.compile(r"^\s*(?:V/v|Về việc|Về|V/V)\s*[:.]?\s*(.{5,250})$", re.M)
_VV_INLINE = re.compile(r"\b(?:V/v|V/V)\s*[:.]?\s*([^\n]{5,200})")
_MST = re.compile(r"(?:mã số doanh nghiệp|mã số thuế|mã số dn|mst|msdn)\s*[:.]?\s*(\d{10}(?:-\d{3})?)", re.I)
_HAN = re.compile(r"(?:trước ngày|chậm nhất (?:là )?ngày|hạn chót|thời hạn đến ngày|trước)\s+(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", re.I)
_TIEN = re.compile(r"(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*(nghìn tỷ đồng|tỷ đồng|triệu đồng|đồng|VNĐ|VND|USD|triệu USD|tỷ USD)", re.I)
_COQUAN_HINT = ("ỦY BAN", "UỶ BAN", "BỘ ", "SỞ ", "BAN ", "CỤC ", "TỔNG CỤC", "VĂN PHÒNG", "TRUNG TÂM",
                "CHÍNH PHỦ", "QUỐC HỘI", "NGÂN HÀNG", "HỘI ĐỒNG", "PHÒNG ", "CÔNG TY", "TẬP ĐOÀN", "CƠ QUAN",
                "UBND", "THANH TRA", "KHO BẠC", "TÒA ÁN", "VIỆN KIỂM SÁT", "ĐẠI HỌC")


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn").replace("đ", "d")


def _date_str(d, m, y):
    try:
        d, m, y = int(d), int(m), int(y)
        if 1 <= d <= 31 and 1 <= m <= 12 and 1900 < y < 2200:
            return f"{d:02d}/{m:02d}/{y}"
    except ValueError:
        pass
    return ""


def _loai_from_kh(kh: str) -> str:
    parts = re.split(r"[/\-–]", kh)
    for p in parts[1:]:
        if p in LOAI_VB:
            return LOAI_VB[p]
    return ""


def phan_loai_linh_vuc(text: str, cfg: dict | None = None, top: int = 2) -> list:
    rules = (cfg or {}).get("linh_vuc") or LINH_VUC
    low = text.lower()
    scores = []
    for lv, kws in rules.items():
        s = sum(low.count(k.lower()) * (2 if len(k) > 12 else 1) for k in kws)
        s += 3 * low.count(lv.lower())
        if s:
            scores.append((s, lv))
    scores.sort(reverse=True)
    if not scores:
        return []
    best = scores[0][0]
    return [lv for s, lv in scores[:top] if s >= max(2, best * 0.5)] or [scores[0][1]]


def phan_tich(text: str, name: str = "", cfg: dict | None = None) -> dict:
    """Trả về dict các trường (chuỗi rỗng bị bỏ)."""
    text = text or ""
    head = text[:4000]
    lines = [ln.strip() for ln in head.splitlines() if ln.strip()]
    out = {}

    m = _SO.search(head) or _SO_LOOSE.search(head) or _SO_LOOSE.search(name.replace("_", "/"))
    if m:
        kh = m.group(1).rstrip(".")
        out["so_ky_hieu"] = kh
        out["loai_van_ban"] = _loai_from_kh(kh)
    if not out.get("loai_van_ban"):
        for ln in lines[:25]:
            up = ln.upper()
            for t in TEN_LOAI:
                if up.startswith(t) and len(ln) < len(t) + 40 and (ln == up or ln.isupper() or len(ln) <= len(t) + 2):
                    out["loai_van_ban"] = t.capitalize()
                    break
            if out.get("loai_van_ban"):
                break

    m = _NGAY_CHU.search(head) or _NGAY_SO.search(head)
    if m:
        out["ngay_ban_hanh"] = _date_str(*m.groups())

    co_quan = []
    for ln in lines[:8]:
        up = ln.upper()
        if "CỘNG HÒA" in up or "CỘNG HOÀ" in up or "ĐỘC LẬP" in up or up.startswith("SỐ"):
            if co_quan:
                break
            continue
        if ln.isupper() and (co_quan or any(up.startswith(h) or h in up for h in _COQUAN_HINT)):
            co_quan.append(ln.split("  ")[0].strip())
        elif co_quan:
            break
        if len(co_quan) >= 3:
            break
    if co_quan:
        out["co_quan"] = " – ".join(dict.fromkeys(co_quan))

    m = _TRICH_YEU.search(head)
    m2 = None if m else _VV_INLINE.search(head)
    if m or m2:
        out["trich_yeu"] = (m or m2).group(1).strip().rstrip(".")
        if m2 and not out.get("loai_van_ban"):
            out["loai_van_ban"] = "Công văn"
    elif out.get("loai_van_ban"):
        for i, ln in enumerate(lines[:30]):
            if ln.upper().startswith(out["loai_van_ban"].upper()) and i + 1 < len(lines):
                nxt = lines[i + 1]
                if 8 < len(nxt) < 250 and not nxt.lower().startswith(("căn cứ", "kính gửi", "số")):
                    out["trich_yeu"] = nxt
                break

    up_lines = {ln.upper().strip(" *-:") for ln in lines[:40]}
    for lvl in ("TUYỆT MẬT", "TỐI MẬT", "MẬT"):
        if lvl in up_lines or re.search(r"(?<![\wÀ-ỹ])(?:ĐỘ MẬT\s*:\s*)" + lvl, head.upper()):
            out["do_mat"] = lvl.capitalize()
            break
    for lvl in ("HỎA TỐC", "HOẢ TỐC", "THƯỢNG KHẨN", "KHẨN"):
        if lvl in up_lines or re.search(r"ĐỘ KHẨN\s*:\s*" + lvl, head.upper()):
            out["do_khan"] = lvl.replace("HOẢ", "HỎA").capitalize()
            break

    m = _MST.search(text[:20000])
    if m:
        out["ma_so_dn"] = m.group(1)
    m = _HAN.search(text[:20000])
    if m:
        out["han_trong_vb"] = _date_str(*m.groups())
    m = _TIEN.search(text[:20000])
    if m:
        out["so_tien"] = f"{m.group(1)} {m.group(2)}"

    lv = phan_loai_linh_vuc(name + "\n" + text[:30000], cfg, int((cfg or {}).get("so_linh_vuc", 2)))
    if lv:
        out["linh_vuc"] = ", ".join(lv)
    return {k: v for k, v in out.items() if v}


def fold(s: str) -> str:
    """Chuẩn hóa để so khớp không dấu (dùng khi nhập Excel)."""
    return re.sub(r"[^a-z0-9]+", " ", _fold(s or "")).strip()
