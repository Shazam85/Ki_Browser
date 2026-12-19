"""Tự động sửa các lỗi kỹ thuật trình bày có thể sửa an toàn trong tệp .docx.

Chỉ sửa những gì quy định xác định duy nhất một cách làm đúng (khổ giấy,
lề, phông, màu chữ, Unicode, tiêu ngữ, dấu hai chấm sau "Số", số 0 trước
ngày/tháng/số, canh đều – lùi dòng – giãn đoạn của phần nội dung, số trang).
Nội dung câu chữ không bị thay đổi. Kết quả luôn được rà soát lại.
"""

from __future__ import annotations

import io
import re
import unicodedata

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt

from . import quy_dinh as qd
from .dinh_dang import BoDocDinhDang
from .ra_soat_word import _doc_doan, _nhan_dien, _xac_dinh_he, ra_soat_docx
from .soan_thao import _so_trang


def _dat_rfonts(rpr):
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for k in list(rf.attrib):
        del rf.attrib[k]
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(k), qd.PHONG_CHU)


def _sua_phong_mau(root, nhat_ky: list):
    n_phong = n_mau = 0
    for rpr in root.iter(qn("w:rPr")):
        rf = rpr.find(qn("w:rFonts"))
        if rf is None or rf.get(qn("w:ascii")) != qd.PHONG_CHU or any("Theme" in k for k in rf.attrib):
            _dat_rfonts(rpr)
            n_phong += 1
        c = rpr.find(qn("w:color"))
        if c is not None and (c.get(qn("w:val")) or "").lower() not in ("000000", "auto"):
            # giữ màu của siêu liên kết thì cũng phải đen theo quy định -> đặt đen
            c.set(qn("w:val"), "000000")
            for k in ("w:themeColor", "w:themeTint", "w:themeShade"):
                if c.get(qn(k)) is not None:
                    del c.attrib[qn(k)]
            n_mau += 1
        h = rpr.find(qn("w:highlight"))
        if h is not None:
            rpr.remove(h)
            n_mau += 1
    return n_phong, n_mau


def _sua_text_run(p_el, ham):
    """Áp dụng ``ham`` lên chữ của từng w:t (không gộp run để giữ định dạng)."""
    doi = 0
    for t in p_el.iter(qn("w:t")):
        if t.text:
            moi = ham(t.text)
            if moi != t.text:
                t.text = moi
                t.set(qn("xml:space"), "preserve")
                doi += 1
    return doi


def _gop_text_doan(p_el, moi: str):
    """Ghi đè toàn bộ chữ của đoạn vào run đầu tiên (giữ định dạng run đầu)."""
    ts = list(p_el.iter(qn("w:t")))
    if not ts:
        return
    ts[0].text = moi
    ts[0].set(qn("xml:space"), "preserve")
    for t in ts[1:]:
        t.text = ""


def sua_docx(du_lieu: bytes, he_thong: str | None = None, co_chu_noi_dung: float | None = None):
    """Trả về (bytes_đã_sửa, nhật_ký_sửa, kết_quả_rà_soát_lại)."""
    doc = Document(io.BytesIO(du_lieu))
    nhat_ky: list = []
    bo_dd = BoDocDinhDang(doc)
    ds_all = _doc_doan(doc, bo_dd)
    he = he_thong or _xac_dinh_he(ds_all)
    bo = qd.BO_QUY_TAC[he]

    # 1. Khổ giấy, lề
    for i, s in enumerate(doc.sections, 1):
        ngang = (s.page_width or 0) > (s.page_height or 1)
        w, h = (Mm(297), Mm(210)) if ngang else (Mm(210), Mm(297))
        if s.page_width is None or abs(s.page_width.mm - w.mm) > 1 or abs(s.page_height.mm - h.mm) > 1:
            s.page_width, s.page_height = w, h
            nhat_ky.append(f"Phần trang {i}: đặt khổ giấy A4.")
        for k, thuoc_tinh in (("tren", "top_margin"), ("duoi", "bottom_margin"), ("trai", "left_margin"),
                              ("phai", "right_margin")):
            v = getattr(s, thuoc_tinh)
            lo, hi = bo.le_mm[k]
            if v is None or not (lo - 0.2 <= v.mm <= hi + 0.2):
                setattr(s, thuoc_tinh, Mm(bo.le_mac_dinh_mm[k]))
                nhat_ky.append(f"Phần trang {i}: đặt {thuoc_tinh.replace('_margin', '')} = {bo.le_mac_dinh_mm[k]} mm.")
        if s.gutter is not None and s.gutter.mm > 0.5:
            s.gutter = Mm(0)
            nhat_ky.append(f"Phần trang {i}: bỏ lề đóng gáy.")

    # 2. Phông, màu chữ (tài liệu, style, đầu/chân trang)
    n1, m1 = _sua_phong_mau(doc.element, nhat_ky)
    n2, m2 = _sua_phong_mau(doc.styles.element, nhat_ky)
    for s in doc.sections:
        for phan in (s.header, s.footer, s.first_page_header, s.first_page_footer):
            try:
                if not phan.is_linked_to_previous:
                    a, b = _sua_phong_mau(phan._element, nhat_ky)
                    n1 += a
                    m1 += b
            except Exception:
                pass
    # docDefaults: phông Times New Roman
    dd = doc.styles.element.find(qn("w:docDefaults"))
    if dd is not None:
        for rpr in dd.iter(qn("w:rPr")):
            _dat_rfonts(rpr)
    # run không có rPr vẫn theo style -> style đã được sửa ở trên
    if n1 + n2:
        nhat_ky.append(f"Đặt phông Times New Roman cho {n1 + n2} vị trí định dạng.")
    if m1 + m2:
        nhat_ky.append(f"Đặt màu chữ đen / bỏ tô màu ở {m1 + m2} vị trí.")

    # 3. Unicode dựng sẵn (NFC)
    n = 0
    for t in doc.element.iter(qn("w:t")):
        if t.text and unicodedata.normalize("NFC", t.text) != t.text:
            t.text = unicodedata.normalize("NFC", t.text)
            n += 1
    if n:
        nhat_ky.append(f"Chuẩn hoá Unicode dựng sẵn (NFC) ở {n} đoạn chữ.")

    # 4. Thành phần thể thức
    bo_dd = BoDocDinhDang(doc)
    ds_all = _doc_doan(doc, bo_dd)
    ds = _nhan_dien(ds_all, bo)
    for d in ds:
        t = d.text
        if d.loai == "tieu_ngu" and he == "hanh_chinh" and t.strip() != qd.TIEU_NGU:
            _gop_text_doan(d.el, qd.TIEU_NGU)
            nhat_ky.append(f"Sửa Tiêu ngữ thành \"{qd.TIEU_NGU}\".")
        elif d.loai == "quoc_hieu" and t.strip() != qd.QUOC_HIEU:
            _gop_text_doan(d.el, qd.QUOC_HIEU)
            nhat_ky.append(f"Sửa Quốc hiệu thành \"{qd.QUOC_HIEU}\".")
        elif d.loai == "so_ky_hieu":
            moi = _sua_so(t, he)
            if moi != t:
                _gop_text_doan(d.el, moi)
                nhat_ky.append(f"Sửa số, ký hiệu: «{t.strip()}» → «{moi.strip()}».")
        elif d.loai == "dia_danh":
            moi = _sua_ngay(t)
            if moi != t:
                _gop_text_doan(d.el, moi)
                nhat_ky.append(f"Sửa ngày tháng: «{t.strip()}» → «{moi.strip()}».")
        elif d.loai == "tham_quyen":
            moi = t
            for sai, dung in bo.tham_quyen_sai.items():
                if moi.startswith(sai) and not any(moi.startswith(x) for x in bo.tham_quyen_ky):
                    moi = dung + (" " if not dung.endswith(" ") else "") + moi[len(sai):].lstrip()
                    break
            if moi != t:
                _gop_text_doan(d.el, moi)
                nhat_ky.append(f"Sửa thẩm quyền ký: «{t.strip()}» → «{moi.strip()}».")
        elif d.loai == "noi_nhan_nhan" and t.strip() != "Nơi nhận:":
            _gop_text_doan(d.el, "Nơi nhận:")
            nhat_ky.append("Sửa thành \"Nơi nhận:\".")
        elif d.loai == "trich_yeu":
            if _sua_text_run(d.el, lambda x: re.sub(r"(?<=\S) {2,}(?=\S)", " ", x)):
                nhat_ky.append("Bỏ khoảng trắng thừa trong trích yếu.")
        elif d.loai == "trich_yeu_cong_van":
            moi = re.sub(r"^\s*(V/V|v/v|v/V|V/v)\s*", "V/v ", t)
            if moi != t:
                _gop_text_doan(d.el, moi)
                nhat_ky.append("Sửa \"V/v\" của trích yếu công văn.")

    # Cỡ chữ, đậm, nghiêng, in hoa, canh giữa của các thành phần thể thức
    ban_do = {
        "quoc_hieu": "quoc_hieu", "tieu_ngu": "tieu_ngu", "tieu_de_dang": "tieu_de_dang",
        "co_quan_ban_hanh": "co_quan_ban_hanh",
        "co_quan_chu_quan": "co_quan_chu_quan" if he == "hanh_chinh" else "co_quan_cap_tren",
        "so_ky_hieu": "so_ky_hieu", "dia_danh": "dia_danh", "ten_loai": "ten_loai", "trich_yeu": "trich_yeu",
        "trich_yeu_cong_van": "trich_yeu_cong_van", "tham_quyen": "tham_quyen", "ho_ten": "ho_ten",
        "noi_nhan_nhan": "noi_nhan_nhan", "noi_nhan_ds": "noi_nhan_ds", "do_khan": "do_khan", "pham_vi": "pham_vi",
        "kinh_gui": "kinh_gui",
    }
    n_tp = 0
    for d in ds:
        k = ban_do.get(d.loai)
        if not k or k not in bo.thanh_phan:
            continue
        spec = bo.thanh_phan[k]
        if _ap_spec(d, spec, can_giua=not (he == "dang" and d.loai == "dia_danh")):
            n_tp += 1
    if n_tp:
        nhat_ky.append(f"Chỉnh cỡ chữ/kiểu chữ/canh lề cho {n_tp} thành phần thể thức theo quy định.")

    # Đường kẻ ngang, dấu sao, dấu gạch nối dưới trích yếu
    from .do_rong_chu import do_rong_pt
    from .ra_soat_word import _co_duong_ke, _rong_o_pt

    sec0 = doc.sections[0]
    rong_trang = (sec0.page_width - sec0.left_margin - sec0.right_margin) / 12700  # EMU -> pt

    def chen_ke(d, ti_le):
        rong = _rong_o_pt(d) or rong_trang
        co = d.co or 13
        dai = min(max(do_rong_pt(x, co, dam=bool(d.dam)) for x in d.text.split("\n")), rong)
        _chen_doan_ke_sau(d.el, rong, dai * ti_le)

    ten = {"tieu_ngu": ("Tiêu ngữ", 1.0), "tieu_de_dang": ("tiêu đề Đảng", 1.0)}
    if he == "hanh_chinh":
        ten.update({"co_quan_ban_hanh": ("tên cơ quan ban hành", 0.4), "trich_yeu": ("trích yếu", 0.4)})
    da_ke = set()
    for d in reversed(ds):
        if d.loai in ten and d.loai not in da_ke and not _co_duong_ke(d, ds_all):
            chen_ke(d, ten[d.loai][1])
            nhat_ky.append(f"Thêm đường kẻ ngang dưới {ten[d.loai][0]}.")
            da_ke.add(d.loai)
        elif d.loai in ten:
            da_ke.add(d.loai)
    if he == "dang":
        cq_ds = [d for d in ds if d.loai == "co_quan_ban_hanh"]
        if cq_ds and not any(d.loai == "dau_sao" for d in ds):
            _chen_doan_chu_sau(cq_ds[-1].el, "*", cq_ds[-1].co or 14)
            nhat_ky.append("Thêm dấu sao (*) dưới tên cơ quan ban hành.")
        ty_ds = [d for d in ds if d.loai == "trich_yeu"]
        if ty_ds and not any(d.loai == "gach_ngan" for d in ds):
            _chen_doan_chu_sau(ty_ds[-1].el, "-----", ty_ds[-1].co or 14)
            nhat_ky.append("Thêm dấu gạch nối (-----) dưới trích yếu.")

    # Chừa chỗ ký, đóng dấu giữa chức vụ và họ tên
    tq_ds = [d for d in ds if d.loai == "tham_quyen"]
    ht_ds = [d for d in ds if d.loai == "ho_ten"]
    if tq_ds and ht_ds:
        a, b = ds_all.index(tq_ds[-1]), ds_all.index(ht_ds[0])
        if b > a and not any(not x.text.strip() for x in ds_all[a + 1:b]) \
                and ds_all[a].dd.sau_pt + ds_all[b].dd.truoc_pt < 36:
            for _ in range(4):
                _chen_doan_chu_sau(tq_ds[-1].el, "", tq_ds[-1].co or 14)
            nhat_ky.append("Chừa khoảng trống để ký, đóng dấu giữa chức vụ và họ tên người ký.")

    # Nơi nhận: dấu chấm phẩy / dấu chấm cuối dòng
    nn = [d for d in ds if d.loai == "noi_nhan_ds"]
    for i, d in enumerate(nn):
        t = d.text.rstrip()
        cuoi = i == len(nn) - 1
        moi = re.sub(r"^\s*[–—•+*]\s*", "- ", t)
        moi = re.sub(r"^-(?=\S)", "- ", moi)
        if he == "hanh_chinh":
            moi = re.sub(r"^- Lưu\s*:?\s*", "- Lưu: ", moi)
        moi = moi.rstrip(" ;.,")
        moi += "." if cuoi else ";"
        if moi != t:
            _gop_text_doan(d.el, moi)
            nhat_ky.append(f"Sửa dòng nơi nhận: «{t.strip()}» → «{moi.strip()}».")

    # 5. Phần nội dung: canh đều, lùi dòng, giãn đoạn, giãn dòng
    lo_t, hi_t = bo.thut_dau_dong_cm
    n_doan = 0
    spec_nd = bo.thanh_phan["noi_dung"]
    if co_chu_noi_dung is None:
        dem = {}
        for d in ds:
            if d.loai in ("noi_dung", "dieu", "can_cu") and not d.trong_bang and d.text.strip() and d.co:
                dem[d.co] = dem.get(d.co, 0) + len(d.text)
        hop_le = {k: v for k, v in dem.items() if spec_nd.co_min <= k <= spec_nd.co_max}
        if len(dem) > 1 or (dem and not hop_le):
            co_chu_noi_dung = max(hop_le, key=hop_le.get) if hop_le else 14.0
            nhat_ky.append(f"Thống nhất cỡ chữ phần nội dung: {co_chu_noi_dung:g}.")
    for d in ds:
        if d.loai not in ("noi_dung", "dieu", "can_cu") or d.trong_bang or not d.text.strip():
            continue
        dd = d.dd
        pf = _pf(doc, d.el)
        doi = False
        if dd.can_le not in ("deu", "giua") and len(d.text.strip()) > 40:
            pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            doi = True
        thut_cm = dd.thut_dau_pt * 2.54 / 72
        if dd.can_le != "giua" and not dd.co_danh_so and dd.le_trai_pt < 1 and not (lo_t - 0.03 <= thut_cm <= hi_t + 0.03):
            pf.first_line_indent = Cm(hi_t)
            doi = True
        if dd.tu_dong_cach or max(dd.truoc_pt, dd.sau_pt) < bo.gian_doan_min_pt - 0.05:
            pf.space_after = Pt(bo.gian_doan_min_pt)
            sp = d.el.find(qn("w:pPr")).find(qn("w:spacing")) if d.el.find(qn("w:pPr")) is not None else None
            if sp is not None:
                for k in ("w:beforeAutospacing", "w:afterAutospacing"):
                    if sp.get(qn(k)) is not None:
                        del sp.attrib[qn(k)]
            doi = True
        lo, hi = bo.gian_dong
        if dd.dong_quy_tac == "auto" and not (lo - 0.01 <= dd.dong <= hi + 0.01):
            pf.line_spacing = max(lo, min(hi, dd.dong))
            doi = True
        if dd.dong_quy_tac == "exact" and d.co and dd.dong_pt is not None and dd.dong_pt < min(
                bo.gian_dong_exact_min_pt or d.co * 1.15, d.co * 1.15) - 0.5:
            pf.line_spacing = 1.0
            doi = True
        if co_chu_noi_dung:
            for r in d.el.iter(qn("w:r")):
                rpr = r.find(qn("w:rPr"))
                if rpr is None:
                    rpr = OxmlElement("w:rPr")
                    r.insert(0, rpr)
                for tag in ("w:sz", "w:szCs"):
                    e = rpr.find(qn(tag))
                    if e is None:
                        e = OxmlElement(tag)
                        rpr.append(e)
                    e.set(qn("w:val"), str(int(co_chu_noi_dung * 2)))
            doi = True
        # khoảng trắng thừa
        if _sua_text_run(d.el, lambda x: re.sub(r"(?<=\S) {2,}(?=\S)", " ", re.sub(r" +([,;:!?])(?=\s|$)", r"\1", x))):
            doi = True
        if doi:
            n_doan += 1
    if n_doan:
        nhat_ky.append(f"Chỉnh canh đều/lùi đầu dòng/giãn đoạn/giãn dòng cho {n_doan} đoạn nội dung.")

    # 6. Số trang
    from .ra_soat_word import _co_truong_page

    for i, s in enumerate(doc.sections, 1):
        try:
            co_dau = _co_truong_page(s.header._element)
        except Exception:
            co_dau = False
        if not co_dau:
            _so_trang(s, bo.thanh_phan["so_trang"].co_max)
            nhat_ky.append(f"Phần trang {i}: thêm số trang ở giữa đầu trang, ẩn ở trang thứ nhất.")
        else:
            if not s.different_first_page_header_footer:
                s.different_first_page_header_footer = True
                nhat_ky.append(f"Phần trang {i}: ẩn số trang ở trang thứ nhất.")
            for p in s.header.paragraphs:
                if _co_truong_page(p._p) and p.alignment != WD_ALIGN_PARAGRAPH.CENTER:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    nhat_ky.append(f"Phần trang {i}: canh giữa số trang.")
        try:
            if _co_truong_page(s.footer._element) and not s.footer.is_linked_to_previous:
                for p in s.footer.paragraphs:
                    if _co_truong_page(p._p):
                        p._p.getparent().remove(p._p)
                if not s.footer.paragraphs:
                    s.footer.add_paragraph()
                nhat_ky.append(f"Phần trang {i}: bỏ số trang ở chân trang.")
        except Exception:
            pass

    buf = io.BytesIO()
    doc.save(buf)
    ket_qua = buf.getvalue()
    return ket_qua, nhat_ky, ra_soat_docx(ket_qua, he_thong=he)


def _chen_doan_ke_sau(p_el, rong_cot_pt: float, dai_pt: float):
    from docx.text.paragraph import Paragraph

    from .soan_thao import _dat_co_dau_doan, _dat_doan, _vien_doan

    moi = OxmlElement("w:p")
    p_el.addnext(moi)
    p = Paragraph(moi, None)
    truoc = Paragraph(p_el, None).paragraph_format
    sau = truoc.space_after.pt if truoc.space_after is not None else None
    if sau is None:
        sau = 10.0  # khoảng cách mặc định thường gặp của kiểu Normal
    truoc.space_after = Pt(0)
    le = max(0.0, (rong_cot_pt - dai_pt) / 2)
    _dat_doan(p, can="giua", le_trai=le, le_phai=le, gian_dong_exact=1, sau=min(sau, 6))
    _dat_co_dau_doan(p, 1)
    _vien_doan(p, ("bottom",), do_day_8=6, khoang=0)


def _chen_doan_chu_sau(p_el, chu: str, co: float):
    from docx.text.paragraph import Paragraph

    from .soan_thao import _dat_co_dau_doan, _dat_doan, _them_chu

    moi = OxmlElement("w:p")
    p_el.addnext(moi)
    p = Paragraph(moi, None)
    _dat_doan(p, can="giua")
    if chu:
        _them_chu(p, chu, co)
    _dat_co_dau_doan(p, co)


def _ap_spec(d, spec, can_giua=True) -> bool:
    """Đưa một đoạn về đúng cỡ/kiểu chữ của thành phần thể thức."""
    doi = False
    for r in _runs(d.el):
        rpr = r.find(qn("w:rPr"))
        if rpr is None:
            rpr = OxmlElement("w:rPr")
            r.insert(0, rpr)
        co = None
        sz = rpr.find(qn("w:sz"))
        if sz is not None and sz.get(qn("w:val")):
            co = int(sz.get(qn("w:val"))) / 2
        co_hien_tai = co if co is not None else (d.co or 0)
        if not (spec.co_min - 0.3 <= co_hien_tai <= spec.co_max + 0.3):
            moi = spec.co_max if co_hien_tai > spec.co_max else spec.co_min
            for tag in ("w:sz", "w:szCs"):
                e = rpr.find(qn(tag))
                if e is None:
                    e = OxmlElement(tag)
                    rpr.append(e)
                e.set(qn("w:val"), str(int(moi * 2)))
            doi = True
        for tag, gia_tri in (("w:b", spec.dam), ("w:i", spec.nghieng)):
            if gia_tri is None:
                continue
            e = rpr.find(qn(tag))
            hien = e is not None and e.get(qn("w:val")) not in ("0", "false")
            if e is None and gia_tri is False and not getattr(d, "dam" if tag == "w:b" else "nghieng"):
                continue
            if hien != gia_tri or e is None:
                if e is None:
                    e = OxmlElement(tag)
                    rpr.append(e)
                e.set(qn("w:val"), "1" if gia_tri else "0")
                doi = doi or hien != gia_tri
        if spec.gach_chan:
            e = rpr.find(qn("w:u"))
            if e is None:
                e = OxmlElement("w:u")
                rpr.append(e)
                e.set(qn("w:val"), "single")
                doi = True
    if spec.in_hoa is True:
        for t in d.el.iter(qn("w:t")):
            if t.text and t.text != t.text.upper():
                t.text = t.text.upper()
                doi = True
    if spec.can_le == "giua" and can_giua and d.dd.can_le != "giua":
        _pf(None, d.el).alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf = _pf(None, d.el)
        pf.first_line_indent = Cm(0)
        doi = True
    return doi


def _runs(p_el):
    from .ra_soat_word import _runs_cua_doan

    return list(_runs_cua_doan(p_el))


def _pf(doc, p_el):
    from docx.text.paragraph import Paragraph

    return Paragraph(p_el, None).paragraph_format


def _sua_so(t: str, he: str) -> str:
    s = unicodedata.normalize("NFC", t)
    if he == "dang":
        m = re.match(r"^(\s*)Số\s*:?\s*(\d*)\s*-\s*([A-Za-zĐđ]+)\s*/\s*(.+?)\s*$", s)
        if not m:
            return t
        so = m.group(2)
        if so and int(so) < 10:
            so = f"{int(so):02d}"
        return f"{m.group(1)}Số {so}-{m.group(3)}/{m.group(4).replace(' ', '')}"
    m = re.match(r"^(\s*)Số\s*:?\s*(\d*)\s*/\s*(.+?)\s*$", s)
    if not m:
        return t
    so = m.group(2)
    if so and int(so) < 10:
        so = f"{int(so):02d}"
    kh = re.sub(r"\s*[-–—]\s*", "-", m.group(3)).replace(" ", "")
    return f"{m.group(1)}Số: {so}/{kh}" if so else f"{m.group(1)}Số:       /{kh}"


def _sua_ngay(t: str) -> str:
    s = unicodedata.normalize("NFC", t)
    m = re.match(r"^(\s*)([^,]*?)\s*,?\s*[Nn]gày\s*(\d*)\s*[Tt]háng\s*(\d*)\s*[Nn]ăm\s*(\d{4})\s*\.?\s*$", s)
    if not m:
        return t
    dd, ng, th, nam = m.group(2).strip(), m.group(3), m.group(4), m.group(5)
    if dd:
        dd = dd[0].upper() + dd[1:]
    if ng:
        ng = f"{int(ng):02d}"
    if th:
        th = f"{int(th):02d}" if int(th) <= 2 else str(int(th))
    ng = ng or "     "
    th = th or "     "
    return f"{m.group(1)}{dd}, ngày {ng} tháng {th} năm {nam}"
