"""Soạn thảo văn bản .docx đúng thể thức (hành chính / Đảng)."""

from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

from . import quy_dinh as qd
from .do_rong_chu import do_rong_pt

VUNG_TRINH_BAY_MM = 210 - 30 - 15  # rộng vùng trình bày với lề mặc định


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def lam_sach(s: str) -> str:
    """NFC, bỏ khoảng trắng thừa, bỏ khoảng trắng trước dấu câu."""
    s = nfc(s).replace("\u00a0", " ").replace("\t", " ")
    s = re.sub(r" {2,}", " ", s).strip()
    s = re.sub(r" +([,.;:!?)])", r"\1", s)
    s = re.sub(r"\( +", "(", s)
    return s


@dataclass
class ThongTinVanBan:
    he_thong: str = "hanh_chinh"          # "hanh_chinh" | "dang"
    loai: str = "quyet_dinh"
    co_quan_chu_quan: str = ""             # ND30: cơ quan chủ quản; Đảng: cơ quan cấp trên
    co_quan_ban_hanh: str = ""
    viet_tat_co_quan: str = ""             # UBND, TU, ĐU...
    don_vi_soan_thao: str = ""             # công văn ND30: UBND-VP -> "VP"
    so: int | None = None                  # None: để trống cho văn thư ghi
    dia_danh: str = "Hà Nội"
    ngay: date | None = None               # None: để trống ngày, tháng
    nam: int | None = None
    trich_yeu: str = ""
    tham_quyen_ban_hanh: str = ""          # "CHỦ TỊCH ỦY BAN NHÂN DÂN TỈNH ..." (quyết định...)
    can_cu: list = field(default_factory=list)
    dong_quyet_dinh: str | None = None     # "QUYẾT ĐỊNH:"/"QUYẾT NGHỊ:"; None = tự chọn
    kinh_gui: list = field(default_factory=list)
    noi_dung: str = ""
    dong_ky: list = field(default_factory=list)       # ["TM. ỦY BAN NHÂN DÂN", "CHỦ TỊCH"]
    ho_ten: str = ""
    dong_ky_ben_trai: list = field(default_factory=list)  # biên bản, hợp đồng: bên trái
    ho_ten_ben_trai: str = ""
    noi_nhan: list = field(default_factory=list)
    luu: str = ""                          # ND30: "VT, TCCB." ; Đảng: "Văn phòng Tỉnh ủy"
    do_khan: str = ""                      # HỎA TỐC / THƯỢNG KHẨN / KHẨN
    pham_vi_luu_hanh: str = ""
    dia_chi: str = ""                      # địa chỉ, ĐT, email (ô 13)
    co_chu_noi_dung: float = 14
    gian_dong: float = 1.2                 # bội số dòng đơn

    @property
    def bo(self) -> qd.BoQuyTac:
        return qd.BO_QUY_TAC[self.he_thong]

    @property
    def loai_vb(self) -> qd.LoaiVanBan:
        return self.bo.loai_theo_ma(self.loai)

    @classmethod
    def tu_dict(cls, d: dict) -> "ThongTinVanBan":
        d = dict(d)
        ngay = d.get("ngay")
        if isinstance(ngay, str):
            d["ngay"] = date.fromisoformat(ngay) if ngay.strip() else None
        so = d.get("so")
        if isinstance(so, str):
            d["so"] = int(so) if so.strip().isdigit() else None
        nam = d.get("nam")
        if isinstance(nam, str):
            d["nam"] = int(nam) if nam.strip().isdigit() else None
        for k in ("can_cu", "kinh_gui", "dong_ky", "dong_ky_ben_trai", "noi_nhan"):
            if isinstance(d.get(k), str):
                d[k] = [x for x in (y.strip() for y in d[k].splitlines()) if x]
        for k in ("co_chu_noi_dung", "gian_dong"):
            if isinstance(d.get(k), str) and d[k].strip():
                d[k] = float(d[k].replace(",", "."))
        hop_le = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in hop_le and v is not None})


# ---------------------------------------------------------------------------
# Chuỗi thể thức
# ---------------------------------------------------------------------------

def chuoi_so_ky_hieu(tt: ThongTinVanBan) -> str:
    l = tt.loai_vb
    cq = lam_sach(tt.viet_tat_co_quan).upper() or "..."
    so = f"{tt.so:02d}" if tt.so else "    "
    if tt.he_thong == "dang":
        ky_hieu = f"{l.viet_tat}/{cq}"
        return f"Số {so}-{ky_hieu}" if tt.so else f"Số      -{ky_hieu}"
    if l.ma == "cong_van":
        dv = lam_sach(tt.don_vi_soan_thao).upper()
        ky_hieu = f"{cq}-{dv}" if dv else cq
    elif l.viet_tat:
        ky_hieu = f"{l.viet_tat}-{cq}"
    else:
        ky_hieu = cq
    return f"Số: {so}/{ky_hieu}" if tt.so else f"Số:       /{ky_hieu}"


def chuoi_ngay(tt: ThongTinVanBan) -> str:
    dd = lam_sach(tt.dia_danh) or "..."
    if tt.ngay:
        n = tt.ngay
        thang = f"{n.month:02d}" if n.month <= 2 else str(n.month)
        return f"{dd}, ngày {n.day:02d} tháng {thang} năm {n.year}"
    nam = tt.nam or date.today().year
    return f"{dd}, ngày      tháng      năm {nam}"


def _dong_quyet_dinh_mac_dinh(tt: ThongTinVanBan) -> str:
    if tt.dong_quyet_dinh is not None:
        return tt.dong_quyet_dinh
    if not tt.can_cu and not tt.tham_quyen_ban_hanh:
        return ""
    return {"quyet_dinh": "QUYẾT ĐỊNH:", "nghi_quyet": "QUYẾT NGHỊ:"}.get(tt.loai, "")


# ---------------------------------------------------------------------------
# Tiện ích XML
# ---------------------------------------------------------------------------

def _dat_phong(run, co: float, dam=False, nghieng=False, gach_chan=False):
    f = run.font
    f.name = qd.PHONG_CHU
    f.size = Pt(co)
    f.bold = dam
    f.italic = nghieng
    f.underline = gach_chan
    f.color.rgb = RGBColor(0, 0, 0)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(k), qd.PHONG_CHU)


def _dat_doan(p, can="giua", truoc=0, sau=0, gian_dong=1.0, thut_dau=None, le_trai=None, le_phai=None,
              gian_dong_exact=None):
    pf = p.paragraph_format
    pf.alignment = {
        "giua": WD_ALIGN_PARAGRAPH.CENTER,
        "deu": WD_ALIGN_PARAGRAPH.JUSTIFY,
        "trai": WD_ALIGN_PARAGRAPH.LEFT,
        "phai": WD_ALIGN_PARAGRAPH.RIGHT,
    }[can]
    pf.space_before = Pt(truoc)
    pf.space_after = Pt(sau)
    if gian_dong_exact is not None:
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        pf.line_spacing = Pt(gian_dong_exact)
    else:
        pf.line_spacing = gian_dong
    pf.first_line_indent = Cm(thut_dau) if thut_dau is not None else Cm(0)
    pf.left_indent = Pt(le_trai) if le_trai is not None else Pt(0)
    pf.right_indent = Pt(le_phai) if le_phai is not None else Pt(0)
    pf.widow_control = True


def _them_doan(noi_chua, chu: str, co: float, dam=False, nghieng=False, gach_chan=False, **kw):
    p = noi_chua.add_paragraph()
    _dat_doan(p, **kw)
    if chu:
        _them_chu(p, chu, co, dam, nghieng, gach_chan)
    _dat_co_dau_doan(p, co)
    return p


def _them_chu(p, chu, co, dam=False, nghieng=False, gach_chan=False):
    r = p.add_run(chu)
    _dat_phong(r, co, dam, nghieng, gach_chan)
    return r


def _dat_co_dau_doan(p, co):
    """Đặt phông/cỡ cho dấu đoạn (để dòng trống cũng là Times New Roman)."""
    ppr = p._p.get_or_add_pPr()
    rpr = ppr.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        ppr.append(rpr)
    for tag in ("w:rFonts", "w:sz", "w:szCs"):
        old = rpr.find(qn(tag))
        if old is not None:
            rpr.remove(old)
    rf = OxmlElement("w:rFonts")
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(k), qd.PHONG_CHU)
    rpr.append(rf)
    for tag in ("w:sz", "w:szCs"):
        e = OxmlElement(tag)
        e.set(qn("w:val"), str(int(round(co * 2))))
        rpr.append(e)


def _vien_doan(p, canh=("bottom",), do_day_8=6, khoang=1):
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    for c in canh:
        e = OxmlElement(f"w:{c}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), str(do_day_8))
        e.set(qn("w:space"), str(khoang))
        e.set(qn("w:color"), "000000")
        bdr.append(e)
    # pBdr phải đứng trước spacing/ind/jc theo lược đồ OOXML
    vi_tri = None
    for tag in ("w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct",
                "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd", "w:snapToGrid",
                "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
                "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId",
                "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange"):
        vi_tri = ppr.find(qn(tag))
        if vi_tri is not None:
            break
    if vi_tri is not None:
        vi_tri.addprevious(bdr)
    else:
        ppr.append(bdr)


def _duong_ke(noi_chua, rong_cot_pt: float, dai_pt: float, sau: float = 0):
    """Đường kẻ ngang nét liền, dài ``dai_pt``, đặt cân đối trong cột."""
    p = noi_chua.add_paragraph()
    le = max(0.0, (rong_cot_pt - dai_pt) / 2)
    _dat_doan(p, can="giua", le_trai=le, le_phai=le, gian_dong_exact=1, sau=sau)
    _dat_co_dau_doan(p, 1)
    _vien_doan(p, ("bottom",), do_day_8=6, khoang=0)
    return p


def _o_bang(cell, rong_pt):
    tcpr = cell._tc.get_or_add_tcPr()
    w = tcpr.find(qn("w:tcW"))
    if w is None:
        w = OxmlElement("w:tcW")
        tcpr.insert(0, w)
    w.set(qn("w:w"), str(int(rong_pt * 20)))
    w.set(qn("w:type"), "dxa")


def _bang_khong_vien(doc, so_dong, rong_cac_cot_pt):
    t = doc.add_table(rows=so_dong, cols=len(rong_cac_cot_pt))
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    tbl = t._tbl
    tblpr = tbl.tblPr
    for tag in ("w:tblStyle", "w:tblBorders", "w:tblCellMar", "w:tblLayout", "w:tblInd", "w:tblW"):
        e = tblpr.find(qn(tag))
        if e is not None:
            tblpr.remove(e)
    tw = OxmlElement("w:tblW")
    tw.set(qn("w:w"), str(int(sum(rong_cac_cot_pt) * 20)))
    tw.set(qn("w:type"), "dxa")
    tblpr.append(tw)
    ind = OxmlElement("w:tblInd")
    ind.set(qn("w:w"), "0")
    ind.set(qn("w:type"), "dxa")
    tblpr.append(ind)
    borders = OxmlElement("w:tblBorders")
    for c in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{c}")
        e.set(qn("w:val"), "nil")
        borders.append(e)
    tblpr.append(borders)
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tblpr.append(lay)
    mar = OxmlElement("w:tblCellMar")
    for c in ("left", "right"):
        e = OxmlElement(f"w:{c}")
        e.set(qn("w:w"), "0")
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tblpr.append(mar)
    grid = tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), rong_cac_cot_pt):
        gc.set(qn("w:w"), str(int(w * 20)))
    for row in t.rows:
        for cell, w in zip(row.cells, rong_cac_cot_pt):
            _o_bang(cell, w)
            # bỏ đoạn rỗng mặc định
            for p in list(cell.paragraphs):
                p._p.getparent().remove(p._p)
    return t


def _so_trang(section, co: float):
    """Số trang: giữa lề trên, không hiển thị ở trang thứ nhất."""
    section.different_first_page_header_footer = True
    hdr = section.header
    hdr.is_linked_to_previous = False
    p = hdr.paragraphs[0] if hdr.paragraphs else hdr.add_paragraph()
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    _dat_doan(p, can="giua")
    _dat_co_dau_doan(p, co)

    def _r(fld_type=None, text=None):
        r = p.add_run()
        _dat_phong(r, co)
        if fld_type:
            e = OxmlElement("w:fldChar")
            e.set(qn("w:fldCharType"), fld_type)
            r._r.append(e)
        if text is not None:
            e = OxmlElement("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = text
            r._r.append(e)
        return r

    _r("begin")
    _r(text=" PAGE ")
    _r("separate")
    rr = _r()
    rr.text = "2"
    _r("end")
    # trang đầu: đầu trang rỗng
    fp = section.first_page_header
    fp.is_linked_to_previous = False
    if not fp.paragraphs:
        fp.add_paragraph()
    _dat_co_dau_doan(fp.paragraphs[0], co)
    for ft in (section.footer, section.first_page_footer):
        ft.is_linked_to_previous = False
        if ft.paragraphs:
            _dat_co_dau_doan(ft.paragraphs[0], co)


# ---------------------------------------------------------------------------
# Nội dung
# ---------------------------------------------------------------------------

_RE_PHAN_CHUONG = re.compile(r"^(Phần|PHẦN|Chương|CHƯƠNG)\s+([IVXLCDM]+|THỨ\s+\S+|thứ\s+\S+)\s*$")
_RE_MUC = re.compile(r"^(Mục|MỤC|Tiểu mục)\s+\d+\s*$")
_RE_DIEU = re.compile(r"^(Điều\s+\d+[a-z]?\.)\s*(.*)$")
_RE_LA_MA = re.compile(r"^([IVXLCDM]+\.)\s+(.*)$")
_RE_PHU_LUC = re.compile(r"^(Phụ lục|PHỤ LỤC)(\s+[IVXLCDM0-9]+)?\s*$")


def _ghi_noi_dung(doc, tt: ThongTinVanBan):
    bo = tt.bo
    co = tt.co_chu_noi_dung
    thut = bo.thut_dau_dong_cm[1]
    cho_tieu_de = False
    for dong in (tt.noi_dung or "").splitlines():
        dong = lam_sach(dong)
        if not dong:
            continue
        if cho_tieu_de:
            _them_doan(doc, dong.upper(), co, dam=True, can="giua", sau=6, gian_dong=tt.gian_dong)
            cho_tieu_de = False
            continue
        if _RE_PHAN_CHUONG.match(dong) or _RE_MUC.match(dong):
            dau = dong[0].upper() + dong[1:].lower()
            dau = re.sub(r"\b([ivxlcdm]+)$", lambda m: m.group(1).upper(), dau)
            _them_doan(doc, dau, co, dam=True, can="giua", truoc=6, gian_dong=tt.gian_dong)
            cho_tieu_de = True
            continue
        if _RE_PHU_LUC.match(dong):
            _them_doan(doc, dong[0] + dong[1:].lower().replace("lục", "lục"), co, dam=True, can="giua",
                       truoc=6, gian_dong=tt.gian_dong)
            cho_tieu_de = True
            continue
        m = _RE_DIEU.match(dong)
        if m:
            p = doc.add_paragraph()
            _dat_doan(p, can="deu", sau=6, gian_dong=tt.gian_dong, thut_dau=thut)
            _them_chu(p, m.group(1), co, dam=True)
            phan_con = m.group(2)
            if phan_con:
                la_tieu_de = len(phan_con) <= 120 and not phan_con.rstrip().endswith((".", ";", ":"))
                _them_chu(p, " " + phan_con, co, dam=la_tieu_de)
            _dat_co_dau_doan(p, co)
            continue
        m = _RE_LA_MA.match(dong)
        if m and len(dong) <= 150:
            _them_doan(doc, dong, co, dam=True, can="deu", sau=6, gian_dong=tt.gian_dong, thut_dau=thut)
            continue
        _them_doan(doc, dong, co, can="deu", sau=6, gian_dong=tt.gian_dong, thut_dau=thut)


# ---------------------------------------------------------------------------
# Tạo văn bản
# ---------------------------------------------------------------------------

def tao_van_ban(tt: ThongTinVanBan) -> Document:
    bo = tt.bo
    tp = bo.thanh_phan
    l = tt.loai_vb
    dang = tt.he_thong == "dang"

    doc = Document()
    # Kiểu Normal: Times New Roman, màu đen, không giãn đoạn
    st = doc.styles["Normal"]
    st.font.name = qd.PHONG_CHU
    st.font.size = Pt(tt.co_chu_noi_dung)
    st.font.color.rgb = RGBColor(0, 0, 0)
    rpr = st.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(k), qd.PHONG_CHU)
    for k in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rf.get(qn(k)) is not None:
            del rf.attrib[qn(k)]
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.space_before = Pt(0)
    st.paragraph_format.line_spacing = 1.0
    # bỏ phông theme trong docDefaults
    dd = doc.styles.element.find(qn("w:docDefaults"))
    if dd is not None:
        for rfd in dd.iter(qn("w:rFonts")):
            for k in list(rfd.attrib):
                del rfd.attrib[k]
            for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
                rfd.set(qn(k), qd.PHONG_CHU)
        for sp in dd.iter(qn("w:spacing")):
            sp.set(qn("w:after"), "0")
            sp.set(qn("w:line"), "240")
            sp.set(qn("w:lineRule"), "auto")

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.orientation = WD_ORIENT.PORTRAIT
    le = bo.le_mac_dinh_mm
    sec.top_margin, sec.bottom_margin = Mm(le["tren"]), Mm(le["duoi"])
    sec.left_margin, sec.right_margin = Mm(le["trai"]), Mm(le["phai"])
    sec.header_distance, sec.footer_distance = Mm(10), Mm(10)
    _so_trang(sec, tp["so_trang"].co_max)

    rong = (210 - le["trai"] - le["phai"]) * 72 / 25.4  # pt

    # ---- Phần đầu (ô 1–4) ----
    so_kh = chuoi_so_ky_hieu(tt)
    ngay = chuoi_ngay(tt)
    cq_tren = lam_sach(tt.co_quan_chu_quan).upper()
    cq = lam_sach(tt.co_quan_ban_hanh).upper() or "TÊN CƠ QUAN BAN HÀNH"

    if dang:
        c_td = tp["tieu_de_dang"].co_max
        c_ng = tp["dia_danh"].co_max
        rong_phai = max(do_rong_pt(qd.TIEU_DE_DANG, c_td, dam=True), do_rong_pt(ngay, c_ng, nghieng=True)) + 12
    else:
        c_ng = tp["dia_danh"].co_max
        c_qh = tp["quoc_hieu"].co_max
        c_tn = tp["tieu_ngu"].co_max
        rong_phai = max(do_rong_pt(qd.QUOC_HIEU, c_qh, dam=True), do_rong_pt(qd.TIEU_NGU, c_tn, dam=True),
                        do_rong_pt(ngay, c_ng, nghieng=True)) + 12
        if rong_phai > rong - 170:
            c_qh = tp["quoc_hieu"].co_min
            c_ng = tp["dia_danh"].co_min
            rong_phai = max(do_rong_pt(qd.QUOC_HIEU, c_qh, dam=True), do_rong_pt(qd.TIEU_NGU, c_tn, dam=True),
                            do_rong_pt(ngay, c_ng, nghieng=True)) + 12
        # Tên cơ quan dài: thu hẹp cột phải bằng cỡ chữ nhỏ nhất cho phép
        can_trai = max([do_rong_pt(cq_tren, tp["co_quan_chu_quan"].co_min)] if cq_tren else [0]) + 8
        can_trai = max(can_trai, max(do_rong_pt(d, tp["co_quan_ban_hanh"].co_min, dam=True) for d in cq.split("\n")) + 8)
        if rong - rong_phai < can_trai:
            c_qh = tp["quoc_hieu"].co_min
            c_ng = tp["dia_danh"].co_min
            rong_phai = max(do_rong_pt(qd.QUOC_HIEU, c_qh, dam=True), do_rong_pt(qd.TIEU_NGU, c_tn, dam=True),
                            do_rong_pt(ngay, c_ng, nghieng=True)) + 8
    rong_phai = min(rong_phai, rong - 170)
    rong_trai = rong - rong_phai

    bang = _bang_khong_vien(doc, 2, [rong_trai, rong_phai])
    tr1, ph1 = bang.rows[0].cells
    tr2, ph2 = bang.rows[1].cells

    if dang:
        c_tren = tp["co_quan_cap_tren"].co_max
        c_cq = tp["co_quan_ban_hanh"].co_max
        if cq_tren:
            _them_doan(tr1, cq_tren, c_tren)
        _them_doan(tr1, cq, c_cq, dam=True)
        _them_doan(tr1, "*", c_cq)
        _them_doan(ph1, qd.TIEU_DE_DANG, c_td, dam=True)
        _duong_ke(ph1, rong_phai, do_rong_pt(qd.TIEU_DE_DANG, c_td, dam=True))
        _them_doan(tr2, so_kh, tp["so_ky_hieu"].co_max)
        if l.ma == "cong_van" and tt.trich_yeu:
            _them_doan(tr2, _vv(tt.trich_yeu), tp["trich_yeu_cong_van"].co_max, nghieng=True)
        _them_doan(ph2, ngay, c_ng, nghieng=True, can="phai")
    else:
        c_cq = tp["co_quan_ban_hanh"].co_max
        c_tren = tp["co_quan_chu_quan"].co_max
        # Tên cơ quan dài: dùng cỡ nhỏ nhất cho phép (12) để hạn chế xuống dòng
        if cq_tren and do_rong_pt(cq_tren, c_tren) > rong_trai - 4:
            c_tren = tp["co_quan_chu_quan"].co_min
        if any(do_rong_pt(d, c_cq, dam=True) > rong_trai - 4 for d in cq.split("\n")):
            c_cq = tp["co_quan_ban_hanh"].co_min
        if cq_tren:
            _them_doan(tr1, cq_tren, c_tren)
        dong_cq = cq.split("\n")
        for d in dong_cq:
            _them_doan(tr1, d, c_cq, dam=True)
        dai_cq = max(do_rong_pt(d, c_cq, dam=True) for d in dong_cq)
        _duong_ke(tr1, rong_trai, min(dai_cq, rong_trai) * 0.4)
        _them_doan(ph1, qd.QUOC_HIEU, c_qh, dam=True)
        _them_doan(ph1, qd.TIEU_NGU, c_tn, dam=True)
        _duong_ke(ph1, rong_phai, do_rong_pt(qd.TIEU_NGU, c_tn, dam=True))
        _them_doan(tr2, so_kh, tp["so_ky_hieu"].co_max, truoc=6)
        if l.ma == "cong_van" and tt.trich_yeu:
            _them_doan(tr2, _vv(tt.trich_yeu), tp["trich_yeu_cong_van"].co_max, truoc=0)
        _them_doan(ph2, ngay, c_ng, nghieng=True, truoc=6)

    if tt.do_khan:
        khan = lam_sach(tt.do_khan).upper()
        c_k = tp["do_khan"].co_max
        p = _them_doan(tr2, khan, c_k, dam=True, truoc=6,
                       le_trai=max(0, (rong_trai - do_rong_pt(khan, c_k, dam=True) - 12) / 2),
                       le_phai=max(0, (rong_trai - do_rong_pt(khan, c_k, dam=True) - 12) / 2))
        _vien_doan(p, ("top", "left", "bottom", "right"), do_day_8=6, khoang=4)
    if tt.pham_vi_luu_hanh:
        _them_doan(tr2, lam_sach(tt.pham_vi_luu_hanh).upper(), tp["pham_vi"].co_max, dam=True, truoc=6)

    # ---- Tên loại, trích yếu (ô 5) ----
    if l.co_ten_loai:
        _them_doan(doc, l.ten.upper(), tp["ten_loai"].co_max, dam=True, truoc=18 if not dang else 12)
        if tt.trich_yeu:
            ty = lam_sach(tt.trich_yeu)
            c_ty = tp["trich_yeu"].co_max if dang else tp["trich_yeu"].co_min
            _them_doan(doc, ty, c_ty, dam=True)
            if dang:
                _them_doan(doc, "-----", c_ty, sau=6)
            else:
                dai = min(do_rong_pt(ty, c_ty, dam=True), rong)
                _duong_ke(doc, rong, dai * 0.4, sau=12)
        elif not dang:
            dai = do_rong_pt(l.ten.upper(), tp["ten_loai"].co_max, dam=True)
            _duong_ke(doc, rong, max(dai, rong / 3), sau=12)
        else:
            _them_doan(doc, "-----", tp["ten_loai"].co_max)
    else:
        _them_doan(doc, "", tt.co_chu_noi_dung)

    # Kính gửi (công văn, tờ trình...)
    if tt.kinh_gui:
        _ghi_kinh_gui(doc, tt, rong)

    # Thẩm quyền ban hành & căn cứ
    if tt.tham_quyen_ban_hanh:
        _them_doan(doc, lam_sach(tt.tham_quyen_ban_hanh).upper(), tt.co_chu_noi_dung, dam=True, truoc=12, sau=6,
                   gian_dong=tt.gian_dong)
    for i, cc in enumerate(tt.can_cu):
        cc = lam_sach(cc).rstrip(";.,")
        cc += "." if i == len(tt.can_cu) - 1 else ";"
        _them_doan(doc, cc, tt.co_chu_noi_dung, nghieng=True, can="deu", sau=6, gian_dong=tt.gian_dong,
                   thut_dau=bo.thut_dau_dong_cm[1])
    dqd = _dong_quyet_dinh_mac_dinh(tt)
    if dqd:
        _them_doan(doc, dqd, tt.co_chu_noi_dung, dam=True, truoc=6, sau=6, gian_dong=tt.gian_dong)

    _ghi_noi_dung(doc, tt)

    # ---- Chữ ký, nơi nhận (ô 7, 9) ----
    _ghi_chu_ky_noi_nhan(doc, tt, rong)

    if tt.dia_chi:
        p = _them_doan(doc, lam_sach(tt.dia_chi), tp["dia_chi"].co_min if "dia_chi" in tp else 11, can="giua",
                       truoc=24)
        _vien_doan(p, ("top",), do_day_8=6, khoang=2)
    return doc


def _vv(trich_yeu: str) -> str:
    ty = lam_sach(trich_yeu)
    ty = re.sub(r"^(v/v|V/V|V/v|v/V)\s*", "", ty)
    return "V/v " + ty


def _ghi_kinh_gui(doc, tt: ThongTinVanBan, rong: float):
    co = tt.bo.thanh_phan["kinh_gui"].co_max
    nhan = "Kính gửi:"
    ds = [lam_sach(x).rstrip(";.,") for x in tt.kinh_gui]
    if len(ds) == 1:
        _them_doan(doc, f"{nhan} {ds[0]}.", co, can="giua", truoc=6, sau=6)
        return
    le = rong * 0.18
    rong_nhan = do_rong_pt(nhan + " ", co)
    for i, x in enumerate(ds):
        cuoi = "." if i == len(ds) - 1 else ";"
        p = doc.add_paragraph()
        _dat_doan(p, can="trai", truoc=6 if i == 0 else 0, sau=6 if i == len(ds) - 1 else 0,
                  le_trai=le + rong_nhan)
        p.paragraph_format.first_line_indent = Pt(-rong_nhan) if i == 0 else Pt(0)
        _them_chu(p, (nhan + " " if i == 0 else "") + "- " + x + cuoi, co)
        _dat_co_dau_doan(p, co)


def _ghi_khoi_ky(cell, dong_ky, ho_ten, tp, khoang_trong=4):
    c = tp["tham_quyen"].co_max
    for d in dong_ky:
        _them_doan(cell, lam_sach(d).upper(), c, dam=True)
    for _ in range(khoang_trong):
        _them_doan(cell, "", c)
    if ho_ten:
        _them_doan(cell, lam_sach(ho_ten), tp["ho_ten"].co_max, dam=True)


def _ghi_noi_nhan(cell, tt: ThongTinVanBan):
    tp = tt.bo.thanh_phan
    dang = tt.he_thong == "dang"
    nn = tp["noi_nhan_nhan"]
    ds = tp["noi_nhan_ds"]
    if dang:
        _them_doan(cell, "Nơi nhận:", nn.co_max, gach_chan=True, can="trai")
    else:
        _them_doan(cell, "Nơi nhận:", nn.co_max, dam=True, nghieng=True, can="trai")
    muc = [lam_sach(x).lstrip("-– ").rstrip(";.,") for x in tt.noi_nhan if lam_sach(x)]
    luu = lam_sach(tt.luu).lstrip("-– ").rstrip(";.,")
    if dang:
        dong_luu = "Lưu " + (luu or "Văn phòng")
        dong_luu = re.sub(r"^Lưu\s*:?\s*Lưu\s*:?\s*", "Lưu ", dong_luu)
    else:
        luu = re.sub(r"^Lưu\s*:\s*", "", luu)
        phan = [x.strip() for x in luu.split(",") if x.strip()]
        if "VT" not in [x.upper() for x in phan]:
            phan.insert(0, "VT")
        dong_luu = "Lưu: " + ", ".join(phan)
    tat_ca = muc + [dong_luu]
    for i, x in enumerate(tat_ca):
        cuoi = "." if i == len(tat_ca) - 1 else ";"
        _them_doan(cell, "- " + x + cuoi, ds.co_max, can="trai")


def _ghi_chu_ky_noi_nhan(doc, tt: ThongTinVanBan, rong: float):
    tp = tt.bo.thanh_phan
    hai_ben = bool(tt.dong_ky_ben_trai)
    _them_doan(doc, "", tt.co_chu_noi_dung)
    if hai_ben:
        bang = _bang_khong_vien(doc, 1, [rong / 2, rong / 2])
        trai, phai = bang.rows[0].cells
        _ghi_khoi_ky(trai, tt.dong_ky_ben_trai, tt.ho_ten_ben_trai, tp)
        _ghi_khoi_ky(phai, tt.dong_ky or ["NGƯỜI KÝ"], tt.ho_ten, tp)
        if tt.noi_nhan or tt.luu:
            bang2 = _bang_khong_vien(doc, 1, [rong * 0.5, rong * 0.5])
            _ghi_noi_nhan(bang2.rows[0].cells[0], tt)
            _them_doan(bang2.rows[0].cells[1], "", tt.co_chu_noi_dung)
        return
    rong_nn = rong * 0.46
    bang = _bang_khong_vien(doc, 1, [rong_nn, rong - rong_nn])
    trai, phai = bang.rows[0].cells
    if tt.noi_nhan or tt.luu or tt.loai_vb.ma != "thu_cong":
        _ghi_noi_nhan(trai, tt)
    else:
        _them_doan(trai, "", tt.co_chu_noi_dung)
    _ghi_khoi_ky(phai, tt.dong_ky or ["CHỨC VỤ NGƯỜI KÝ"], tt.ho_ten, tp)


def luu_bytes(doc: Document) -> bytes:
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Dữ liệu mẫu cho từng loại
# ---------------------------------------------------------------------------

def mau(he_thong: str, loai: str) -> ThongTinVanBan:
    """Thông tin mẫu (để thử và làm khung soạn thảo)."""
    nam = date.today().year
    ngay = date(nam, 1, 5)
    if he_thong == "dang":
        tt = ThongTinVanBan(
            he_thong="dang", loai=loai, co_quan_chu_quan="ĐẢNG BỘ TỈNH NINH BÌNH", co_quan_ban_hanh="TỈNH ỦY",
            viet_tat_co_quan="TU", so=5, dia_danh="Ninh Bình", ngay=ngay,
            trich_yeu="về tăng cường công tác chuyển đổi số trong các cơ quan đảng",
            noi_dung=("I. MỤC ĐÍCH, YÊU CẦU\n1. Mục đích\nNâng cao chất lượng, hiệu quả công tác văn phòng cấp ủy.\n"
                      "2. Yêu cầu\na) Bám sát chủ trương của Trung ương;\nb) Bảo đảm tiến độ, chất lượng.\n"
                      "II. NHIỆM VỤ, GIẢI PHÁP\n1. Các cấp ủy, tổ chức đảng quán triệt, tổ chức thực hiện nghiêm túc."),
            dong_ky=["T/M BAN THƯỜNG VỤ", "BÍ THƯ"], ho_ten="Nguyễn Văn A",
            noi_nhan=["Ban Bí thư Trung ương Đảng (để báo cáo)", "Các huyện ủy, thành ủy trực thuộc"],
            luu="Văn phòng Tỉnh ủy",
        )
        l = tt.loai_vb
        if l.ma == "cong_van":
            tt.noi_dung = ("Thực hiện Kế hoạch số 12-KH/TU ngày 15 tháng 12 năm 2025 của Ban Thường vụ Tỉnh ủy về chuyển "
                           "đổi số trong các cơ quan đảng, Văn phòng Tỉnh ủy đề nghị các huyện ủy, thành ủy báo cáo kết quả "
                           "thực hiện trước ngày 30 tháng 01 năm 2026.")
            tt.trich_yeu = "triển khai kế hoạch chuyển đổi số"
            tt.kinh_gui = ["Các huyện ủy, thành ủy trực thuộc Tỉnh ủy"]
            tt.dong_ky = ["T/L BAN THƯỜNG VỤ", "CHÁNH VĂN PHÒNG"]
        if l.ma == "quyet_dinh":
            tt.trich_yeu = "về việc thành lập Tổ công tác chuyển đổi số"
            tt.tham_quyen_ban_hanh = "BAN THƯỜNG VỤ TỈNH ỦY NINH BÌNH"
            tt.can_cu = ["Căn cứ Điều lệ Đảng", "Căn cứ Quy chế làm việc của Tỉnh ủy"]
            tt.noi_dung = "Điều 1. Thành lập Tổ công tác chuyển đổi số của Tỉnh ủy.\nĐiều 2. Quyết định có hiệu lực từ ngày ký."
        if l.ma == "bien_ban":
            tt.dong_ky_ben_trai = ["THƯ KÝ"]
            tt.ho_ten_ben_trai = "Trần Thị B"
            tt.dong_ky = ["CHỦ TRÌ"]
        return tt

    tt = ThongTinVanBan(
        he_thong="hanh_chinh", loai=loai, co_quan_chu_quan="ỦY BAN NHÂN DÂN TỈNH NINH BÌNH",
        co_quan_ban_hanh="SỞ NỘI VỤ", viet_tat_co_quan="SNV", don_vi_soan_thao="VP", so=5,
        dia_danh="Ninh Bình", ngay=ngay,
        trich_yeu="Về việc tăng cường công tác văn thư, lưu trữ",
        noi_dung=("Thực hiện Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 của Chính phủ về công tác văn thư, "
                  "Sở Nội vụ yêu cầu các phòng, đơn vị thực hiện tốt các nội dung sau:\n"
                  "1. Thực hiện đúng thể thức và kỹ thuật trình bày văn bản.\n"
                  "2. Lập hồ sơ và nộp lưu hồ sơ, tài liệu vào Lưu trữ cơ quan đúng thời hạn."),
        dong_ky=["GIÁM ĐỐC"], ho_ten="Nguyễn Văn A",
        noi_nhan=["Như trên", "Lãnh đạo Sở"], luu="VT, VP",
    )
    l = tt.loai_vb
    if l.ma == "cong_van":
        tt.trich_yeu = "tăng cường công tác văn thư, lưu trữ"
        tt.kinh_gui = ["Các phòng, đơn vị thuộc Sở"]
    elif l.ma == "quyet_dinh":
        tt.trich_yeu = "Về việc ban hành Quy chế công tác văn thư"
        tt.tham_quyen_ban_hanh = "GIÁM ĐỐC SỞ NỘI VỤ"
        tt.can_cu = ["Căn cứ Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 của Chính phủ về công tác văn thư",
                     "Theo đề nghị của Chánh Văn phòng Sở"]
        tt.noi_dung = ("Điều 1. Ban hành kèm theo Quyết định này Quy chế công tác văn thư của Sở Nội vụ.\n"
                       "Điều 2. Quyết định này có hiệu lực kể từ ngày ký.\n"
                       "Điều 3. Chánh Văn phòng Sở, Trưởng các phòng, đơn vị thuộc Sở chịu trách nhiệm thi hành Quyết định này.")
        tt.noi_nhan = ["Như Điều 3", "Lãnh đạo Sở"]
    elif l.ma == "to_trinh":
        tt.kinh_gui = ["Ủy ban nhân dân tỉnh Ninh Bình"]
    elif l.ma in ("bien_ban",):
        tt.dong_ky_ben_trai = ["THƯ KÝ"]
        tt.ho_ten_ben_trai = "Trần Thị B"
        tt.dong_ky = ["CHỦ TỌA"]
    elif l.ma in ("hop_dong", "ban_thoa_thuan", "ban_ghi_nho"):
        tt.dong_ky_ben_trai = ["ĐẠI DIỆN BÊN A", "GIÁM ĐỐC"]
        tt.ho_ten_ben_trai = "Trần Văn C"
        tt.dong_ky = ["ĐẠI DIỆN BÊN B", "GIÁM ĐỐC"]
    elif l.ma in ("giay_moi", "giay_gioi_thieu", "giay_uy_quyen", "giay_nghi_phep", "phieu_gui", "phieu_chuyen",
                  "phieu_bao"):
        tt.trich_yeu = ""
    return tt
