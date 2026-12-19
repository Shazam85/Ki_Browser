"""Kiểm thử: python -m pytest tests  (hoặc python -m unittest discover tests)."""

import io
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from docx import Document  # noqa: E402
from openpyxl import Workbook  # noqa: E402

from vanban import quy_dinh as qd  # noqa: E402
from vanban.kiem_tra_chu import LOI, SoLoi, kiem_dia_danh_ngay, kiem_so_ky_hieu, kiem_tieu_ngu  # noqa: E402
from vanban.ra_soat_excel import ra_soat_xlsx, sua_xlsx  # noqa: E402
from vanban.ra_soat_word import ra_soat_docx  # noqa: E402
from vanban.soan_thao import ThongTinVanBan, chuoi_ngay, chuoi_so_ky_hieu, luu_bytes, mau, tao_van_ban  # noqa: E402
from vanban.sua_word import sua_docx  # noqa: E402


def _noi_dung_loi(kq):
    return [x.noi_dung for x in kq.loi if x.muc == LOI]


def _van_ban_sai() -> bytes:
    d = Document()
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "UBND TỈNH NINH BÌNH"
    r = t.cell(0, 0).add_paragraph().add_run("SỞ NỘI VỤ")
    r.bold = True
    t.cell(0, 1).text = "CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM"
    t.cell(0, 1).add_paragraph("Độc lập – Tự do – Hạnh phúc")
    t.cell(1, 0).text = "Số 5/QĐ-SNV"
    t.cell(1, 1).text = "ninh Bình ngày 5 tháng 1 năm 2026."
    d.add_paragraph().add_run("KẾ HOẠCH").bold = True
    d.add_paragraph("Về việc tổ chức hội nghị")
    d.add_paragraph("Thực hiện quyết định số 12/QĐ-UBND , Sở Nội vụ xây dựng kế hoạch như sau để kiểm tra "
                    "canh lề hai bên của đoạn văn bản dài hơn chín mươi ký tự.")
    t2 = d.add_table(rows=1, cols=2)
    c = t2.cell(0, 0)
    c.text = "Nơi nhận"
    c.add_paragraph("- Như trên")
    c.add_paragraph("- Lưu VT")
    c = t2.cell(0, 1)
    c.text = "T/M ỦY BAN NHÂN DÂN"
    c.add_paragraph("CHỦ TỊCH")
    c.add_paragraph("Nguyễn Văn A")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


class TestQuyDinh(unittest.TestCase):
    def test_29_loai_hanh_chinh(self):
        self.assertEqual(len(qd.HANH_CHINH.loai), 29)  # Điều 7 Nghị định 30/2020

    def test_viet_tat_khong_trung(self):
        for bo in qd.BO_QUY_TAC.values():
            vt = [l.viet_tat for l in bo.loai if l.viet_tat]
            self.assertEqual(len(vt), len(set(vt)), bo.ma)

    def test_le_trang(self):
        for bo in qd.BO_QUY_TAC.values():
            self.assertEqual(bo.le_mm, {"tren": (20, 25), "duoi": (20, 25), "trai": (30, 35), "phai": (15, 20)})


class TestChuoiTheThuc(unittest.TestCase):
    def test_so_ky_hieu(self):
        self.assertEqual(chuoi_so_ky_hieu(ThongTinVanBan(loai="quyet_dinh", viet_tat_co_quan="UBND", so=5)),
                         "Số: 05/QĐ-UBND")
        self.assertEqual(chuoi_so_ky_hieu(ThongTinVanBan(loai="cong_van", viet_tat_co_quan="UBND",
                                                         don_vi_soan_thao="VP", so=123)), "Số: 123/UBND-VP")
        self.assertEqual(chuoi_so_ky_hieu(ThongTinVanBan(he_thong="dang", loai="nghi_quyet", viet_tat_co_quan="TU",
                                                         so=1)), "Số 01-NQ/TU")
        self.assertEqual(chuoi_so_ky_hieu(ThongTinVanBan(loai="quy_dinh", viet_tat_co_quan="UBND", so=12)),
                         "Số: 12/QyĐ-UBND")

    def test_ngay(self):
        self.assertEqual(chuoi_ngay(ThongTinVanBan(dia_danh="Hà Nội", ngay=date(2026, 1, 5))),
                         "Hà Nội, ngày 05 tháng 01 năm 2026")
        self.assertEqual(chuoi_ngay(ThongTinVanBan(dia_danh="Hà Nội", ngay=date(2026, 3, 15))),
                         "Hà Nội, ngày 15 tháng 3 năm 2026")
        self.assertEqual(chuoi_ngay(ThongTinVanBan(dia_danh="Huế", ngay=date(2026, 12, 9))),
                         "Huế, ngày 09 tháng 12 năm 2026")

    def test_kiem_ngay(self):
        bo = qd.HANH_CHINH
        for dung in ("Hà Nội, ngày 05 tháng 01 năm 2026", "Hà Nội, ngày 15 tháng 3 năm 2026",
                     "Hà Nội, ngày      tháng      năm 2026"):
            so = SoLoi()
            kiem_dia_danh_ngay(dung, bo, so, "x")
            self.assertFalse([x for x in so.danh_sach() if x.muc == LOI], dung)
        for sai in ("Hà Nội, ngày 5 tháng 01 năm 2026", "Hà Nội, ngày 05 tháng 1 năm 2026", "Hà Nội ngày 05 tháng 01 năm 2026",
                    "hà Nội, ngày 05 tháng 01 năm 2026", "Hà Nội, ngày 30 tháng 02 năm 2026"):
            so = SoLoi()
            kiem_dia_danh_ngay(sai, bo, so, "x")
            self.assertTrue([x for x in so.danh_sach() if x.muc == LOI], sai)

    def test_kiem_so(self):
        so = SoLoi()
        kiem_so_ky_hieu("Số: 05/QĐ-UBND", qd.HANH_CHINH, so, "x")
        self.assertFalse(so.danh_sach())
        for sai in ("Số 05/QĐ-UBND", "Số: 5/QĐ-UBND", "Số: 05 / QĐ-UBND"):
            so = SoLoi()
            kiem_so_ky_hieu(sai, qd.HANH_CHINH, so, "x")
            self.assertTrue([x for x in so.danh_sach() if x.muc == LOI], sai)
        so = SoLoi()
        kiem_so_ky_hieu("Số 05-HD/VPTW", qd.DANG, so, "x")
        self.assertFalse(so.danh_sach())
        so = SoLoi()
        kiem_so_ky_hieu("Số: 05-HD/VPTW", qd.DANG, so, "x")
        self.assertTrue(so.danh_sach())

    def test_tieu_ngu(self):
        so = SoLoi()
        kiem_tieu_ngu("Độc lập - Tự do - Hạnh phúc", so, "x")
        self.assertFalse(so.danh_sach())
        for sai in ("Độc lập – Tự do – Hạnh phúc", "Độc lập-Tự do-Hạnh phúc", "ĐỘC LẬP - TỰ DO - HẠNH PHÚC",
                    "Độc Lập - Tự Do - Hạnh Phúc"):
            so = SoLoi()
            kiem_tieu_ngu(sai, so, "x")
            self.assertTrue(so.danh_sach(), sai)


class TestSoanThao(unittest.TestCase):
    def test_moi_loai_van_ban_deu_dat(self):
        """Văn bản do chương trình tạo phải qua được bộ rà soát (0 lỗi) – cả 2 hệ thống, mọi loại."""
        for he, bo in qd.BO_QUY_TAC.items():
            for l in bo.loai:
                with self.subTest(he=he, loai=l.ma):
                    b = luu_bytes(tao_van_ban(mau(he, l.ma)))
                    kq = ra_soat_docx(b, he_thong=he)
                    self.assertEqual(kq.so_loi, 0, _noi_dung_loi(kq))
                    if l.co_ten_loai:
                        self.assertEqual(kq.loai_van_ban, l.ten)

    def test_tu_nhan_dien_he_thong(self):
        self.assertEqual(ra_soat_docx(luu_bytes(tao_van_ban(mau("dang", "nghi_quyet")))).he_thong, "dang")
        self.assertEqual(ra_soat_docx(luu_bytes(tao_van_ban(mau("hanh_chinh", "cong_van")))).he_thong, "hanh_chinh")

    def test_kho_le_phong(self):
        doc = Document(io.BytesIO(luu_bytes(tao_van_ban(mau("hanh_chinh", "quyet_dinh")))))
        s = doc.sections[0]
        self.assertAlmostEqual(s.page_width.mm, 210, places=0)
        self.assertAlmostEqual(s.page_height.mm, 297, places=0)
        self.assertAlmostEqual(s.left_margin.mm, 30, places=0)
        self.assertTrue(s.different_first_page_header_footer)

    def test_do_khan_va_khong_so(self):
        tt = mau("hanh_chinh", "cong_van")
        tt.do_khan = "HỎA TỐC"
        tt.so = None
        tt.ngay = None
        kq = ra_soat_docx(luu_bytes(tao_van_ban(tt)))
        self.assertEqual(kq.so_loi, 0, _noi_dung_loi(kq))


class TestRaSoatVaSua(unittest.TestCase):
    def test_bat_loi(self):
        kq = ra_soat_docx(_van_ban_sai())
        loi = " | ".join(_noi_dung_loi(kq))
        for chuoi in ("A4", "Times New Roman", "gạch dài", "dấu hai chấm", "số 0 phía trước", "dấu phẩy",
                      "Tháng 1, 2", "TM.", "Nơi nhận:", "canh đều", "KH"):
            self.assertIn(chuoi, loi)

    def test_tu_sua(self):
        b, nhat_ky, kq = sua_docx(_van_ban_sai())
        self.assertTrue(nhat_ky)
        # chỉ còn lỗi cần con người quyết định: tên loại "Kế hoạch" nhưng ký hiệu "QĐ"
        self.assertEqual(_noi_dung_loi(kq), ['Tên loại là "Kế hoạch" nhưng ký hiệu không bắt đầu bằng chữ viết tắt "KH".'])
        doc = Document(io.BytesIO(b))
        chu = "\n".join(p.text for t in doc.tables for r in t.rows for c in r.cells for p in c.paragraphs)
        self.assertIn(qd.TIEU_NGU, chu)
        self.assertIn("Số: 05/QĐ-SNV", chu)
        self.assertIn("Ninh Bình, ngày 05 tháng 01 năm 2026", chu)
        self.assertIn("TM. ỦY BAN NHÂN DÂN", chu)
        # sửa lần 2 không làm phát sinh lỗi mới
        _, _, kq2 = sua_docx(b)
        self.assertEqual(kq2.so_loi, kq.so_loi)

    def test_excel(self):
        wb = Workbook()
        ws = wb.active
        ws["A1"] = "CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM"
        ws["A2"] = "Độc lập – Tự do – Hạnh phúc"
        ws["A3"] = "Hà Nội, ngày 5 tháng 1 năm 2026"
        ws["A4"] = "Số 3/BC-UBND"
        buf = io.BytesIO()
        wb.save(buf)
        kq = ra_soat_xlsx(buf.getvalue())
        self.assertGreaterEqual(kq.so_loi, 6)
        _, nk, kq2 = sua_xlsx(buf.getvalue())
        self.assertEqual(kq2.so_loi, 0, _noi_dung_loi(kq2))


if __name__ == "__main__":
    unittest.main()
