"""Đọc định dạng "thực tế" (sau kế thừa style) của đoạn và đoạn chữ trong .docx.

Thứ tự kế thừa (đơn giản hoá theo ECMA-376): docDefaults → style của đoạn
(cả chuỗi basedOn) → style ký tự của run → định dạng trực tiếp.
"""

from __future__ import annotations

from dataclasses import dataclass

from docx.oxml.ns import qn

_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def _bool(e) -> bool | None:
    if e is None:
        return None
    v = e.get(qn("w:val"))
    return v not in ("0", "false", "off", "none")


@dataclass
class DinhDangChu:
    phong: str | None = None
    phong_theme: str | None = None
    co: float | None = None
    dam: bool = False
    nghieng: bool = False
    gach_chan: bool = False
    in_hoa_caps: bool = False
    mau: str | None = None
    to_sang: str | None = None


@dataclass
class DinhDangDoan:
    can_le: str = "trai"          # trai | giua | phai | deu
    thut_dau_pt: float = 0.0      # dương: thụt dòng đầu; âm: treo
    le_trai_pt: float = 0.0
    le_phai_pt: float = 0.0
    truoc_pt: float = 0.0
    sau_pt: float = 0.0
    dong: float = 1.0             # bội số dòng đơn (khi quy tắc auto)
    dong_quy_tac: str = "auto"    # auto | exact | atLeast
    dong_pt: float | None = None  # khi exact/atLeast
    tu_dong_cach: bool = False    # w:spacing beforeAutospacing/afterAutospacing
    co_danh_so: bool = False


class BoDocDinhDang:
    def __init__(self, doc):
        self.doc = doc
        self.styles = {}
        st_el = doc.styles.element
        for s in st_el.findall(qn("w:style")):
            self.styles[s.get(qn("w:styleId"))] = s
        self.mac_dinh_doan = None
        self.mac_dinh_chu = None
        for s in st_el.findall(qn("w:style")):
            if s.get(qn("w:type")) == "paragraph" and s.get(qn("w:default")) in ("1", "true"):
                self.mac_dinh_doan = s.get(qn("w:styleId"))
            if s.get(qn("w:type")) == "character" and s.get(qn("w:default")) in ("1", "true"):
                self.mac_dinh_chu = s.get(qn("w:styleId"))
        dd = st_el.find(qn("w:docDefaults"))
        self.dd_rpr = None
        self.dd_ppr = None
        if dd is not None:
            e = dd.find(qn("w:rPrDefault"))
            if e is not None:
                self.dd_rpr = e.find(qn("w:rPr"))
            e = dd.find(qn("w:pPrDefault"))
            if e is not None:
                self.dd_ppr = e.find(qn("w:pPr"))
        self.theme = {"minor": None, "major": None}
        try:
            for part in doc.part.package.iter_parts():
                if str(part.partname).startswith("/word/theme/"):
                    from lxml import etree

                    root = etree.fromstring(part.blob)
                    for k in ("minor", "major"):
                        f = root.find(f".//{_A}{k}Font/{_A}latin")
                        if f is not None:
                            self.theme[k] = f.get("typeface")
                    break
        except Exception:  # pragma: no cover - theme không bắt buộc
            pass
        self._cache = {}

    # -- chuỗi style --------------------------------------------------------
    def _chuoi(self, style_id):
        chuoi = []
        seen = set()
        while style_id and style_id in self.styles and style_id not in seen:
            seen.add(style_id)
            s = self.styles[style_id]
            chuoi.append(s)
            b = s.find(qn("w:basedOn"))
            style_id = b.get(qn("w:val")) if b is not None else None
        return list(reversed(chuoi))

    # -- chữ --------------------------------------------------------------
    @staticmethod
    def _ap_rpr(dd: DinhDangChu, rpr):
        if rpr is None:
            return
        rf = rpr.find(qn("w:rFonts"))
        if rf is not None:
            ten = rf.get(qn("w:ascii")) or rf.get(qn("w:hAnsi"))
            th = rf.get(qn("w:asciiTheme")) or rf.get(qn("w:hAnsiTheme"))
            if th:
                dd.phong_theme = th
                dd.phong = None
            if ten:
                dd.phong = ten
                if not th:
                    dd.phong_theme = None
        sz = rpr.find(qn("w:sz"))
        if sz is not None and sz.get(qn("w:val")):
            try:
                dd.co = int(sz.get(qn("w:val"))) / 2
            except ValueError:
                pass
        for tag, attr in (("w:b", "dam"), ("w:i", "nghieng"), ("w:caps", "in_hoa_caps")):
            v = _bool(rpr.find(qn(tag)))
            if v is not None:
                setattr(dd, attr, v)
        u = rpr.find(qn("w:u"))
        if u is not None:
            dd.gach_chan = (u.get(qn("w:val")) or "single") != "none"
        c = rpr.find(qn("w:color"))
        if c is not None:
            dd.mau = c.get(qn("w:val"))
        h = rpr.find(qn("w:highlight"))
        if h is not None:
            dd.to_sang = h.get(qn("w:val"))
        shd = rpr.find(qn("w:shd"))
        if shd is not None and shd.get(qn("w:fill")) not in (None, "auto", "FFFFFF", "ffffff"):
            dd.to_sang = shd.get(qn("w:fill"))

    def style_doan(self, p_el):
        ppr = p_el.find(qn("w:pPr"))
        if ppr is not None:
            ps = ppr.find(qn("w:pStyle"))
            if ps is not None:
                return ps.get(qn("w:val"))
        return self.mac_dinh_doan

    def chu(self, r_el, p_el) -> DinhDangChu:
        dd = DinhDangChu()
        self._ap_rpr(dd, self.dd_rpr)
        for s in self._chuoi(self.style_doan(p_el)):
            self._ap_rpr(dd, s.find(qn("w:rPr")))
        rpr = r_el.find(qn("w:rPr"))
        rs = rpr.find(qn("w:rStyle")) if rpr is not None else None
        for s in self._chuoi(rs.get(qn("w:val")) if rs is not None else None):
            self._ap_rpr(dd, s.find(qn("w:rPr")))
        self._ap_rpr(dd, rpr)
        if dd.phong_theme:
            dd.phong = self.theme["major" if "major" in dd.phong_theme.lower() else "minor"]
        if dd.co is None:
            dd.co = 10.0  # mặc định của Word khi không khai báo
        return dd

    def dau_doan(self, p_el) -> DinhDangChu:
        """Định dạng của dấu đoạn (dùng cho đoạn rỗng)."""
        dd = DinhDangChu()
        self._ap_rpr(dd, self.dd_rpr)
        for s in self._chuoi(self.style_doan(p_el)):
            self._ap_rpr(dd, s.find(qn("w:rPr")))
        ppr = p_el.find(qn("w:pPr"))
        if ppr is not None:
            self._ap_rpr(dd, ppr.find(qn("w:rPr")))
        if dd.phong_theme:
            dd.phong = self.theme["major" if "major" in dd.phong_theme.lower() else "minor"]
        if dd.co is None:
            dd.co = 10.0
        return dd

    # -- đoạn ---------------------------------------------------------------
    @staticmethod
    def _ap_ppr(dd: DinhDangDoan, ppr):
        if ppr is None:
            return
        jc = ppr.find(qn("w:jc"))
        if jc is not None:
            v = jc.get(qn("w:val"))
            dd.can_le = {"center": "giua", "both": "deu", "distribute": "deu", "right": "phai", "end": "phai",
                         "left": "trai", "start": "trai"}.get(v, "trai")
        ind = ppr.find(qn("w:ind"))
        if ind is not None:
            def g(*ks):
                for k in ks:
                    v = ind.get(qn(k))
                    if v is not None:
                        try:
                            return int(v) / 20
                        except ValueError:
                            return None
                return None
            fl = g("w:firstLine")
            hg = g("w:hanging")
            if fl is not None:
                dd.thut_dau_pt = fl
            if hg is not None:
                dd.thut_dau_pt = -hg
            l = g("w:left", "w:start")
            if l is not None:
                dd.le_trai_pt = l
            r = g("w:right", "w:end")
            if r is not None:
                dd.le_phai_pt = r
        sp = ppr.find(qn("w:spacing"))
        if sp is not None:
            for k, attr in (("w:before", "truoc_pt"), ("w:after", "sau_pt")):
                v = sp.get(qn(k))
                if v is not None:
                    setattr(dd, attr, int(v) / 20)
            if sp.get(qn("w:beforeAutospacing")) in ("1", "true") or sp.get(qn("w:afterAutospacing")) in ("1", "true"):
                dd.tu_dong_cach = True
            line = sp.get(qn("w:line"))
            rule = sp.get(qn("w:lineRule")) or "auto"
            if line is not None:
                dd.dong_quy_tac = rule
                if rule == "auto":
                    dd.dong = int(line) / 240
                    dd.dong_pt = None
                else:
                    dd.dong_pt = int(line) / 20
        if ppr.find(qn("w:numPr")) is not None:
            dd.co_danh_so = True

    def doan(self, p_el) -> DinhDangDoan:
        dd = DinhDangDoan()
        self._ap_ppr(dd, self.dd_ppr)
        for s in self._chuoi(self.style_doan(p_el)):
            self._ap_ppr(dd, s.find(qn("w:pPr")))
        self._ap_ppr(dd, p_el.find(qn("w:pPr")))
        return dd
