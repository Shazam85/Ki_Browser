"""Cơ sở tri thức: thể thức và kỹ thuật trình bày văn bản.

Hai bộ quy tắc:

* ``HANH_CHINH`` – văn bản hành chính, theo Nghị định số 30/2020/NĐ-CP ngày
  05/3/2020 của Chính phủ về công tác văn thư (Điều 7, Phụ lục I, II, III).
* ``DANG`` – văn bản của Đảng, theo Hướng dẫn số 05-HD/VPTW ngày 27/5/2026 của
  Văn phòng Trung ương Đảng (thay thế Hướng dẫn số 36-HD/VPTW ngày 03/4/2018),
  thực hiện Quy định số 399-QĐ/TW ngày 09/01/2026 của Ban Bí thư.

Mỗi thông số có trường ``nguon``. Thông số nào chưa đối chiếu được với bản
gốc thì có ``doi_chieu=True``: chương trình chỉ báo "Cảnh báo" (không báo
"Lỗi") cho các thông số đó, để người dùng tự kiểm tra lại với văn bản gốc.

Đơn vị: lề tính bằng milimét (mm), cỡ chữ bằng point (pt), thụt lề bằng cm.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Thông số chung về trang
# ---------------------------------------------------------------------------

KHO_A4_MM = (210.0, 297.0)
PHONG_CHU = "Times New Roman"

# Tên các phông cũ (TCVN3/ABC, VNI) – không đúng chuẩn Unicode TCVN 6909:2001
PHONG_CU_KHONG_UNICODE = (
    ".vn", "vni-", "vn3d", "vntime", "vnarial", "abc ", "vps", "bach khoa",
)


@dataclass(frozen=True)
class CoChu:
    """Quy định trình bày một thành phần thể thức."""

    ten: str
    co_min: float
    co_max: float
    in_hoa: bool | None = None   # True: in hoa; False: in thường; None: không quy định
    dam: bool | None = None
    nghieng: bool | None = None
    gach_chan: bool | None = None
    can_le: str | None = None     # "giua" | "deu" | "trai" | None
    nguon: str = ""
    doi_chieu: bool = False       # True = chưa đối chiếu được với bản gốc

    def mo_ta(self) -> str:
        co = f"{self.co_min:g}" if self.co_min == self.co_max else f"{self.co_min:g}–{self.co_max:g}"
        phan = [f"cỡ {co}"]
        if self.in_hoa is True:
            phan.append("in hoa")
        elif self.in_hoa is False:
            phan.append("in thường")
        if self.dam is True:
            phan.append("đậm")
        if self.nghieng is True:
            phan.append("nghiêng")
        elif self.nghieng is False and self.dam is not True:
            phan.append("đứng")
        if self.gach_chan:
            phan.append("gạch chân")
        if self.can_le == "giua":
            phan.append("canh giữa")
        return ", ".join(phan)


@dataclass(frozen=True)
class LoaiVanBan:
    ma: str            # khoá nội bộ
    ten: str           # tên loại (viết thường, chữ đầu hoa)
    viet_tat: str      # chữ viết tắt dùng trong ký hiệu ("" nếu không có)
    co_ten_loai: bool = True   # công văn không ghi tên loại
    doi_chieu: bool = False
    viet_tat_khac: tuple = ()  # cách viết tắt khác cũng chấp nhận (khi chưa đối chiếu)


@dataclass
class BoQuyTac:
    ma: str
    ten: str
    can_cu: str
    le_mm: dict                    # {"tren": (min,max), ...}
    le_mac_dinh_mm: dict
    thanh_phan: dict               # tên thành phần -> CoChu
    loai: list                     # list[LoaiVanBan]
    tham_quyen_ky: tuple           # các tiền tố quyền hạn ký đúng
    tham_quyen_sai: dict           # tiền tố sai -> gợi ý đúng
    thut_dau_dong_cm: tuple = (1.0, 1.27)
    gian_doan_min_pt: float = 6.0
    gian_dong: tuple = (1.0, 1.5)  # bội số dòng đơn
    gian_dong_exact_min_pt: float | None = None
    ghi_chu: list = field(default_factory=list)

    def loai_theo_ma(self, ma: str) -> LoaiVanBan:
        for l in self.loai:
            if l.ma == ma:
                return l
        raise KeyError(ma)

    def loai_theo_viet_tat(self, vt: str) -> LoaiVanBan | None:
        for l in self.loai:
            if l.viet_tat and (l.viet_tat == vt or vt in l.viet_tat_khac):
                return l
        return None

    def loai_theo_ten(self, ten: str) -> LoaiVanBan | None:
        t = chuan_hoa_so_sanh(ten)
        for l in self.loai:
            if l.co_ten_loai and chuan_hoa_so_sanh(l.ten) == t:
                return l
        return None


def chuan_hoa_so_sanh(s: str) -> str:
    """Chuẩn hoá để so sánh: NFC, viết hoa, gộp khoảng trắng, thống nhất
    cách bỏ dấu "oà/òa", "uỷ/ủy"."""
    import unicodedata

    s = unicodedata.normalize("NFC", s).upper()
    s = " ".join(s.split())
    thay = {"HOÀ": "HÒA", "UỶ": "ỦY", "HOÁ": "HÓA", "THOẢ": "THỎA", "KHOẺ": "KHỎE"}
    for a, b in thay.items():
        s = s.replace(a, b)
    return s


# ---------------------------------------------------------------------------
# VĂN BẢN HÀNH CHÍNH – Nghị định 30/2020/NĐ-CP
# ---------------------------------------------------------------------------

_ND30 = "Nghị định 30/2020/NĐ-CP, Phụ lục I"

HANH_CHINH_THANH_PHAN = {
    "quoc_hieu": CoChu("Quốc hiệu", 12, 13, in_hoa=True, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.1"),
    "tieu_ngu": CoChu("Tiêu ngữ", 13, 14, in_hoa=False, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.1"),
    "co_quan_chu_quan": CoChu("Tên cơ quan chủ quản", 12, 13, in_hoa=True, dam=False, can_le="giua", nguon=_ND30 + ", Mục II.2"),
    "co_quan_ban_hanh": CoChu("Tên cơ quan ban hành", 12, 13, in_hoa=True, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.2"),
    "so_ky_hieu": CoChu("Số, ký hiệu", 13, 13, dam=False, nghieng=False, can_le="giua", nguon=_ND30 + ", Mục II.3"),
    "dia_danh": CoChu("Địa danh, thời gian", 13, 14, in_hoa=False, nghieng=True, can_le="giua", nguon=_ND30 + ", Mục II.4"),
    "ten_loai": CoChu("Tên loại văn bản", 13, 14, in_hoa=True, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.5"),
    "trich_yeu": CoChu("Trích yếu nội dung", 14, 14, in_hoa=False, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.5"),
    "trich_yeu_cong_van": CoChu("Trích yếu công văn (V/v)", 12, 13, in_hoa=False, dam=False, nghieng=False, can_le="giua", nguon=_ND30 + ", Mục II.5"),
    "kinh_gui": CoChu("Kính gửi", 14, 14, nghieng=False, nguon=_ND30 + ", Mục II.8"),
    "noi_dung": CoChu("Nội dung", 13, 14, in_hoa=False, can_le="deu", nguon=_ND30 + ", Mục II.6"),
    "tham_quyen": CoChu("Quyền hạn, chức vụ người ký", 13, 14, in_hoa=True, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.7"),
    "ho_ten": CoChu("Họ tên người ký", 13, 14, in_hoa=False, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.7"),
    "noi_nhan_nhan": CoChu("Chữ \"Nơi nhận:\"", 12, 12, dam=True, nghieng=True, nguon=_ND30 + ", Mục II.8"),
    "noi_nhan_ds": CoChu("Danh sách nơi nhận", 11, 11, nghieng=False, nguon=_ND30 + ", Mục II.8"),
    "do_khan": CoChu("Dấu chỉ độ khẩn", 13, 14, in_hoa=True, dam=True, nguon=_ND30 + ", Mục II.9"),
    "pham_vi": CoChu("Chỉ dẫn phạm vi lưu hành", 13, 14, in_hoa=True, dam=True, nguon=_ND30 + ", Mục II.12"),
    "nguoi_soan": CoChu("Ký hiệu người soạn thảo, số lượng bản", 11, 11, nguon=_ND30 + ", Mục II.10"),
    "dia_chi": CoChu("Địa chỉ, thư điện tử, điện thoại...", 11, 12, nguon=_ND30 + ", Mục II.11"),
    "so_trang": CoChu("Số trang", 13, 14, nghieng=False, can_le="giua", nguon=_ND30 + ", Mục I.5"),
    "phu_luc_nhan": CoChu("Chữ \"Phụ lục\" và số thứ tự", 14, 14, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.13"),
    "phu_luc_tieu_de": CoChu("Tiêu đề phụ lục", 13, 14, in_hoa=True, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.13"),
    "chuong_nhan": CoChu("\"Phần\", \"Chương\" và số thứ tự", 13, 14, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.6"),
    "chuong_tieu_de": CoChu("Tiêu đề phần, chương", 13, 14, in_hoa=True, dam=True, can_le="giua", nguon=_ND30 + ", Mục II.6"),
    "dieu": CoChu("\"Điều\", số thứ tự", 13, 14, dam=True, nguon=_ND30 + ", Mục II.6"),
}

HANH_CHINH_LOAI = [
    # Điều 7 Nghị định 30/2020/NĐ-CP (29 loại) – viết tắt theo Phụ lục III
    LoaiVanBan("nghi_quyet", "Nghị quyết", "NQ"),
    LoaiVanBan("quyet_dinh", "Quyết định", "QĐ"),
    LoaiVanBan("chi_thi", "Chỉ thị", "CT"),
    LoaiVanBan("quy_che", "Quy chế", "QC"),
    LoaiVanBan("quy_dinh", "Quy định", "QyĐ"),
    LoaiVanBan("thong_cao", "Thông cáo", "TC"),
    LoaiVanBan("thong_bao", "Thông báo", "TB"),
    LoaiVanBan("huong_dan", "Hướng dẫn", "HD"),
    LoaiVanBan("chuong_trinh", "Chương trình", "CTr"),
    LoaiVanBan("ke_hoach", "Kế hoạch", "KH"),
    LoaiVanBan("phuong_an", "Phương án", "PA"),
    LoaiVanBan("de_an", "Đề án", "ĐA"),
    LoaiVanBan("du_an", "Dự án", "DA"),
    LoaiVanBan("bao_cao", "Báo cáo", "BC"),
    LoaiVanBan("bien_ban", "Biên bản", "BB"),
    LoaiVanBan("to_trinh", "Tờ trình", "TTr"),
    LoaiVanBan("hop_dong", "Hợp đồng", "HĐ"),
    LoaiVanBan("cong_van", "Công văn", "", co_ten_loai=False),
    LoaiVanBan("cong_dien", "Công điện", "CĐ"),
    LoaiVanBan("ban_ghi_nho", "Bản ghi nhớ", "GN", doi_chieu=True),
    LoaiVanBan("ban_thoa_thuan", "Bản thỏa thuận", "TTh", doi_chieu=True),
    LoaiVanBan("giay_uy_quyen", "Giấy ủy quyền", "GUQ"),
    LoaiVanBan("giay_moi", "Giấy mời", "GM"),
    LoaiVanBan("giay_gioi_thieu", "Giấy giới thiệu", "GGT"),
    LoaiVanBan("giay_nghi_phep", "Giấy nghỉ phép", "NP", doi_chieu=True, viet_tat_khac=("GNP",)),
    LoaiVanBan("phieu_gui", "Phiếu gửi", "PG"),
    LoaiVanBan("phieu_chuyen", "Phiếu chuyển", "PC"),
    LoaiVanBan("phieu_bao", "Phiếu báo", "PB"),
    LoaiVanBan("thu_cong", "Thư công", "", co_ten_loai=False),
]

# Bản sao văn bản – Phụ lục III
# (chưa đối chiếu được bản gốc: "Bản trích sao" có nguồn ghi "TrS", nguồn khác ghi "TS")
HANH_CHINH_BAN_SAO = {"Bản sao y": ("SY",), "Bản trích sao": ("TrS", "TS"), "Bản sao lục": ("SL",)}

HANH_CHINH = BoQuyTac(
    ma="hanh_chinh",
    ten="Văn bản hành chính (Nghị định 30/2020/NĐ-CP)",
    can_cu="Nghị định số 30/2020/NĐ-CP ngày 05/3/2020 của Chính phủ về công tác văn thư",
    le_mm={"tren": (20, 25), "duoi": (20, 25), "trai": (30, 35), "phai": (15, 20)},
    le_mac_dinh_mm={"tren": 20, "duoi": 20, "trai": 30, "phai": 15},
    thanh_phan=HANH_CHINH_THANH_PHAN,
    loai=HANH_CHINH_LOAI,
    tham_quyen_ky=("TM.", "KT.", "TL.", "TUQ.", "Q."),
    tham_quyen_sai={"T/M": "TM.", "K/T": "KT.", "T/L": "TL.", "T/U": "TUQ.", "TM ": "TM.", "KT ": "KT.",
                    "TL ": "TL.", "TUQ ": "TUQ.", "K.T": "KT.", "T.M": "TM.", "T.L": "TL."},
    ghi_chu=[
        "Khổ A4 (210 x 297 mm), hướng dọc; phụ lục/bảng biểu có thể trình bày hướng ngang.",
        "Lề trên, lề dưới 20–25 mm; lề trái 30–35 mm; lề phải 15–20 mm.",
        "Phông Times New Roman, bộ mã Unicode TCVN 6909:2001, màu đen.",
        "Số trang: chữ số Ả Rập, cỡ 13–14, kiểu đứng, canh giữa lề trên, không hiển thị số trang thứ nhất.",
        "Nội dung: canh đều hai lề, lùi đầu dòng 1–1,27 cm, khoảng cách giữa các đoạn tối thiểu 6 pt, khoảng cách dòng từ dòng đơn đến 1,5 dòng.",
        "Phần lời văn trong cùng một văn bản phải dùng cùng một cỡ chữ.",
        "Số của văn bản nhỏ hơn 10 phải ghi thêm số 0 phía trước; giữa số và ký hiệu có dấu gạch chéo (/), giữa các nhóm chữ viết tắt có dấu gạch nối (-), không cách chữ.",
        "Ngày nhỏ hơn 10 và tháng 1, 2 phải ghi thêm số 0 phía trước; sau địa danh có dấu phẩy.",
        "Tiêu ngữ: chữ cái đầu các cụm từ viết hoa, giữa các cụm từ có gạch nối (-), có cách chữ; dưới có đường kẻ ngang nét liền dài bằng dòng chữ.",
        "Dưới tên cơ quan ban hành và dưới trích yếu có đường kẻ ngang nét liền dài 1/3–1/2 dòng chữ, đặt cân đối.",
        "Quyền hạn ký: TM. (thay mặt tập thể), KT. (ký thay người đứng đầu), TL. (thừa lệnh), TUQ. (thừa ủy quyền), Q. (quyền).",
        "\"Nơi nhận:\" cỡ 12, nghiêng, đậm; danh sách cỡ 11, mỗi nơi một dòng, đầu dòng gạch ngang (-) sát lề, cuối dòng dấu chấm phẩy; dòng cuối \"- Lưu: VT, ...\" kết thúc bằng dấu chấm.",
    ],
)

# ---------------------------------------------------------------------------
# VĂN BẢN CỦA ĐẢNG – Hướng dẫn 05-HD/VPTW (2026)
# ---------------------------------------------------------------------------
# Đã đối chiếu (từ trích dẫn bản gốc): phông Times New Roman, Unicode TCVN
# 6909:2001, màu đen; khổ A4; tiêu đề "ĐẢNG CỘNG SẢN VIỆT NAM" in hoa cỡ 15
# đứng đậm; số dưới 10 có số 0 đứng trước; dấu gạch chéo giữa chữ viết tắt
# tên loại và tên cơ quan; số trang ở giữa đầu trang, không hiển thị ở trang
# đầu. Các thông số khác lấy theo Hướng dẫn 36-HD/VPTW (được giữ nguyên trong
# Hướng dẫn 05 theo các bài phân tích) và được đánh dấu doi_chieu=True.

_HD05 = "Hướng dẫn 05-HD/VPTW, Phụ lục 2"
_HD36 = "Hướng dẫn 36-HD/VPTW (cần đối chiếu Hướng dẫn 05-HD/VPTW)"

DANG_THANH_PHAN = {
    "tieu_de_dang": CoChu("Tiêu đề \"ĐẢNG CỘNG SẢN VIỆT NAM\"", 15, 15, in_hoa=True, dam=True, can_le="giua", nguon=_HD05),
    "co_quan_cap_tren": CoChu("Tên cơ quan cấp trên", 14, 14, in_hoa=True, dam=False, can_le="giua", nguon=_HD36, doi_chieu=True),
    "co_quan_ban_hanh": CoChu("Tên cơ quan ban hành", 14, 14, in_hoa=True, dam=True, can_le="giua", nguon=_HD36, doi_chieu=True),
    "so_ky_hieu": CoChu("Số và ký hiệu", 14, 14, nghieng=False, can_le="giua", nguon=_HD36, doi_chieu=True),
    "dia_danh": CoChu("Địa điểm, ngày tháng năm", 14, 14, in_hoa=False, nghieng=True, nguon=_HD36, doi_chieu=True),
    "ten_loai": CoChu("Tên loại văn bản", 15, 16, in_hoa=True, dam=True, can_le="giua", nguon=_HD36, doi_chieu=True),
    "trich_yeu": CoChu("Trích yếu nội dung", 14, 15, in_hoa=False, dam=True, can_le="giua", nguon=_HD36, doi_chieu=True),
    "trich_yeu_cong_van": CoChu("Trích yếu công văn (V/v)", 12, 12, in_hoa=False, nghieng=True, can_le="giua", nguon=_HD36, doi_chieu=True),
    "kinh_gui": CoChu("Kính gửi", 14, 14, nguon=_HD36, doi_chieu=True),
    "noi_dung": CoChu("Nội dung", 14, 15, in_hoa=False, can_le="deu", nguon=_HD36, doi_chieu=True),
    "tham_quyen": CoChu("Thể thức đề ký, chức vụ", 14, 14, in_hoa=True, dam=True, can_le="giua", nguon=_HD36, doi_chieu=True),
    "ho_ten": CoChu("Họ tên người ký", 14, 14, in_hoa=False, dam=True, can_le="giua", nguon=_HD36, doi_chieu=True),
    "noi_nhan_nhan": CoChu("Chữ \"Nơi nhận:\"", 14, 14, gach_chan=True, nguon=_HD36, doi_chieu=True),
    "noi_nhan_ds": CoChu("Danh sách nơi nhận", 12, 12, nguon=_HD36, doi_chieu=True),
    "do_khan": CoChu("Dấu chỉ độ khẩn", 13, 14, in_hoa=True, dam=True, nguon=_HD36, doi_chieu=True),
    "pham_vi": CoChu("Chỉ dẫn phạm vi lưu hành", 13, 14, in_hoa=True, dam=True, nguon=_HD36, doi_chieu=True),
    "so_trang": CoChu("Số trang", 14, 14, can_le="giua", nguon=_HD05 + " (vị trí); cỡ chữ theo HD 36", doi_chieu=True),
    "chuong_nhan": CoChu("\"Phần\", \"Chương\" và số thứ tự", 14, 15, dam=True, can_le="giua", nguon=_HD36, doi_chieu=True),
    "chuong_tieu_de": CoChu("Tiêu đề phần, chương", 14, 15, in_hoa=True, dam=True, can_le="giua", nguon=_HD36, doi_chieu=True),
    "dieu": CoChu("\"Điều\", số thứ tự", 14, 15, dam=True, nguon=_HD36, doi_chieu=True),
    "ban_sao": CoChu("Hàng chữ \"BẢN SAO VĂN BẢN\"", 13, 13, in_hoa=True, dam=True, nguon=_HD05),
}

DANG_LOAI = [
    LoaiVanBan("nghi_quyet", "Nghị quyết", "NQ"),
    LoaiVanBan("quyet_dinh", "Quyết định", "QĐ"),
    LoaiVanBan("chi_thi", "Chỉ thị", "CT"),
    LoaiVanBan("ket_luan", "Kết luận", "KL"),
    LoaiVanBan("quy_che", "Quy chế", "QC"),
    LoaiVanBan("quy_dinh", "Quy định", "QĐi"),
    LoaiVanBan("thong_tri", "Thông tri", "TT", doi_chieu=True),
    LoaiVanBan("huong_dan", "Hướng dẫn", "HD"),
    LoaiVanBan("bao_cao", "Báo cáo", "BC"),
    LoaiVanBan("ke_hoach", "Kế hoạch", "KH"),
    LoaiVanBan("quy_hoach", "Quy hoạch", "QHo", doi_chieu=True),
    LoaiVanBan("chuong_trinh", "Chương trình", "CTr"),
    LoaiVanBan("thong_bao", "Thông báo", "TB"),
    LoaiVanBan("thong_cao", "Thông cáo", "TCo", doi_chieu=True),
    LoaiVanBan("to_trinh", "Tờ trình", "TTr"),
    LoaiVanBan("de_an", "Đề án", "ĐA"),
    LoaiVanBan("du_an", "Dự án", "DA", doi_chieu=True),
    LoaiVanBan("bien_ban", "Biên bản", "BB"),
    LoaiVanBan("cong_van", "Công văn", "CV", co_ten_loai=False),
    LoaiVanBan("giay_gioi_thieu", "Giấy giới thiệu", "GGT", doi_chieu=True),
    LoaiVanBan("giay_chung_nhan", "Giấy chứng nhận", "GCN", doi_chieu=True),
    LoaiVanBan("giay_moi", "Giấy mời", "GM", doi_chieu=True),
    LoaiVanBan("phieu_gui", "Phiếu gửi", "PG", doi_chieu=True),
    LoaiVanBan("phieu_chuyen", "Phiếu chuyển", "PC", doi_chieu=True),
]

DANG = BoQuyTac(
    ma="dang",
    ten="Văn bản của Đảng (Hướng dẫn 05-HD/VPTW năm 2026)",
    can_cu="Hướng dẫn số 05-HD/VPTW ngày 27/5/2026 của Văn phòng Trung ương Đảng về thể thức và kỹ thuật "
           "trình bày văn bản của Đảng; Quy định số 399-QĐ/TW ngày 09/01/2026 của Ban Bí thư",
    le_mm={"tren": (20, 25), "duoi": (20, 25), "trai": (30, 35), "phai": (15, 20)},
    le_mac_dinh_mm={"tren": 20, "duoi": 20, "trai": 30, "phai": 15},
    thanh_phan=DANG_THANH_PHAN,
    loai=DANG_LOAI,
    tham_quyen_ky=("T/M", "K/T", "T/L", "T/U", "Q."),
    tham_quyen_sai={"TM.": "T/M", "KT.": "K/T", "TL.": "T/L", "TUQ.": "T/U", "TM ": "T/M", "KT ": "K/T"},
    thut_dau_dong_cm=(1.0, 1.27),
    gian_dong_exact_min_pt=15.0,
    ghi_chu=[
        "Hướng dẫn 05-HD/VPTW ngày 27/5/2026 có hiệu lực từ ngày ký, thay thế Hướng dẫn 36-HD/VPTW; áp dụng cho cả văn bản giấy và văn bản điện tử.",
        "Phông Times New Roman, bộ mã Unicode TCVN 6909:2001, màu đen; khổ A4 (210 x 297 mm).",
        "Tiêu đề \"ĐẢNG CỘNG SẢN VIỆT NAM\" in hoa, cỡ 15, đứng, đậm, phía trên bên phải; dưới có đường kẻ ngang dài bằng tiêu đề.",
        "Tên cơ quan ban hành ở phía trên bên trái; dưới tên cơ quan có dấu sao (*) phân cách với số và ký hiệu.",
        "Số và ký hiệu: \"Số\" (không có dấu hai chấm), số dưới 10 có số 0 đứng trước, gạch nối (-) giữa số và chữ viết tắt tên loại, gạch chéo (/) giữa tên loại và tên cơ quan, ví dụ: Số 05-HD/VPTW.",
        "Văn bản liên cơ quan: ghi tên cơ quan chủ trì trước, giữa các tên có dấu gạch nối (-).",
        "Thể thức đề ký: T/M (thay mặt), K/T (ký thay), T/L (thừa lệnh), T/U (thừa ủy quyền).",
        "Số trang đặt ở giữa đầu trang, không hiển thị ở trang đầu tiên.",
        "Dưới trích yếu có dấu gạch nối (-----) để phân cách.",
        "Hướng dẫn 05 quy định chi tiết chữ ký số của người có thẩm quyền và của cơ quan, sao văn bản từ giấy sang điện tử và ngược lại.",
        "Các thông số đánh dấu \"cần đối chiếu\" được lấy theo Hướng dẫn 36-HD/VPTW; hãy so lại với Phụ lục 2 của Hướng dẫn 05-HD/VPTW.",
    ],
)

BO_QUY_TAC = {"hanh_chinh": HANH_CHINH, "dang": DANG}

# ---------------------------------------------------------------------------
# Hằng số văn bản
# ---------------------------------------------------------------------------

QUOC_HIEU = "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"
TIEU_NGU = "Độc lập - Tự do - Hạnh phúc"
TIEU_DE_DANG = "ĐẢNG CỘNG SẢN VIỆT NAM"
DO_KHAN = ("HỎA TỐC", "THƯỢNG KHẨN", "KHẨN")
DO_MAT = ("TUYỆT MẬT", "TỐI MẬT", "MẬT")
PHAM_VI_LUU_HANH = ("TRẢ LẠI SAU KHI HỌP (HỘI NGHỊ)", "XEM XONG TRẢ LẠI", "LƯU HÀNH NỘI BỘ")

# Phụ lục II – viết hoa (tóm tắt để tra cứu trong giao diện)
QUY_TAC_VIET_HOA = [
    "Viết hoa chữ cái đầu âm tiết thứ nhất của câu hoàn chỉnh: sau dấu chấm (.), chấm hỏi (?), chấm than (!) và khi xuống dòng.",
    "Viết hoa chữ cái đầu âm tiết thứ nhất của mệnh đề sau dấu chấm phẩy (;) và dấu phẩy (,) khi xuống dòng; mục, khoản, điểm.",
    "Tên người Việt Nam: viết hoa chữ cái đầu tất cả các âm tiết (Nguyễn Ái Quốc, Trần Phú).",
    "Tên địa lý: viết hoa chữ cái đầu của các âm tiết tạo thành tên riêng, không viết hoa danh từ chung chỉ đơn vị hành chính (tỉnh Ninh Bình, xã Định Hóa); trừ trường hợp đơn vị hành chính đặt tên theo số/tên người (Quận 1, Phường 5).",
    "Tên cơ quan, tổ chức: viết hoa chữ cái đầu của các từ, cụm từ chỉ loại hình cơ quan, chức năng, lĩnh vực (Ủy ban nhân dân tỉnh Hà Giang, Bộ Tài chính, Sở Nội vụ).",
    "Tên loại văn bản khi viện dẫn cụ thể: viết hoa chữ cái đầu tên loại (Nghị định số 30/2020/NĐ-CP, Luật Đất đai, Bộ luật Dân sự).",
    "Viện dẫn phần, chương, mục, điều: viết hoa chữ cái đầu (Phần I, Chương II, Mục 1, Điều 5); khoản, điểm viết thường (khoản 1 Điều 5, điểm a khoản 2 Điều 7).",
    "Chức vụ, chức danh đi kèm tên người cụ thể: viết hoa chữ cái đầu (Chủ tịch Ủy ban nhân dân tỉnh, Bộ trưởng Bộ Nội vụ).",
    "Danh từ đặc biệt: Nhân dân, Nhà nước (khi dùng với nghĩa cụ thể).",
    "Tên các ngày lễ, ngày kỷ niệm: viết hoa chữ cái đầu âm tiết tạo thành tên gọi (ngày Quốc khánh 2-9, ngày Tết Nguyên đán).",
    "Tên các năm âm lịch, tiết lệnh, ngày tết: Kỷ Tỵ, Tết Nguyên đán, tháng Giêng.",
]

# Một số chữ viết tắt cơ quan thường gặp (để gợi ý khi soạn thảo)
VIET_TAT_CO_QUAN_GOI_Y = {
    "Ủy ban nhân dân": "UBND",
    "Hội đồng nhân dân": "HĐND",
    "Văn phòng": "VP",
    "Sở Nội vụ": "SNV",
    "Sở Tài chính": "STC",
    "Tỉnh ủy": "TU",
    "Thành ủy": "TU",
    "Đảng ủy": "ĐU",
    "Chi bộ": "CB",
    "Ban Thường vụ": "BTV",
    "Ban Chấp hành Trung ương": "TW",
    "Văn phòng Trung ương Đảng": "VPTW",
    "Ủy ban Kiểm tra": "UBKT",
}
