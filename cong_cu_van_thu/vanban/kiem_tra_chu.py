"""Kiểm tra nội dung chữ (dùng chung cho Word và Excel)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

from . import quy_dinh as qd

LOI = "LOI"
CANH_BAO = "CANH_BAO"
GOI_Y = "GOI_Y"
TEN_MUC = {LOI: "Lỗi", CANH_BAO: "Cảnh báo", GOI_Y: "Gợi ý"}


@dataclass
class Loi:
    muc: str
    nhom: str
    noi_dung: str
    vi_tri: list = field(default_factory=list)
    can_cu: str = ""

    def to_dict(self):
        return {"muc": self.muc, "ten_muc": TEN_MUC[self.muc], "nhom": self.nhom, "noi_dung": self.noi_dung,
                "vi_tri": self.vi_tri[:30], "so_vi_tri": len(self.vi_tri), "can_cu": self.can_cu}


class SoLoi:
    """Gom lỗi trùng nội dung để báo cáo gọn."""

    def __init__(self):
        self._ds: dict = {}

    def them(self, muc, nhom, noi_dung, vi_tri=None, can_cu=""):
        k = (muc, nhom, noi_dung)
        if k not in self._ds:
            self._ds[k] = Loi(muc, nhom, noi_dung, [], can_cu)
        if vi_tri and vi_tri not in self._ds[k].vi_tri:
            self._ds[k].vi_tri.append(vi_tri)

    def danh_sach(self):
        thu_tu = {LOI: 0, CANH_BAO: 1, GOI_Y: 2}
        return sorted(self._ds.values(), key=lambda x: thu_tu[x.muc])


def muc_doi_chieu(spec_doi_chieu: bool) -> str:
    return CANH_BAO if spec_doi_chieu else LOI


# ---------------------------------------------------------------------------

def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def co_to_hop(s: str) -> bool:
    """Có ký tự dấu tổ hợp (Unicode dựng sẵn chưa chuẩn hoá NFC)."""
    return s != nfc(s)


def la_quoc_hieu(s: str) -> bool:
    t = qd.chuan_hoa_so_sanh(s)
    return t.replace(" ", "") == qd.chuan_hoa_so_sanh(qd.QUOC_HIEU).replace(" ", "")


def la_tieu_ngu(s: str) -> bool:
    t = qd.chuan_hoa_so_sanh(s)
    return "ĐỘC LẬP" in t and "TỰ DO" in t and "HẠNH PHÚC" in t and len(t) < 45


def la_tieu_de_dang(s: str) -> bool:
    return qd.chuan_hoa_so_sanh(s) == qd.TIEU_DE_DANG


def kiem_quoc_hieu(s: str, so: SoLoi, vi_tri: str):
    s = nfc(s.strip())
    if s == qd.QUOC_HIEU:
        return
    if " ".join(s.split()) != s:
        so.them(CANH_BAO, "Quốc hiệu", "Quốc hiệu có khoảng trắng thừa.", vi_tri, "Nghị định 30/2020, Phụ lục I, Mục II.1")
    if s.upper() != s:
        so.them(LOI, "Quốc hiệu", "Quốc hiệu phải viết in hoa toàn bộ.", vi_tri, "Nghị định 30/2020, Phụ lục I, Mục II.1")
    elif "HOÀ" in s:
        so.them(GOI_Y, "Quốc hiệu", "Viết \"HÒA\" (dấu trên chữ o) theo đúng mẫu của Nghị định 30: "
                f"\"{qd.QUOC_HIEU}\".", vi_tri, "Nghị định 30/2020, Phụ lục I")
    elif qd.chuan_hoa_so_sanh(s) != qd.QUOC_HIEU:
        so.them(LOI, "Quốc hiệu", f"Quốc hiệu sai chữ. Đúng là: \"{qd.QUOC_HIEU}\".", vi_tri,
                "Nghị định 30/2020, Phụ lục I, Mục II.1")


def kiem_tieu_ngu(s: str, so: SoLoi, vi_tri: str):
    s = nfc(s.strip())
    if s == qd.TIEU_NGU:
        return
    cc = "Nghị định 30/2020, Phụ lục I, Mục II.1"
    if re.search(r"[–—‐‑−]", s):
        so.them(LOI, "Tiêu ngữ", "Tiêu ngữ dùng dấu gạch dài (–/—); phải dùng dấu gạch nối (-): "
                f"\"{qd.TIEU_NGU}\".", vi_tri, cc)
    if re.search(r"\S-|-\S", s):
        so.them(LOI, "Tiêu ngữ", "Giữa các cụm từ của Tiêu ngữ phải có gạch nối (-) và có cách chữ: "
                f"\"{qd.TIEU_NGU}\".", vi_tri, cc)
    if s.isupper():
        so.them(LOI, "Tiêu ngữ", "Tiêu ngữ trình bày bằng chữ in thường, chỉ viết hoa chữ cái đầu các cụm từ.",
                vi_tri, cc)
    chuan = re.sub(r"\s*[-–—‐‑−]\s*", " - ", " ".join(s.split()))
    if chuan != qd.TIEU_NGU and not s.isupper():
        so.them(LOI, "Tiêu ngữ", f"Tiêu ngữ sai chính tả/viết hoa. Đúng là: \"{qd.TIEU_NGU}\".", vi_tri, cc)


def kiem_tieu_de_dang(s: str, so: SoLoi, vi_tri: str):
    s = nfc(s.strip())
    if s != qd.TIEU_DE_DANG:
        so.them(LOI, "Tiêu đề", f"Tiêu đề phải là \"{qd.TIEU_DE_DANG}\" (in hoa).", vi_tri, "Hướng dẫn 05-HD/VPTW")


# --- Số, ký hiệu -------------------------------------------------------------

RE_SO_HC = re.compile(r"^\s*Số\s*(?P<colon>:?)\s*(?P<so>\d*)\s*(?P<sl>/)\s*(?P<kh>\S.*?)\s*$")
RE_SO_DANG = re.compile(r"^\s*Số\s*(?P<colon>:?)\s*(?P<so>\d*)\s*-\s*(?P<lt>[A-Za-zĐđ]+)\s*/\s*(?P<cq>\S.*?)\s*$")


def la_so_ky_hieu(s: str) -> bool:
    s = nfc(s.strip())
    return bool(re.match(r"^Số\s*:?\s*\d*\s*[/-]", s)) and len(s) < 60


def kiem_so_ky_hieu(s: str, bo: qd.BoQuyTac, so: SoLoi, vi_tri: str):
    """Trả về chữ viết tắt tên loại tìm được trong ký hiệu (hoặc "" nếu là công văn)."""
    s = nfc(s.strip())
    if bo.ma == "dang":
        cc = "Hướng dẫn 05-HD/VPTW (số và ký hiệu)"
        m = RE_SO_DANG.match(s)
        if not m:
            so.them(LOI, "Số, ký hiệu", "Số và ký hiệu văn bản của Đảng phải có dạng \"Số 05-NQ/TU\" "
                    "(số - chữ viết tắt tên loại / chữ viết tắt tên cơ quan).", vi_tri, cc)
            return None
        if m.group("colon"):
            so.them(LOI, "Số, ký hiệu", "Văn bản của Đảng: sau chữ \"Số\" không có dấu hai chấm (ví dụ \"Số 05-NQ/TU\").",
                    vi_tri, cc)
        _kiem_so(m.group("so"), so, vi_tri, cc)
        if re.search(r"\s", s[s.find(m.group("so")) if m.group("so") else 3:].strip()):
            so.them(LOI, "Số, ký hiệu", "Giữa số và ký hiệu, giữa các nhóm chữ viết tắt không được cách chữ.",
                    vi_tri, cc)
        lt = m.group("lt")
        if not bo.loai_theo_viet_tat(lt):
            so.them(CANH_BAO, "Số, ký hiệu", f"Chữ viết tắt tên loại \"{lt}\" không có trong bảng chữ viết tắt "
                    "văn bản của Đảng mà chương trình biết.", vi_tri, cc)
        return lt
    cc = "Nghị định 30/2020, Phụ lục I, Mục II.3"
    m = RE_SO_HC.match(s)
    if not m:
        so.them(LOI, "Số, ký hiệu", "Số, ký hiệu phải có dạng \"Số: 05/QĐ-UBND\" (hoặc \"Số: 05/UBND-VP\" với công văn).",
                vi_tri, cc)
        return None
    if not m.group("colon"):
        so.them(LOI, "Số, ký hiệu", "Sau chữ \"Số\" phải có dấu hai chấm (:).", vi_tri, cc)
    _kiem_so(m.group("so"), so, vi_tri, cc)
    kh = m.group("kh")
    if re.search(r"\s", kh) or re.search(r"\d\s+/|/\s+", s):
        so.them(LOI, "Số, ký hiệu", "Giữa số và ký hiệu có dấu gạch chéo (/), giữa các nhóm chữ viết tắt có gạch nối (-), "
                "không cách chữ.", vi_tri, cc)
    kh = kh.replace(" ", "")
    if re.search(r"[–—]", kh):
        so.them(LOI, "Số, ký hiệu", "Ký hiệu dùng dấu gạch dài; phải dùng gạch nối (-).", vi_tri, cc)
    nhom = re.split(r"[-–—]", kh)
    dau = nhom[0]
    lv = bo.loai_theo_viet_tat(dau)
    if lv is None and kh.upper() != kh:
        so.them(LOI, "Số, ký hiệu", "Ký hiệu văn bản phải viết in hoa (trừ chữ viết tắt tên loại theo Phụ lục III "
                "như \"CTr\", \"TTr\", \"QyĐ\", \"TTh\").", vi_tri, cc)
    return dau if lv else ""


def _kiem_so(so_str: str, so: SoLoi, vi_tri: str, cc: str):
    if not so_str:
        so.them(GOI_Y, "Số, ký hiệu", "Chưa có số văn bản (văn thư sẽ ghi số khi đăng ký phát hành).", vi_tri, cc)
        return
    n = int(so_str)
    if n < 10 and not so_str.startswith("0"):
        so.them(LOI, "Số, ký hiệu", f"Số nhỏ hơn 10 phải ghi thêm số 0 phía trước (\"0{n}\" thay vì \"{so_str}\").",
                vi_tri, cc)
    if n >= 10 and so_str.startswith("0"):
        so.them(CANH_BAO, "Số, ký hiệu", f"Chỉ số nhỏ hơn 10 mới thêm số 0 phía trước (\"{so_str}\" → \"{n}\").",
                vi_tri, cc)
    if n == 0:
        so.them(LOI, "Số, ký hiệu", "Số văn bản bắt đầu từ 01.", vi_tri, cc)


# --- Địa danh, ngày tháng ------------------------------------------------------

RE_NGAY = re.compile(
    r"^\s*(?P<dd>[^,]*?)\s*(?P<phay>,?)\s*ngày\s*(?P<ngay>\d*)\s*tháng\s*(?P<thang>\d*)\s*năm\s*(?P<nam>\d*)\s*(?P<cuoi>.*)$",
    re.IGNORECASE,
)


def la_dia_danh_ngay(s: str) -> bool:
    s = nfc(s.strip())
    return bool(re.search(r"^[^\d]{2,60}?ngày\s*\d*\s*tháng\s*\d*\s*năm\s*\d{0,4}\s*\.?\s*$", s, re.IGNORECASE)) \
        and len(s) < 90


def kiem_dia_danh_ngay(s: str, bo: qd.BoQuyTac, so: SoLoi, vi_tri: str):
    s = nfc(s.strip())
    cc = ("Nghị định 30/2020, Phụ lục I, Mục II.4" if bo.ma == "hanh_chinh"
          else "Hướng dẫn 05-HD/VPTW (địa điểm, ngày tháng năm)")
    m = RE_NGAY.match(s)
    if not m:
        so.them(LOI, "Địa danh, thời gian", "Phải có dạng \"Hà Nội, ngày 05 tháng 01 năm 2026\".", vi_tri, cc)
        return
    dd = m.group("dd")
    if not dd:
        so.them(LOI, "Địa danh, thời gian", "Thiếu địa danh trước ngày tháng.", vi_tri, cc)
    elif not dd[0].isupper():
        so.them(LOI, "Địa danh, thời gian", "Chữ cái đầu của địa danh phải viết hoa.", vi_tri, cc)
    if not m.group("phay"):
        so.them(LOI, "Địa danh, thời gian", "Sau địa danh phải có dấu phẩy (,).", vi_tri, cc)
    if re.search(r"\bNgày\b|\bTháng\b|\bNăm\b", s):
        so.them(LOI, "Địa danh, thời gian", "Các chữ \"ngày\", \"tháng\", \"năm\" viết thường.", vi_tri, cc)
    if m.group("cuoi").strip(" ."):
        so.them(CANH_BAO, "Địa danh, thời gian", "Có chữ thừa sau năm.", vi_tri, cc)
    elif m.group("cuoi").strip():
        so.them(LOI, "Địa danh, thời gian", "Không đặt dấu chấm sau năm ban hành.", vi_tri, cc)
    ng, th, nam = m.group("ngay"), m.group("thang"), m.group("nam")
    if ng:
        if int(ng) < 10 and len(ng) < 2:
            so.them(LOI, "Địa danh, thời gian", f"Ngày nhỏ hơn 10 phải ghi thêm số 0 phía trước (\"0{int(ng)}\").",
                    vi_tri, cc)
    if th:
        t = int(th)
        if t in (1, 2) and len(th) < 2:
            so.them(LOI, "Địa danh, thời gian", f"Tháng 1, 2 phải ghi thêm số 0 phía trước (\"0{t}\").", vi_tri, cc)
        if t >= 3 and th.startswith("0"):
            so.them(CANH_BAO, "Địa danh, thời gian", f"Chỉ tháng 1, 2 mới thêm số 0 (\"tháng {t}\" thay vì \"tháng {th}\").",
                    vi_tri, cc)
    if not nam or len(nam) != 4:
        so.them(LOI, "Địa danh, thời gian", "Năm phải ghi đủ 4 chữ số.", vi_tri, cc)
    if ng and th and nam and len(nam) == 4:
        try:
            date(int(nam), int(th), int(ng))
        except ValueError:
            so.them(LOI, "Địa danh, thời gian", f"Ngày tháng không tồn tại: {ng}/{th}/{nam}.", vi_tri, cc)


# --- Thẩm quyền ký -------------------------------------------------------------

TIEN_TO_KY = ("TM.", "KT.", "TL.", "TUQ.", "Q.", "T/M", "K/T", "T/L", "T/U")


def la_dong_tham_quyen(s: str) -> bool:
    s = nfc(s.strip())
    return bool(re.match(r"^(TM|KT|TL|TUQ|Q|T/M|K/T|T/L|T/U|K\.T|T\.M|T\.L)[.\s]", s)) and s.upper() == s


def kiem_tham_quyen(s: str, bo: qd.BoQuyTac, so: SoLoi, vi_tri: str):
    s = nfc(s.strip())
    cc = ("Nghị định 30/2020, Phụ lục I, Mục II.7" if bo.ma == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW (thể thức đề ký)")
    for sai, dung in bo.tham_quyen_sai.items():
        if s.startswith(sai) and not any(s.startswith(x) for x in bo.tham_quyen_ky):
            so.them(LOI, "Thẩm quyền ký", f"Viết \"{dung}\" thay cho \"{sai.strip()}\" "
                    f"({'văn bản hành chính' if bo.ma == 'hanh_chinh' else 'văn bản của Đảng'}).", vi_tri, cc)
            return
    m = re.match(r"^(TM|KT|TL|TUQ|Q)\.(\S)", s)
    if m and bo.ma == "hanh_chinh":
        so.them(LOI, "Thẩm quyền ký", f"Sau \"{m.group(1)}.\" phải có khoảng trắng.", vi_tri, cc)


# --- Nơi nhận -------------------------------------------------------------------

def kiem_noi_nhan(nhan: str, ds: list, bo: qd.BoQuyTac, so: SoLoi, vi_tri: str):
    cc = ("Nghị định 30/2020, Phụ lục I, Mục II.8" if bo.ma == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW (nơi nhận)")
    nhan = nfc(nhan.strip())
    if nhan != "Nơi nhận:":
        so.them(LOI, "Nơi nhận", "Ghi đúng \"Nơi nhận:\" (chữ N viết hoa, có dấu hai chấm).", vi_tri, cc)
    if not ds:
        so.them(LOI, "Nơi nhận", "Phần nơi nhận chưa có danh sách.", vi_tri, cc)
        return
    for i, d in enumerate(ds):
        d = nfc(d.strip())
        cuoi = i == len(ds) - 1
        if not d.startswith("-"):
            so.them(LOI, "Nơi nhận", "Mỗi nơi nhận một dòng, đầu dòng có gạch ngang (-) sát lề.", f"{vi_tri}: «{d[:40]}»", cc)
        elif re.match(r"^[-]\S", d):
            so.them(CANH_BAO, "Nơi nhận", "Sau gạch đầu dòng nên có một khoảng trắng.", f"{vi_tri}: «{d[:40]}»", cc)
        if re.match(r"^[–—•+*]", d):
            so.them(LOI, "Nơi nhận", "Đầu dòng nơi nhận dùng gạch nối (-), không dùng dấu gạch dài/chấm tròn.",
                    f"{vi_tri}: «{d[:40]}»", cc)
        if not cuoi and not d.endswith(";") and not d.endswith(":"):
            so.them(LOI, "Nơi nhận", "Cuối mỗi dòng nơi nhận có dấu chấm phẩy (;).", f"{vi_tri}: «{d[:40]}»", cc)
        if cuoi and not d.endswith("."):
            so.them(LOI, "Nơi nhận", "Dòng cuối cùng của nơi nhận kết thúc bằng dấu chấm (.).", f"{vi_tri}: «{d[:40]}»", cc)
    cuoi = nfc(ds[-1].strip())
    if bo.ma == "hanh_chinh":
        if not re.match(r"^-\s*Lưu\s*:\s*VT\b", cuoi):
            so.them(LOI, "Nơi nhận", "Dòng cuối của nơi nhận là \"- Lưu: VT, (đơn vị soạn thảo)...\".", vi_tri, cc)
    else:
        if not re.match(r"^-\s*Lưu\b", cuoi):
            so.them(CANH_BAO, "Nơi nhận", "Dòng cuối của nơi nhận là \"- Lưu ...\" (ví dụ \"- Lưu Văn phòng Tỉnh ủy.\").",
                    vi_tri, cc)


# --- Chữ, chính tả trình bày ----------------------------------------------------

_LOAI_VAN_BAN_VIEN_DAN = (
    "nghị định|thông tư|thông tư liên tịch|quyết định|nghị quyết|chỉ thị|công văn|kế hoạch|báo cáo|thông báo|"
    "hướng dẫn|tờ trình|quy định|quy chế|kết luận|thông tri|chương trình|đề án|công điện"
)
RE_VIEN_DAN_THUONG = re.compile(rf"(?<![\wÀ-ỹ])({_LOAI_VAN_BAN_VIEN_DAN}) số \d", re.IGNORECASE)
RE_DIEU_THUONG = re.compile(r"(?<![\wÀ-ỹ])điều \d+")
RE_CHUONG_THUONG = re.compile(r"(?<![\wÀ-ỹ])(chương|phần|mục) [IVXLC0-9]+\b")
RE_KHOAN_HOA = re.compile(r"(?<=[a-zà-ỹ,]) (Khoản|Điểm) (\d+|[a-zđ])\b")


def kiem_chu_noi_dung(s: str, so: SoLoi, vi_tri: str):
    """Kiểm tra trình bày chữ trong một đoạn nội dung."""
    if co_to_hop(s):
        so.them(CANH_BAO, "Bảng mã", "Chữ tiếng Việt dùng Unicode tổ hợp (dấu tách rời); nên chuẩn hoá về Unicode dựng sẵn "
                "(NFC) theo TCVN 6909:2001.", vi_tri, "Nghị định 30/2020, Phụ lục I, Mục I.3")
    s = nfc(s)
    if re.search(r"\S {2,}\S", s):
        so.them(CANH_BAO, "Trình bày chữ", "Có từ 2 khoảng trắng liền nhau.", vi_tri)
    if re.search(r"\s[,.;:!?](\s|$)", s) and not re.search(r"\s\.\.\.", s):
        so.them(CANH_BAO, "Trình bày chữ", "Có khoảng trắng trước dấu câu (, . ; : ! ?).", vi_tri)
    if re.search(r"[,;](?=[A-Za-zÀ-ỹĐđ])", s):
        so.them(CANH_BAO, "Trình bày chữ", "Thiếu khoảng trắng sau dấu phẩy/chấm phẩy.", vi_tri)
    if re.search(r"\(\s|\s\)", s):
        so.them(GOI_Y, "Trình bày chữ", "Không để khoảng trắng ngay sau \"(\" hoặc trước \")\".", vi_tri)
    for m in RE_VIEN_DAN_THUONG.finditer(s):
        t = m.group(1)
        if t[0].islower():
            so.them(CANH_BAO, "Viết hoa", f"Viện dẫn văn bản cụ thể phải viết hoa chữ cái đầu tên loại: \"{t[0].upper() + t[1:]} số...\".",
                    vi_tri, "Nghị định 30/2020, Phụ lục II")
    if RE_DIEU_THUONG.search(s):
        so.them(CANH_BAO, "Viết hoa", "Viện dẫn điều cụ thể viết hoa: \"Điều 5\" (khoản, điểm viết thường: \"khoản 1 Điều 5\").",
                vi_tri, "Nghị định 30/2020, Phụ lục II")
    if RE_CHUONG_THUONG.search(s):
        so.them(GOI_Y, "Viết hoa", "Viện dẫn phần, chương, mục cụ thể viết hoa chữ cái đầu: \"Chương II\", \"Mục 1\".",
                vi_tri, "Nghị định 30/2020, Phụ lục II")
    if RE_KHOAN_HOA.search(s):
        so.them(GOI_Y, "Viết hoa", "Khi viện dẫn, \"khoản\", \"điểm\" viết thường (ví dụ: \"điểm a khoản 2 Điều 7\").",
                vi_tri, "Nghị định 30/2020, Phụ lục II")
    if re.search(r"Ủy Ban Nhân Dân|Hội Đồng Nhân Dân|Uỷ Ban Nhân Dân", s):
        so.them(CANH_BAO, "Viết hoa", "Tên cơ quan chỉ viết hoa chữ cái đầu của từ chỉ loại hình: \"Ủy ban nhân dân\", "
                "\"Hội đồng nhân dân\".", vi_tri, "Nghị định 30/2020, Phụ lục II")


def kiem_nhat_quan_dau(cac_doan: list, so: SoLoi):
    """Thống nhất cách đặt dấu: "Ủy/Uỷ", "hòa/hoà"."""
    toan_bo = nfc(" ".join(cac_doan))
    cap = [("ủy", "uỷ"), ("hòa", "hoà"), ("thỏa", "thoả"), ("hóa", "hoá")]
    for moi, cu in cap:
        a = len(re.findall(moi, toan_bo, re.IGNORECASE))
        b = len(re.findall(cu, toan_bo, re.IGNORECASE))
        if a and b:
            so.them(GOI_Y, "Chính tả", f"Văn bản dùng lẫn \"{moi}\" ({a} lần) và \"{cu}\" ({b} lần); nên thống nhất một cách "
                    "đặt dấu (mẫu Nghị định 30 dùng \"Ủy\", \"HÒA\").", None)
