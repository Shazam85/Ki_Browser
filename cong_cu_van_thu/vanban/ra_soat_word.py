"""Rà soát thể thức, kỹ thuật trình bày tệp Word (.docx)."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from . import quy_dinh as qd
from .dinh_dang import BoDocDinhDang
from .kiem_tra_chu import (CANH_BAO, GOI_Y, LOI, SoLoi, kiem_chu_noi_dung, kiem_dia_danh_ngay, kiem_noi_nhan,
                           kiem_nhat_quan_dau, kiem_quoc_hieu, kiem_so_ky_hieu, kiem_tham_quyen, kiem_tieu_de_dang,
                           kiem_tieu_ngu, la_dia_danh_ngay, la_dong_tham_quyen, la_quoc_hieu, la_so_ky_hieu,
                           la_tieu_de_dang, la_tieu_ngu, nfc)

PT_MOI_MM = 72 / 25.4
SAI_SO_MM = 0.2
SAI_SO_PT = 0.3


@dataclass
class Doan:
    stt: int
    el: object
    text: str
    trong_bang: bool
    o: object = None          # w:tc chứa đoạn (nếu có)
    bang: object = None       # w:tbl chứa đoạn
    loai: str = "noi_dung"
    chu: list = field(default_factory=list)   # [(DinhDangChu, độ dài)]
    dd: object = None

    def vi_tri(self) -> str:
        t = self.text.strip().replace("\n", " ")
        return f"Đoạn {self.stt}: «{t[:60]}{'…' if len(t) > 60 else ''}»"

    # thuộc tính tổng hợp theo đa số ký tự
    def _da_so(self, f):
        dem = {}
        for d, n in self.chu:
            k = f(d)
            dem[k] = dem.get(k, 0) + n
        return max(dem.items(), key=lambda x: x[1])[0] if dem else None

    @property
    def co(self):
        return self._da_so(lambda d: d.co)

    @property
    def dam(self):
        return self._da_so(lambda d: d.dam)

    @property
    def nghieng(self):
        return self._da_so(lambda d: d.nghieng)

    @property
    def gach_chan(self):
        return self._da_so(lambda d: d.gach_chan)

    @property
    def in_hoa(self):
        t = self.text
        if any(d.in_hoa_caps for d, _ in self.chu):
            return True
        chu = [c for c in t if c.isalpha()]
        return bool(chu) and all(c.isupper() for c in chu)


@dataclass
class KetQuaRaSoat:
    ten_tep: str
    he_thong: str
    ten_he_thong: str
    loai_van_ban: str
    loi: list
    thong_tin: dict

    @property
    def so_loi(self):
        return sum(1 for x in self.loi if x.muc == LOI)

    @property
    def so_canh_bao(self):
        return sum(1 for x in self.loi if x.muc == CANH_BAO)

    @property
    def so_goi_y(self):
        return sum(1 for x in self.loi if x.muc == GOI_Y)

    @property
    def dat(self) -> bool:
        return self.so_loi == 0

    def to_dict(self):
        return {
            "ten_tep": self.ten_tep, "he_thong": self.he_thong, "ten_he_thong": self.ten_he_thong,
            "loai_van_ban": self.loai_van_ban, "so_loi": self.so_loi, "so_canh_bao": self.so_canh_bao,
            "so_goi_y": self.so_goi_y, "dat": self.dat, "thong_tin": self.thong_tin,
            "loi": [x.to_dict() for x in self.loi],
        }

    def van_ban(self) -> str:
        dong = [f"KẾT QUẢ RÀ SOÁT: {self.ten_tep}",
                f"Áp dụng: {self.ten_he_thong}",
                f"Loại văn bản nhận diện: {self.loai_van_ban or 'chưa xác định'}",
                f"Tổng: {self.so_loi} lỗi, {self.so_canh_bao} cảnh báo, {self.so_goi_y} gợi ý"
                f" → {'ĐẠT (không còn lỗi)' if self.dat else 'CHƯA ĐẠT'}", ""]
        for x in self.loi:
            dong.append(f"[{ {'LOI': 'LỖI', 'CANH_BAO': 'CẢNH BÁO', 'GOI_Y': 'GỢI Ý'}[x.muc] }] {x.nhom}: {x.noi_dung}")
            if x.can_cu:
                dong.append(f"    Căn cứ: {x.can_cu}")
            for v in x.vi_tri[:8]:
                dong.append(f"    - {v}")
            if len(x.vi_tri) > 8:
                dong.append(f"    ... và {len(x.vi_tri) - 8} vị trí khác")
        return "\n".join(dong)


# ---------------------------------------------------------------------------

def _to_tien(el, tag):
    p = el.getparent()
    while p is not None:
        if p.tag == qn(tag):
            return p
        p = p.getparent()
    return None


def _runs_cua_doan(p_el):
    for r in p_el.iter(qn("w:r")):
        if _to_tien(r, "w:p") is p_el:
            yield r


def _chu_cua_run(r_el) -> str:
    out = []
    for e in r_el:
        if e.tag == qn("w:t"):
            out.append(e.text or "")
        elif e.tag == qn("w:tab"):
            out.append("\t")
        elif e.tag in (qn("w:br"), qn("w:cr")):
            out.append("\n")
    return "".join(out)


def _doc_doan(doc, bo_dd: BoDocDinhDang):
    ds = []
    body = doc.element.body
    stt = 0
    for p_el in body.iter(qn("w:p")):
        if _to_tien(p_el, "w:txbxContent") is not None and _to_tien(p_el, "w:txbxContent").getparent() is not None:
            pass  # vẫn rà soát chữ trong hộp văn bản
        chu = []
        text = []
        for r in _runs_cua_doan(p_el):
            t = _chu_cua_run(r)
            if not t:
                continue
            text.append(t)
            if t.strip():
                chu.append((bo_dd.chu(r, p_el), len(t.strip())))
        text = "".join(text)
        tc = _to_tien(p_el, "w:tc")
        stt += 1
        d = Doan(stt=stt, el=p_el, text=text, trong_bang=tc is not None, o=tc,
                 bang=_to_tien(p_el, "w:tbl"), chu=chu, dd=bo_dd.doan(p_el))
        ds.append(d)
    return ds


# ---------------------------------------------------------------------------

def _kiem_thanh_phan(d: Doan, spec: qd.CoChu, so: SoLoi, nhom: str | None = None, bo_qua_can_le=False):
    nhom = nhom or spec.ten
    muc = CANH_BAO if spec.doi_chieu else LOI
    cc = spec.nguon
    co = d.co
    if co is not None and not (spec.co_min - SAI_SO_PT <= co <= spec.co_max + SAI_SO_PT):
        so.them(muc, nhom, f"{spec.ten}: cỡ chữ {co:g} – quy định {spec.mo_ta()}.", d.vi_tri(), cc)
    if spec.in_hoa is True and not d.in_hoa:
        so.them(muc, nhom, f"{spec.ten} phải trình bày bằng chữ in hoa.", d.vi_tri(), cc)
    if spec.in_hoa is False and d.in_hoa and len([c for c in d.text if c.isalpha()]) > 3:
        so.them(muc, nhom, f"{spec.ten} trình bày bằng chữ in thường (không in hoa toàn bộ).", d.vi_tri(), cc)
    if spec.dam is True and not d.dam:
        so.them(muc, nhom, f"{spec.ten} phải in đậm.", d.vi_tri(), cc)
    if spec.dam is False and d.dam:
        so.them(muc, nhom, f"{spec.ten} không in đậm.", d.vi_tri(), cc)
    if spec.nghieng is True and not d.nghieng:
        so.them(muc, nhom, f"{spec.ten} phải in nghiêng.", d.vi_tri(), cc)
    if spec.nghieng is False and d.nghieng:
        so.them(muc, nhom, f"{spec.ten} trình bày kiểu chữ đứng (không nghiêng).", d.vi_tri(), cc)
    if spec.gach_chan is True and not d.gach_chan:
        so.them(CANH_BAO, nhom, f"{spec.ten} có gạch chân.", d.vi_tri(), cc)
    if spec.can_le == "giua" and not bo_qua_can_le and d.dd.can_le != "giua":
        so.them(muc, nhom, f"{spec.ten} phải canh giữa.", d.vi_tri(), cc)


def _rong_o_pt(d: Doan):
    """Bề rộng ô bảng chứa đoạn (pt), nếu đọc được."""
    if d.o is None:
        return None
    tcpr = d.o.find(qn("w:tcPr"))
    if tcpr is None:
        return None
    w = tcpr.find(qn("w:tcW"))
    if w is None or w.get(qn("w:type")) not in ("dxa", None):
        return None
    try:
        return int(w.get(qn("w:w"))) / 20
    except (TypeError, ValueError):
        return None


def _co_duong_ke(d: Doan, ds_all: list) -> bool:
    """Có đường kẻ dưới đoạn: gạch chân chữ, viền dưới đoạn, viền trên/dưới đoạn kế tiếp,
    hoặc hình vẽ (line/shape) gần đó."""
    if d.gach_chan:
        return True

    def co_vien(p_el, canh):
        ppr = p_el.find(qn("w:pPr"))
        if ppr is None:
            return False
        b = ppr.find(qn("w:pBdr"))
        if b is None:
            return False
        e = b.find(qn(f"w:{canh}"))
        return e is not None and e.get(qn("w:val")) not in ("nil", "none")

    def co_hinh(p_el):
        return any(True for _ in p_el.iter(qn("w:drawing"))) or any(True for _ in p_el.iter(qn("w:pict")))

    if co_vien(d.el, "bottom") or co_hinh(d.el):
        return True
    try:
        i = ds_all.index(d)
    except ValueError:
        return False
    for n in ds_all[i + 1:i + 3]:
        if co_vien(n.el, "top") or co_vien(n.el, "bottom") or co_hinh(n.el):
            return True
        if n.text.strip():
            break
    return False


def _nhan_dien(ds: list, bo: qd.BoQuyTac):
    """Gán loại thành phần thể thức cho từng đoạn."""
    khong_rong = [d for d in ds if d.text.strip()]
    ten_loai_idx = None
    for i, d in enumerate(khong_rong):
        t = nfc(d.text.strip())
        if la_quoc_hieu(t):
            d.loai = "quoc_hieu"
        elif la_tieu_ngu(t):
            d.loai = "tieu_ngu"
        elif la_tieu_de_dang(t):
            d.loai = "tieu_de_dang"
        elif la_so_ky_hieu(t):
            d.loai = "so_ky_hieu"
        elif la_dia_danh_ngay(t) and i < 15:
            d.loai = "dia_danh"
        elif re.match(r"^(V/v|V/V|v/v)\b", t):
            d.loai = "trich_yeu_cong_van"
        elif t == "*":
            d.loai = "dau_sao"
        elif re.fullmatch(r"-{3,}", t):
            d.loai = "gach_ngan"
        elif t.upper() in qd.DO_KHAN and len(t) < 15:
            d.loai = "do_khan"
        elif qd.chuan_hoa_so_sanh(t) in qd.PHAM_VI_LUU_HANH:
            d.loai = "pham_vi"
        elif re.match(r"^Nơi nhận\s*:?$", t, re.IGNORECASE):
            d.loai = "noi_nhan_nhan"
        elif re.match(r"^Kính gửi\s*:", t):
            d.loai = "kinh_gui"
        elif ten_loai_idx is None and not d.trong_bang and bo.loai_theo_ten(t.rstrip(":")) and d.in_hoa \
                and not t.endswith(":"):
            d.loai = "ten_loai"
            ten_loai_idx = i
        elif la_dong_tham_quyen(t):
            d.loai = "tham_quyen"
        elif re.match(r"^(Phần|PHẦN|Chương|CHƯƠNG)\s+([IVXLCDM]+|THỨ|thứ)\b", t) and len(t) < 30:
            d.loai = "chuong_nhan"
        elif re.match(r"^(Mục|MỤC)\s+\d+\s*$", t):
            d.loai = "muc_nhan"
        elif re.match(r"^Phụ lục\b", t, re.IGNORECASE) and len(t) < 30 and d.dd.can_le == "giua":
            d.loai = "phu_luc_nhan"
        elif re.match(r"^Điều\s+\d+[a-z]?\.", t):
            d.loai = "dieu"
        elif re.match(r"^(Căn cứ|Xét|Theo đề nghị)\b", t):
            d.loai = "can_cu"
        elif re.fullmatch(r"(QUYẾT ĐỊNH|QUYẾT NGHỊ|CHỈ THỊ|KẾT LUẬN)\s*:", t):
            d.loai = "dong_quyet_dinh"

    # Trích yếu: các đoạn ngay sau tên loại, đậm, canh giữa
    if ten_loai_idx is not None:
        for d in khong_rong[ten_loai_idx + 1: ten_loai_idx + 4]:
            if d.loai != "noi_dung" or d.trong_bang:
                break
            t = d.text.strip()
            if not d.in_hoa and len(t) < 250 and (d.dd.can_le == "giua" or d.dam or re.match(r"^(Về|về)\s", t)) \
                    and not re.match(r"^(Căn cứ|Thực hiện|Theo|Xét)\b", t):
                d.loai = "trich_yeu"
            elif d.dd.can_le == "giua" and d.in_hoa and d.dam:
                d.loai = "tham_quyen_ban_hanh"
                break
            else:
                break
    # Tiêu đề sau "Chương", "Mục", "Phụ lục"
    for i, d in enumerate(khong_rong[:-1]):
        if d.loai in ("chuong_nhan", "muc_nhan", "phu_luc_nhan"):
            n = khong_rong[i + 1]
            if n.loai == "noi_dung":
                n.loai = {"chuong_nhan": "chuong_tieu_de", "muc_nhan": "muc_tieu_de",
                          "phu_luc_nhan": "phu_luc_tieu_de"}[d.loai]
    # Thẩm quyền ban hành ngay trước "Căn cứ"
    for i, d in enumerate(khong_rong[1:], 1):
        tr = khong_rong[i - 1]
        if d.loai == "can_cu" and tr.loai == "noi_dung" and tr.in_hoa and tr.dd.can_le == "giua":
            tr.loai = "tham_quyen_ban_hanh"

    # Tên cơ quan: các đoạn in hoa trong cùng ô với số ký hiệu / dấu sao, hoặc ô đầu tiên của bảng đầu
    o_so = None
    for d in khong_rong:
        if d.loai in ("so_ky_hieu",):
            o_so = d.o
            break
    o_co_quan = []
    if o_so is not None:
        o_co_quan.append(o_so)
        # bố cục 2 dòng: cơ quan ở ô phía trên cùng cột
        tc = o_so
        tr = tc.getparent()
        tbl = tr.getparent()
        hang = [x for x in tbl if x.tag == qn("w:tr")]
        if hang and hang[0] is not tr:
            o_dau = [x for x in hang[0] if x.tag == qn("w:tc")]
            if o_dau:
                o_co_quan.append(o_dau[0])
    for d in khong_rong:
        if d.loai == "noi_dung" and d.o is not None and d.o in o_co_quan and d.in_hoa:
            d.loai = "co_quan_ban_hanh" if d.dam else "co_quan_chu_quan"
        if d.loai == "so_ky_hieu":
            break

    # Nơi nhận: các dòng sau "Nơi nhận:" trong cùng ô (hoặc các đoạn liên tiếp)
    for i, d in enumerate(khong_rong):
        if d.loai == "noi_nhan_nhan":
            for n in khong_rong[i + 1:]:
                if (d.o is not None and n.o is not d.o) or n.loai not in ("noi_dung",):
                    break
                if d.o is None and not n.text.strip().startswith(("-", "–", "+", "•")):
                    break
                n.loai = "noi_nhan_ds"

    # Khối chữ ký: các dòng in hoa sau dòng thẩm quyền; họ tên là dòng thường cuối cùng
    for i, d in enumerate(khong_rong):
        if d.loai == "tham_quyen" or (d.loai == "noi_dung" and d.o is not None and d.in_hoa and d.dam
                                      and (_o_cung_hang_noi_nhan(d, khong_rong) or _la_o_chu_ky(d, khong_rong))):
            d.loai = "tham_quyen"
            for n in khong_rong[i + 1:]:
                if d.o is not None and n.o is not d.o:
                    break
                if n.loai == "noi_dung" and n.in_hoa:
                    n.loai = "tham_quyen"
                    continue
                if n.loai == "noi_dung":
                    n.loai = "ho_ten"
                break
    return khong_rong


def _kiem_mot_dong(d: Doan, so: SoLoi, nhom: str):
    from .do_rong_chu import do_rong_pt

    rong = _rong_o_pt(d)
    if rong is None or d.co is None:
        return
    rong -= d.dd.le_trai_pt + d.dd.le_phai_pt
    can = do_rong_pt(d.text.strip(), d.co, dam=bool(d.dam))
    if can > rong + 1:
        so.them(CANH_BAO, nhom, f"{nhom} bị xuống dòng (cần ≈ {can / 72 * 2.54:.1f} cm, ô chỉ rộng {rong / 72 * 2.54:.1f} cm) – "
                "nới rộng cột bên phải hoặc giảm cỡ chữ trong khung cho phép.", d.vi_tri())


def _la_o_chu_ky(d: Doan, ds):
    """Ô bảng (sau phần nội dung) mà dòng đầu in hoa đậm, dòng cuối là họ tên in thường đậm."""
    trong_o = [x for x in ds if x.o is d.o]
    if len(trong_o) < 2 or trong_o[0] is not d:
        return False
    cuoi = trong_o[-1]
    if cuoi.in_hoa or not cuoi.dam or len(cuoi.text.strip()) > 50:
        return False
    # không phải bảng phần đầu văn bản
    for x in ds:
        if x.loai in ("quoc_hieu", "tieu_de_dang", "so_ky_hieu") and x.bang is d.bang:
            return False
    return any(x.loai in ("ten_loai", "trich_yeu_cong_van", "noi_dung", "dieu") and ds.index(x) < ds.index(d)
               for x in ds)


def _o_cung_hang_noi_nhan(d: Doan, ds):
    tr = d.o.getparent()
    for x in ds:
        if x.loai == "noi_nhan_nhan" and x.o is not None and x.o.getparent() is tr:
            return True
    return False


def _xac_dinh_he(ds) -> str:
    for d in ds:
        if la_tieu_de_dang(d.text):
            return "dang"
    for d in ds:
        if re.match(r"^\s*Số\s+\d*\s*-\s*[A-Za-zĐđ]+/", nfc(d.text)):
            return "dang"
    return "hanh_chinh"


# ---------------------------------------------------------------------------

def _kiem_trang(doc, bo: qd.BoQuyTac, so: SoLoi):
    cc = bo.thanh_phan["so_trang"].nguon.split(",")[0] + " – kỹ thuật trình bày"
    cc_le = "Nghị định 30/2020, Phụ lục I, Mục I" if bo.ma == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW (định lề trang)"
    for i, s in enumerate(doc.sections, 1):
        vt = f"Phần trang (section) {i}"
        if s.page_width is None or s.page_height is None:
            so.them(CANH_BAO, "Khổ giấy", "Không đọc được khổ giấy (mặc định của Word có thể là Letter).", vt, cc_le)
            continue
        w = s.page_width.mm
        h = s.page_height.mm
        ngang = w > h
        kho = sorted((w, h))
        if abs(kho[0] - 210) > 1 or abs(kho[1] - 297) > 1:
            so.them(LOI, "Khổ giấy", f"Khổ giấy {w:.0f} x {h:.0f} mm – phải là A4 (210 x 297 mm).", vt, cc_le)
        if ngang:
            so.them(CANH_BAO, "Khổ giấy", "Trang hướng ngang – chỉ dùng cho phụ lục, bảng biểu.", vt, cc_le)
        le = {"tren": s.top_margin, "duoi": s.bottom_margin, "trai": s.left_margin, "phai": s.right_margin}
        ten = {"tren": "Lề trên", "duoi": "Lề dưới", "trai": "Lề trái", "phai": "Lề phải"}
        for k, v in le.items():
            if v is None:
                continue
            mm = v.mm
            lo, hi = bo.le_mm[k]
            if not (lo - SAI_SO_MM <= mm <= hi + SAI_SO_MM):
                so.them(LOI, "Định lề trang", f"{ten[k]} {mm:.1f} mm – quy định {lo}–{hi} mm.".replace(".", ",", 1), vt, cc_le)
        if s.gutter is not None and s.gutter.mm > 0.5:
            so.them(CANH_BAO, "Định lề trang", f"Có lề đóng gáy (gutter) {s.gutter.mm:.1f} mm.", vt, cc_le)
        _kiem_so_trang(s, bo, so, vt)


def _co_truong_page(el) -> bool:
    for it in el.iter(qn("w:instrText")):
        if it.text and re.search(r"\bPAGE\b", it.text):
            return True
    for fs in el.iter(qn("w:fldSimple")):
        if re.search(r"\bPAGE\b", fs.get(qn("w:instr")) or ""):
            return True
    return False


def _kiem_so_trang(s, bo: qd.BoQuyTac, so: SoLoi, vt: str):
    spec = bo.thanh_phan["so_trang"]
    cc = spec.nguon
    hdr = s.header
    co_dau = False
    try:
        if not hdr.is_linked_to_previous or True:
            co_dau = _co_truong_page(hdr._element)
    except Exception:
        co_dau = False
    co_cuoi = False
    try:
        co_cuoi = _co_truong_page(s.footer._element)
    except Exception:
        pass
    if co_cuoi and not co_dau:
        so.them(LOI, "Số trang", "Số trang đặt ở chân trang – phải đặt canh giữa theo chiều ngang trong phần lề trên "
                "(đầu trang).", vt, cc)
    elif not co_dau:
        so.them(CANH_BAO, "Số trang", "Chưa đánh số trang ở đầu trang (canh giữa, không hiển thị trang thứ nhất). "
                "Văn bản 1 trang thì bỏ qua.", vt, cc)
    if co_dau:
        for p in hdr.paragraphs:
            if _co_truong_page(p._p):
                if p.alignment is not None and int(p.alignment) != 1:
                    so.them(LOI, "Số trang", "Số trang phải canh giữa.", vt, cc)
                elif p.alignment is None:
                    st = p.style
                    al = st.paragraph_format.alignment if st is not None else None
                    if al is None or int(al) != 1:
                        so.them(LOI, "Số trang", "Số trang phải canh giữa.", vt, cc)
                for r in p.runs:
                    if r.font.size is not None and not (spec.co_min - 0.3 <= r.font.size.pt <= spec.co_max + 0.3):
                        so.them(CANH_BAO if spec.doi_chieu else LOI, "Số trang",
                                f"Cỡ chữ số trang {r.font.size.pt:g} – quy định {spec.mo_ta()}.", vt, cc)
                        break
        if not s.different_first_page_header_footer:
            so.them(LOI, "Số trang", "Không hiển thị số trang ở trang thứ nhất (bật \"Different First Page\").", vt, cc)
        else:
            try:
                if _co_truong_page(s.first_page_header._element):
                    so.them(LOI, "Số trang", "Trang thứ nhất đang hiển thị số trang.", vt, cc)
            except Exception:
                pass


def _kiem_phong(ds, doc, bo_dd: BoDocDinhDang, so: SoLoi):
    cc = "Nghị định 30/2020, Phụ lục I, Mục I.3 / Hướng dẫn 05-HD/VPTW: Times New Roman, Unicode TCVN 6909:2001, màu đen"
    dem_sai = {}
    vi_tri_sai = {}
    for d in ds:
        for dd, n in d.chu:
            ten = dd.phong or "(không xác định – theo mặc định của Word)"
            if ten.strip().lower() != qd.PHONG_CHU.lower():
                dem_sai[ten] = dem_sai.get(ten, 0) + n
                vi_tri_sai.setdefault(ten, []).append(d.vi_tri())
            if dd.mau and dd.mau.lower() not in ("000000", "auto"):
                so.them(CANH_BAO, "Màu chữ", f"Chữ màu #{dd.mau} – văn bản trình bày màu đen.", d.vi_tri(), cc)
            if dd.to_sang and dd.to_sang not in ("none",):
                so.them(CANH_BAO, "Màu chữ", "Chữ có tô màu nền (highlight/shading).", d.vi_tri(), cc)
    for ten, n in dem_sai.items():
        cu = any(x in ten.lower() for x in qd.PHONG_CU_KHONG_UNICODE)
        if cu:
            so.them(LOI, "Phông chữ", f"Dùng phông \"{ten}\" (bảng mã TCVN3/VNI cũ) – phải chuyển sang Unicode, phông "
                    "Times New Roman (dùng Unikey: Công cụ chuyển mã).", None, cc)
        else:
            so.them(LOI, "Phông chữ", f"Có {n} ký tự dùng phông \"{ten}\" – phải là Times New Roman.", None, cc)
        for v in vi_tri_sai[ten][:30]:
            so.them(LOI, "Phông chữ", f"Có {n} ký tự dùng phông \"{ten}\" – phải là Times New Roman." if not cu else
                    f"Dùng phông \"{ten}\" (bảng mã TCVN3/VNI cũ) – phải chuyển sang Unicode, phông Times New Roman "
                    "(dùng Unikey: Công cụ chuyển mã).", v, cc)
    # đầu trang, chân trang
    for s in doc.sections:
        for phan in (s.header, s.footer):
            try:
                el = phan._element
            except Exception:
                continue
            for p_el in el.iter(qn("w:p")):
                for r in _runs_cua_doan(p_el):
                    t = _chu_cua_run(r)
                    if t.strip() or r.find(qn("w:fldChar")) is not None:
                        dd = bo_dd.chu(r, p_el)
                        if t.strip() and dd.phong and dd.phong.lower() != qd.PHONG_CHU.lower():
                            so.them(LOI, "Phông chữ", f"Đầu/chân trang dùng phông \"{dd.phong}\".", None, cc)


def _kiem_noi_dung(ds, bo: qd.BoQuyTac, so: SoLoi):
    spec = bo.thanh_phan["noi_dung"]
    cc = spec.nguon + " (nội dung)"
    muc = CANH_BAO if spec.doi_chieu else LOI
    than = [d for d in ds if d.loai in ("noi_dung", "dieu", "can_cu") and not d.trong_bang and len(d.text.strip()) > 0]
    co_dem = {}
    lo_t, hi_t = bo.thut_dau_dong_cm
    for d in than:
        dd = d.dd
        t = d.text.strip()
        # cỡ chữ
        if d.co is not None:
            co_dem[d.co] = co_dem.get(d.co, 0) + len(t)
            if not (spec.co_min - SAI_SO_PT <= d.co <= spec.co_max + SAI_SO_PT):
                so.them(muc, "Nội dung", f"Cỡ chữ phần nội dung phải từ {spec.co_min:g} đến {spec.co_max:g}.", d.vi_tri(), cc)
        dai = len(t) > 90  # đoạn đủ dài để thấy canh đều
        if dd.can_le != "deu" and dai and not d.in_hoa:
            so.them(muc, "Nội dung", "Nội dung phải canh đều hai lề (Justify).", d.vi_tri(), cc)
        thut_cm = dd.thut_dau_pt * 2.54 / 72
        if dd.co_danh_so:
            so.them(CANH_BAO, "Nội dung", "Đoạn dùng đánh số/gạch đầu dòng tự động (Bullets/Numbering) – nên gõ số thứ tự "
                    "trực tiếp để thụt lề đúng 1–1,27 cm và không bị lệch khi mở trên máy khác.", d.vi_tri(), cc)
        elif dd.can_le != "giua" and not (lo_t - 0.03 <= thut_cm <= hi_t + 0.03) and dd.le_trai_pt < 1:
            so.them(muc, "Nội dung", f"Lùi đầu dòng phải từ {lo_t:g} đến {hi_t:g} cm (hiện {thut_cm:.2f} cm).".replace(".", ",")[:-1] + ".",
                    d.vi_tri(), cc)
        if dd.tu_dong_cach:
            so.them(CANH_BAO, "Nội dung", "Khoảng cách đoạn đặt \"Auto\" – nên đặt cụ thể (tối thiểu 6 pt).", d.vi_tri(), cc)
        elif max(dd.truoc_pt, dd.sau_pt) < bo.gian_doan_min_pt - 0.05:
            so.them(muc, "Nội dung", f"Khoảng cách giữa các đoạn văn tối thiểu {bo.gian_doan_min_pt:g} pt "
                    f"(hiện Before {dd.truoc_pt:g} pt, After {dd.sau_pt:g} pt).", d.vi_tri(), cc)
        lo, hi = bo.gian_dong
        if dd.dong_quy_tac == "auto":
            if not (lo - 0.01 <= dd.dong <= hi + 0.01):
                so.them(muc, "Nội dung", f"Khoảng cách dòng từ dòng đơn (Single) đến 1,5 dòng (hiện {dd.dong:.2f} dòng).",
                        d.vi_tri(), cc)
        elif dd.dong_pt is not None and d.co:
            don = d.co * 1.15   # chiều cao dòng đơn của Times New Roman ≈ 1,15 × cỡ chữ
            nguong = bo.gian_dong_exact_min_pt or don
            nguong = min(nguong, don)
            if dd.dong_quy_tac == "exact" and dd.dong_pt < nguong - 0.5:
                so.them(muc, "Nội dung", f"Khoảng cách dòng \"Exactly {dd.dong_pt:g} pt\" nhỏ hơn dòng đơn của cỡ chữ "
                        f"{d.co:g} (≈ {don:.1f} pt) – chữ có thể bị xén.", d.vi_tri(), cc)
            if dd.dong_pt > don * hi + 1:
                so.them(muc, "Nội dung", f"Khoảng cách dòng {dd.dong_pt:g} pt lớn hơn 1,5 dòng (≈ {don * hi:.1f} pt).",
                        d.vi_tri(), cc)
        kiem_chu_noi_dung(d.text, so, d.vi_tri())
    if len(co_dem) > 1:
        chi_tiet = ", ".join(f"cỡ {k:g}: {v} ký tự" for k, v in sorted(co_dem.items()))
        so.them(muc, "Nội dung", f"Phần lời văn trong cùng văn bản phải cùng cỡ chữ ({chi_tiet}).", None, cc)
    return than


def ra_soat_docx(du_lieu: bytes | str, ten_tep: str = "", he_thong: str | None = None) -> KetQuaRaSoat:
    if isinstance(du_lieu, (bytes, bytearray)):
        doc = Document(io.BytesIO(du_lieu))
    else:
        ten_tep = ten_tep or du_lieu
        doc = Document(du_lieu)
    bo_dd = BoDocDinhDang(doc)
    ds_all = _doc_doan(doc, bo_dd)
    he = he_thong or _xac_dinh_he(ds_all)
    bo = qd.BO_QUY_TAC[he]
    tp = bo.thanh_phan
    so = SoLoi()
    ds = _nhan_dien(ds_all, bo)

    def lay(loai):
        return [d for d in ds if d.loai == loai]

    _kiem_trang(doc, bo, so)
    _kiem_phong(ds, doc, bo_dd, so)

    # ---- Phần đầu ----
    if he == "hanh_chinh":
        qh = lay("quoc_hieu")
        if not qh:
            so.them(LOI, "Quốc hiệu", f"Thiếu Quốc hiệu \"{qd.QUOC_HIEU}\".", None, "Nghị định 30/2020, Điều 8")
        for d in qh:
            kiem_quoc_hieu(d.text, so, d.vi_tri())
            _kiem_thanh_phan(d, tp["quoc_hieu"], so)
            _kiem_mot_dong(d, so, "Quốc hiệu")
        tn = lay("tieu_ngu")
        if not tn:
            so.them(LOI, "Tiêu ngữ", f"Thiếu Tiêu ngữ \"{qd.TIEU_NGU}\".", None, "Nghị định 30/2020, Điều 8")
        for d in tn:
            kiem_tieu_ngu(d.text, so, d.vi_tri())
            _kiem_thanh_phan(d, tp["tieu_ngu"], so)
            _kiem_mot_dong(d, so, "Tiêu ngữ")
            if not _co_duong_ke(d, ds_all):
                so.them(CANH_BAO, "Tiêu ngữ", "Phía dưới Tiêu ngữ có đường kẻ ngang, nét liền, độ dài bằng độ dài dòng chữ.",
                        d.vi_tri(), "Nghị định 30/2020, Phụ lục I, Mục II.1")
        if lay("tieu_de_dang"):
            so.them(LOI, "Thể thức", "Văn bản hành chính không dùng tiêu đề \"ĐẢNG CỘNG SẢN VIỆT NAM\".", None)
    else:
        td = lay("tieu_de_dang")
        if not td:
            so.them(LOI, "Tiêu đề", f"Thiếu tiêu đề \"{qd.TIEU_DE_DANG}\".", None, "Hướng dẫn 05-HD/VPTW")
        for d in td:
            kiem_tieu_de_dang(d.text, so, d.vi_tri())
            _kiem_thanh_phan(d, tp["tieu_de_dang"], so)
            _kiem_mot_dong(d, so, "Tiêu đề")
            if not _co_duong_ke(d, ds_all):
                so.them(CANH_BAO, "Tiêu đề", "Dưới tiêu đề \"ĐẢNG CỘNG SẢN VIỆT NAM\" có đường kẻ ngang dài bằng tiêu đề.",
                        d.vi_tri(), "Hướng dẫn 05-HD/VPTW")
        if lay("quoc_hieu"):
            so.them(LOI, "Thể thức", "Văn bản của Đảng không ghi Quốc hiệu, Tiêu ngữ.", None, "Hướng dẫn 05-HD/VPTW")
        if not lay("dau_sao"):
            so.them(CANH_BAO, "Tên cơ quan", "Dưới tên cơ quan ban hành có dấu sao (*).", None, "Hướng dẫn 05-HD/VPTW")

    cq = lay("co_quan_ban_hanh")
    if not cq:
        so.them(LOI, "Tên cơ quan", "Không nhận diện được tên cơ quan ban hành (in hoa, đậm, phía trên bên trái).", None,
                "Nghị định 30/2020, Điều 8" if he == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW")
    for d in cq:
        _kiem_thanh_phan(d, tp["co_quan_ban_hanh"], so)
    if cq and he == "hanh_chinh" and not _co_duong_ke(cq[-1], ds_all):
        so.them(CANH_BAO, "Tên cơ quan", "Phía dưới tên cơ quan ban hành có đường kẻ ngang, nét liền, độ dài 1/3–1/2 "
                "dòng chữ, đặt cân đối.", cq[-1].vi_tri(), "Nghị định 30/2020, Phụ lục I, Mục II.2")
    for d in lay("co_quan_chu_quan"):
        _kiem_thanh_phan(d, tp["co_quan_chu_quan" if he == "hanh_chinh" else "co_quan_cap_tren"], so)

    sk = lay("so_ky_hieu")
    vt_loai = None
    if not sk:
        so.them(LOI, "Số, ký hiệu", "Thiếu số, ký hiệu văn bản.", None,
                "Nghị định 30/2020, Điều 8" if he == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW")
    for d in sk[:1]:
        vt_loai = kiem_so_ky_hieu(d.text, bo, so, d.vi_tri())
        _kiem_thanh_phan(d, tp["so_ky_hieu"], so)

    ng = lay("dia_danh")
    if not ng:
        so.them(LOI, "Địa danh, thời gian", "Thiếu địa danh và thời gian ban hành văn bản.", None,
                "Nghị định 30/2020, Điều 8" if he == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW")
    for d in ng[:1]:
        kiem_dia_danh_ngay(d.text, bo, so, d.vi_tri())
        _kiem_thanh_phan(d, tp["dia_danh"], so, bo_qua_can_le=(he == "dang"))

    # ---- Tên loại, trích yếu ----
    tl = lay("ten_loai")
    loai_vb = None
    cv = lay("trich_yeu_cong_van")
    if tl:
        d = tl[0]
        loai_vb = bo.loai_theo_ten(d.text)
        _kiem_thanh_phan(d, tp["ten_loai"], so)
        if vt_loai is not None and loai_vb is not None:
            if vt_loai == "" or not (vt_loai == loai_vb.viet_tat or vt_loai in loai_vb.viet_tat_khac):
                so.them(LOI, "Số, ký hiệu", f"Tên loại là \"{loai_vb.ten}\" nhưng ký hiệu không bắt đầu bằng chữ viết tắt "
                        f"\"{loai_vb.viet_tat}\".", sk[0].vi_tri() if sk else None,
                        "Nghị định 30/2020, Phụ lục III" if he == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW")
        ty = lay("trich_yeu")
        if not ty and loai_vb and loai_vb.ma not in ("giay_moi", "giay_gioi_thieu", "giay_uy_quyen", "giay_nghi_phep",
                                                      "phieu_gui", "phieu_chuyen", "phieu_bao", "giay_chung_nhan",
                                                      "bien_ban", "hop_dong"):
            so.them(CANH_BAO, "Trích yếu", "Chưa có trích yếu nội dung ngay dưới tên loại văn bản.", d.vi_tri())
        if ty and he == "hanh_chinh" and not _co_duong_ke(ty[-1], ds_all):
            so.them(CANH_BAO, "Trích yếu", "Phía dưới trích yếu có đường kẻ ngang, nét liền, độ dài 1/3–1/2 dòng chữ.",
                    ty[-1].vi_tri(), "Nghị định 30/2020, Phụ lục I, Mục II.5")
        for t in ty:
            _kiem_thanh_phan(t, tp["trich_yeu"], so)
            kiem_chu_noi_dung(t.text, so, t.vi_tri())
            if he == "dang" and t.text.strip()[:1].isupper() and re.match(r"^(Về|Về việc)\b", t.text.strip()):
                so.them(CANH_BAO, "Trích yếu", "Văn bản của Đảng: trích yếu bắt đầu bằng chữ thường, ví dụ \"về tăng cường...\".",
                        t.vi_tri(), "Hướng dẫn 05-HD/VPTW (mẫu trình bày)")
        if he == "dang" and not lay("gach_ngan"):
            so.them(CANH_BAO, "Trích yếu", "Dưới trích yếu văn bản của Đảng có dấu gạch nối (-----).", None,
                    "Hướng dẫn 05-HD/VPTW")
    elif cv:
        loai_vb = bo.loai_theo_ma("cong_van")
    if cv:
        for d in cv:
            _kiem_thanh_phan(d, tp["trich_yeu_cong_van"], so)
            if not d.text.strip().startswith("V/v "):
                so.them(LOI, "Trích yếu", "Trích yếu công văn bắt đầu bằng \"V/v\" (V hoa, v thường) và một khoảng trắng.",
                        d.vi_tri())
        if vt_loai and he == "hanh_chinh" and bo.loai_theo_viet_tat(vt_loai):
            so.them(LOI, "Số, ký hiệu", "Công văn: ký hiệu gồm chữ viết tắt tên cơ quan và đơn vị soạn thảo "
                    "(ví dụ \"Số: 05/UBND-VP\"), không ghi chữ viết tắt tên loại.", sk[0].vi_tri() if sk else None,
                    "Nghị định 30/2020, Phụ lục I, Mục II.3")
    if not tl and not cv:
        so.them(CANH_BAO, "Tên loại", "Không nhận diện được tên loại văn bản (in hoa, đậm, canh giữa) hoặc trích yếu "
                "công văn (V/v ...).", None)
    for d in lay("kinh_gui"):
        _kiem_thanh_phan(d, tp["kinh_gui"], so, bo_qua_can_le=True)
    for d in lay("tham_quyen_ban_hanh"):
        if not d.dam:
            so.them(LOI, "Thẩm quyền ban hành", "Dòng thẩm quyền ban hành (ví dụ \"CHỦ TỊCH ỦY BAN NHÂN DÂN TỈNH...\") in hoa, "
                    "đậm, canh giữa.", d.vi_tri())
    for d in lay("can_cu"):
        if not d.nghieng:
            so.them(CANH_BAO, "Căn cứ ban hành", "Phần căn cứ ban hành trình bày bằng chữ in thường, kiểu chữ nghiêng.",
                    d.vi_tri(), "Nghị định 30/2020, Phụ lục I (Mẫu 1.2)" if he == "hanh_chinh" else "")
    cc_ds = lay("can_cu")
    for i, d in enumerate(cc_ds):
        t = d.text.strip()
        cuoi = i == len(cc_ds) - 1
        if not cuoi and not t.endswith(";"):
            so.them(CANH_BAO, "Căn cứ ban hành", "Cuối mỗi căn cứ có dấu chấm phẩy (;).", d.vi_tri())
        if cuoi and not t.endswith("."):
            so.them(CANH_BAO, "Căn cứ ban hành", "Căn cứ cuối cùng kết thúc bằng dấu chấm (.).", d.vi_tri())

    for d in lay("do_khan"):
        _kiem_thanh_phan(d, tp["do_khan"], so)
    for d in lay("pham_vi"):
        _kiem_thanh_phan(d, tp["pham_vi"], so)
    for d in lay("chuong_nhan") + lay("muc_nhan"):
        _kiem_thanh_phan(d, tp["chuong_nhan"], so, nhom="Bố cục")
    for d in lay("chuong_tieu_de") + lay("muc_tieu_de"):
        _kiem_thanh_phan(d, tp["chuong_tieu_de"], so, nhom="Bố cục")
    for d in lay("dieu"):
        m = re.match(r"^(Điều\s+\d+[a-z]?\.)", d.text.strip())
        if m:
            dau = [dd for dd, _ in d.chu[:1]]
            if dau and not dau[0].dam:
                so.them(CANH_BAO if tp["dieu"].doi_chieu else LOI, "Bố cục", "Từ \"Điều\" và số thứ tự điều in đậm.",
                        d.vi_tri(), tp["dieu"].nguon)
    if he == "hanh_chinh":
        for d in lay("phu_luc_nhan"):
            _kiem_thanh_phan(d, tp["phu_luc_nhan"], so, nhom="Phụ lục")
        for d in lay("phu_luc_tieu_de"):
            _kiem_thanh_phan(d, tp["phu_luc_tieu_de"], so, nhom="Phụ lục")

    # ---- Nội dung ----
    than = _kiem_noi_dung(ds, bo, so)

    # ---- Chữ ký ----
    tq = lay("tham_quyen")
    if not tq:
        so.them(LOI, "Chữ ký", "Không nhận diện được quyền hạn, chức vụ người ký (in hoa, đậm).", None,
                "Nghị định 30/2020, Điều 8" if he == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW")
    for d in tq:
        kiem_tham_quyen(d.text, bo, so, d.vi_tri())
        _kiem_thanh_phan(d, tp["tham_quyen"], so)
    ht = lay("ho_ten")
    if tq and not ht:
        so.them(CANH_BAO, "Chữ ký", "Chưa có họ tên người ký.", None)
    if tq and ht:
        a, b = ds_all.index(tq[-1]), ds_all.index(ht[0])
        trong = sum(1 for x in ds_all[a + 1:b] if not x.text.strip())
        if b > a and trong == 0 and ds_all[a].dd.sau_pt + ds_all[b].dd.truoc_pt < 36:
            so.them(CANH_BAO, "Chữ ký", "Chưa chừa khoảng trống giữa chức vụ và họ tên người ký để ký và đóng dấu.",
                    ht[0].vi_tri())
    for d in ht:
        _kiem_thanh_phan(d, tp["ho_ten"], so)
        if re.match(r"^(GS|PGS|TS|ThS|KS|BS|CN|Ths|Th\.S)\.?\s", d.text.strip()):
            so.them(CANH_BAO, "Chữ ký", "Trước họ tên người ký không ghi học hàm, học vị (trừ văn bản của đơn vị sự nghiệp "
                    "giáo dục, y tế, khoa học... theo quy định).", d.vi_tri(), "Nghị định 30/2020, Phụ lục I, Mục II.7")

    # ---- Nơi nhận ----
    nn = lay("noi_nhan_nhan")
    loai_khong_can_nn = ("thu_cong", "giay_moi", "giay_gioi_thieu", "giay_nghi_phep", "phieu_gui", "phieu_chuyen",
                         "phieu_bao", "giay_chung_nhan", "hop_dong", "ban_thoa_thuan", "ban_ghi_nho")
    if not nn and not (loai_vb and loai_vb.ma in loai_khong_can_nn):
        so.them(LOI, "Nơi nhận", "Thiếu phần nơi nhận.", None,
                "Nghị định 30/2020, Điều 8" if he == "hanh_chinh" else "Hướng dẫn 05-HD/VPTW")
    for d in nn[:1]:
        dsn = lay("noi_nhan_ds")
        kiem_noi_nhan(d.text, [x.text for x in dsn], bo, so, d.vi_tri())
        _kiem_thanh_phan(d, tp["noi_nhan_nhan"], so)
        for x in dsn:
            _kiem_thanh_phan(x, tp["noi_nhan_ds"], so)

    kiem_nhat_quan_dau([d.text for d in ds], so)

    thong_tin = {
        "so_doan": len(ds),
        "so_doan_noi_dung": len(than),
        "so_section": len(doc.sections),
        "thanh_phan_nhan_dien": sorted({d.loai for d in ds} - {"noi_dung"}),
    }
    return KetQuaRaSoat(ten_tep=ten_tep, he_thong=he, ten_he_thong=bo.ten,
                        loai_van_ban=loai_vb.ten if loai_vb else "", loi=so.danh_sach(), thong_tin=thong_tin)
