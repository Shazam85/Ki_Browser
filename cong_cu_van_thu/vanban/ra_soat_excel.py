"""Rà soát và sửa bảng tính Excel (.xlsx) dùng làm văn bản/phụ lục/biểu mẫu.

Nghị định 30/2020 và Hướng dẫn 05-HD/VPTW không có quy định riêng cho tệp Excel;
bảng tính kèm văn bản (phụ lục, biểu mẫu báo cáo) được rà soát theo kỹ thuật
trình bày chung: khổ A4 (bảng biểu được trình bày hướng ngang), định lề,
phông Times New Roman màu đen, Quốc hiệu – Tiêu ngữ – số ký hiệu – ngày tháng
(nếu có) đúng thể thức; cùng các lỗi dữ liệu thường gặp khi in, nộp báo cáo.
"""

from __future__ import annotations

import io
import re

from . import quy_dinh as qd
from .kiem_tra_chu import (CANH_BAO, GOI_Y, LOI, SoLoi, kiem_dia_danh_ngay, kiem_quoc_hieu, kiem_so_ky_hieu,
                           kiem_tieu_de_dang, kiem_tieu_ngu, la_dia_danh_ngay, la_quoc_hieu, la_so_ky_hieu,
                           la_tieu_de_dang, la_tieu_ngu, nfc)
from .ra_soat_word import KetQuaRaSoat

MM_MOI_INCH = 25.4
GIA_TRI_LOI = ("#REF!", "#DIV/0!", "#N/A", "#VALUE!", "#NAME?", "#NUM!", "#NULL!", "#SPILL!", "#CALC!")


def _o(ws, c) -> str:
    return f"Sheet \"{ws.title}\" ô {c.coordinate}"


def ra_soat_xlsx(du_lieu: bytes | str, ten_tep: str = "", he_thong: str | None = None) -> KetQuaRaSoat:
    from openpyxl import load_workbook

    nguon = io.BytesIO(du_lieu) if isinstance(du_lieu, (bytes, bytearray)) else du_lieu
    if not isinstance(du_lieu, (bytes, bytearray)):
        ten_tep = ten_tep or du_lieu
    wb = load_workbook(nguon)  # công thức
    nguon2 = io.BytesIO(du_lieu) if isinstance(du_lieu, (bytes, bytearray)) else du_lieu
    wb_gt = load_workbook(nguon2, data_only=True)  # giá trị đã tính
    so = SoLoi()

    # xác định hệ thống
    he = he_thong
    if he is None:
        he = "hanh_chinh"
        for ws in wb.worksheets:
            for row in ws.iter_rows(max_row=min(ws.max_row, 15)):
                for c in row:
                    if isinstance(c.value, str) and la_tieu_de_dang(c.value):
                        he = "dang"
    bo = qd.BO_QUY_TAC[he]
    cc_trang = "Nghị định 30/2020, Phụ lục I, Mục I (áp dụng cho phụ lục, bảng biểu)" if he == "hanh_chinh" \
        else "Hướng dẫn 05-HD/VPTW (kỹ thuật trình bày)"
    cc_phong = "Times New Roman, Unicode TCVN 6909:2001, màu đen"

    so_o = 0
    for ws in wb.worksheets:
        ws_gt = wb_gt[ws.title]
        if ws.sheet_state != "visible":
            so.them(GOI_Y, "Trang tính", f"Sheet \"{ws.title}\" đang bị ẩn – kiểm tra trước khi gửi.", None)
        if ws.max_row <= 1 and ws.max_column <= 1 and ws.cell(1, 1).value is None:
            so.them(GOI_Y, "Trang tính", f"Sheet \"{ws.title}\" trống.", None)
            continue
        ps = ws.page_setup
        vt = f"Sheet \"{ws.title}\""
        if str(ps.paperSize) not in ("9",):
            so.them(LOI, "Khổ giấy", f"Khổ giấy in chưa đặt A4 (paperSize = {ps.paperSize or 'mặc định – thường là Letter'}).",
                    vt, cc_trang)
        if ps.orientation not in ("landscape", "portrait"):
            so.them(GOI_Y, "Khổ giấy", "Chưa chọn hướng giấy; bảng biểu nhiều cột nên trình bày hướng ngang.", vt, cc_trang)
        pm = ws.page_margins
        ngang = ps.orientation == "landscape"
        # Hướng ngang: lề trên/dưới của trang dọc trở thành lề trái/phải
        le = {"tren": pm.top, "duoi": pm.bottom, "trai": pm.left, "phai": pm.right}
        ten = {"tren": "Lề trên", "duoi": "Lề dưới", "trai": "Lề trái", "phai": "Lề phải"}
        for k, v in le.items():
            mm = (v or 0) * MM_MOI_INCH
            k_qd = k
            if ngang:
                k_qd = {"tren": "trai", "duoi": "phai", "trai": "duoi", "phai": "tren"}[k]
            lo, hi = bo.le_mm[k_qd]
            # Ở hướng ngang chấp nhận cả cách định lề như trang dọc
            lo2, hi2 = bo.le_mm[k]
            if not (lo - 0.5 <= mm <= hi + 0.5) and not (ngang and lo2 - 0.5 <= mm <= hi2 + 0.5):
                so.them(CANH_BAO, "Định lề trang", f"{ten[k]} {mm:.1f} mm – nên đặt {lo2}–{hi2} mm.", vt, cc_trang)
        if ws.max_row > 40 and not ws.print_title_rows:
            so.them(GOI_Y, "In ấn", "Bảng dài nhiều trang: nên đặt dòng tiêu đề lặp lại (Print Titles) ở mỗi trang.", vt)
        if ws.max_column > 8 and not (ps.fitToWidth == 1 and ws.sheet_properties.pageSetUpPr is not None
                                      and ws.sheet_properties.pageSetUpPr.fitToPage):
            so.them(GOI_Y, "In ấn", "Bảng nhiều cột: nên đặt vừa chiều ngang trang (Fit All Columns on One Page).", vt)

        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if v is None or (isinstance(v, str) and not v.strip()):
                    continue
                so_o += 1
                f = c.font
                ten_phong = f.name if f is not None else None
                if ten_phong and ten_phong.lower() != qd.PHONG_CHU.lower():
                    cu = any(x in ten_phong.lower() for x in qd.PHONG_CU_KHONG_UNICODE)
                    so.them(LOI, "Phông chữ", f"Dùng phông \"{ten_phong}\"" + (" (bảng mã cũ TCVN3/VNI)" if cu else "")
                            + " – phải là Times New Roman.", _o(ws, c), cc_phong)
                if f is not None and f.color is not None and f.color.type == "rgb" and f.color.rgb not in (
                        None, "FF000000", "00000000", "000000"):
                    so.them(CANH_BAO, "Màu chữ", f"Chữ màu {f.color.rgb} – văn bản trình bày màu đen.", _o(ws, c), cc_phong)
                if isinstance(v, str):
                    t = v.strip()
                    gt = ws_gt[c.coordinate].value
                    if t.startswith("="):
                        if gt is None:
                            so.them(GOI_Y, "Công thức", "Công thức chưa có giá trị lưu sẵn (tệp chưa được tính lại) – mở "
                                    "bằng Excel và lưu lại trước khi gửi.", _o(ws, c))
                        elif isinstance(gt, str) and gt in GIA_TRI_LOI:
                            so.them(LOI, "Công thức", f"Công thức trả về lỗi {gt}.", _o(ws, c))
                        continue
                    if t in GIA_TRI_LOI:
                        so.them(LOI, "Dữ liệu", f"Ô chứa giá trị lỗi {t}.", _o(ws, c))
                    if t != nfc(t):
                        so.them(CANH_BAO, "Bảng mã", "Unicode tổ hợp – nên chuẩn hoá dựng sẵn (NFC).", _o(ws, c))
                    t = nfc(t)
                    if re.fullmatch(r"-?\d{1,3}([.,]\d{3})+([.,]\d+)?|-?\d+[.,]\d+|-?\d{2,}", t) and c.data_type == "s":
                        so.them(CANH_BAO, "Dữ liệu", "Số đang lưu dạng chữ (không cộng, lọc được) – chuyển về kiểu số.",
                                _o(ws, c))
                    if re.search(r"\S {2,}\S", t):
                        so.them(GOI_Y, "Trình bày chữ", "Có từ 2 khoảng trắng liền nhau.", _o(ws, c))
                    if la_quoc_hieu(t):
                        kiem_quoc_hieu(t, so, _o(ws, c))
                        if f is not None and not f.b:
                            so.them(LOI, "Quốc hiệu", "Quốc hiệu phải in đậm.", _o(ws, c),
                                    "Nghị định 30/2020, Phụ lục I, Mục II.1")
                    elif la_tieu_ngu(t):
                        kiem_tieu_ngu(t, so, _o(ws, c))
                        if f is not None and not f.b:
                            so.them(LOI, "Tiêu ngữ", "Tiêu ngữ phải in đậm.", _o(ws, c), "Nghị định 30/2020, Phụ lục I, Mục II.1")
                    elif la_tieu_de_dang(t):
                        kiem_tieu_de_dang(t, so, _o(ws, c))
                    elif la_so_ky_hieu(t):
                        kiem_so_ky_hieu(t, bo, so, _o(ws, c))
                    elif la_dia_danh_ngay(t):
                        kiem_dia_danh_ngay(t, bo, so, _o(ws, c))
                        if f is not None and not f.i:
                            so.them(LOI, "Địa danh, thời gian", "Địa danh, ngày tháng trình bày chữ nghiêng.", _o(ws, c),
                                    "Nghị định 30/2020, Phụ lục I, Mục II.4")
                elif isinstance(v, (int, float)) and c.number_format == "General" and abs(v) >= 10000:
                    so.them(GOI_Y, "Định dạng số", "Số lớn chưa có định dạng phân cách hàng nghìn (#,##0).", _o(ws, c))
    ket_qua = KetQuaRaSoat(ten_tep=ten_tep, he_thong=he, ten_he_thong=bo.ten + " – áp dụng cho bảng tính",
                           loai_van_ban="Bảng tính / phụ lục", loi=so.danh_sach(),
                           thong_tin={"so_sheet": len(wb.worksheets), "so_o_co_du_lieu": so_o})
    return ket_qua


def sua_xlsx(du_lieu: bytes, he_thong: str | None = None):
    """Sửa an toàn: phông Times New Roman (giữ cỡ/đậm/nghiêng), màu đen, khổ A4,
    lề, vừa chiều ngang trang, chuẩn hoá Unicode, tiêu ngữ."""
    from copy import copy

    from openpyxl import load_workbook
    from openpyxl.worksheet.properties import PageSetupProperties

    from .sua_word import _sua_ngay, _sua_so

    wb = load_workbook(io.BytesIO(du_lieu))
    kq_truoc = ra_soat_xlsx(du_lieu, he_thong=he_thong)
    bo = qd.BO_QUY_TAC[kq_truoc.he_thong]
    nhat_ky = []
    for ws in wb.worksheets:
        n_phong = 0
        for row in ws.iter_rows():
            for c in row:
                if c.value is None:
                    continue
                f = copy(c.font)
                doi = False
                if (f.name or "").lower() != qd.PHONG_CHU.lower():
                    f.name = qd.PHONG_CHU
                    doi = True
                if f.color is not None and f.color.type == "rgb" and f.color.rgb not in ("FF000000", "00000000"):
                    from openpyxl.styles.colors import Color

                    f.color = Color(rgb="FF000000")
                    doi = True
                if doi:
                    c.font = f
                    n_phong += 1
                if isinstance(c.value, str) and not c.value.startswith("="):
                    import unicodedata

                    moi = unicodedata.normalize("NFC", c.value)
                    if la_tieu_ngu(moi) and moi.strip() != qd.TIEU_NGU and kq_truoc.he_thong == "hanh_chinh":
                        moi = qd.TIEU_NGU
                    if la_quoc_hieu(moi):
                        moi = qd.QUOC_HIEU
                    if la_so_ky_hieu(moi):
                        moi = _sua_so(moi, kq_truoc.he_thong)
                    if la_dia_danh_ngay(moi):
                        moi = _sua_ngay(moi)
                    if moi != c.value:
                        nhat_ky.append(f"Sheet \"{ws.title}\" ô {c.coordinate}: «{c.value}» → «{moi}».")
                        c.value = moi
                    f2 = copy(c.font)
                    if (la_quoc_hieu(moi) or la_tieu_ngu(moi) or la_tieu_de_dang(moi)) and not f2.b:
                        f2.b = True
                        c.font = f2
                        nhat_ky.append(f"Sheet \"{ws.title}\" ô {c.coordinate}: in đậm.")
                    elif la_dia_danh_ngay(moi) and not f2.i:
                        f2.i = True
                        c.font = f2
                        nhat_ky.append(f"Sheet \"{ws.title}\" ô {c.coordinate}: in nghiêng.")
        if n_phong:
            nhat_ky.append(f"Sheet \"{ws.title}\": đặt phông Times New Roman/màu đen cho {n_phong} ô.")
        ps = ws.page_setup
        if str(ps.paperSize) != "9":
            ps.paperSize = 9
            nhat_ky.append(f"Sheet \"{ws.title}\": đặt khổ giấy A4.")
        if ps.orientation not in ("landscape", "portrait"):
            ps.orientation = "landscape" if ws.max_column > 8 else "portrait"
            nhat_ky.append(f"Sheet \"{ws.title}\": đặt hướng giấy {'ngang' if ws.max_column > 8 else 'dọc'}.")
        pm = ws.page_margins
        le = bo.le_mac_dinh_mm
        if any(x.nhom == "Định lề trang" and any(f"\"{ws.title}\"" in v for v in x.vi_tri) for x in kq_truoc.loi):
            for k, mm in {"top": le["tren"], "bottom": le["duoi"], "left": le["trai"], "right": le["phai"]}.items():
                setattr(pm, k, round(mm / MM_MOI_INCH, 4))
            nhat_ky.append(f"Sheet \"{ws.title}\": đặt lề trang theo quy định.")
        if ws.max_column > 8:
            ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
            ps.fitToWidth = 1
            ps.fitToHeight = 0
            nhat_ky.append(f"Sheet \"{ws.title}\": đặt vừa chiều ngang một trang khi in.")
    buf = io.BytesIO()
    wb.save(buf)
    b = buf.getvalue()
    return b, nhat_ky, ra_soat_xlsx(b, he_thong=he_thong)
