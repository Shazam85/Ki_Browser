"""Kiểm thử: âm lịch, ngày làm việc, nhận diện văn bản, hồ sơ cấp phép, báo cáo lãnh đạo, nhập Excel, sao lưu."""
import os
import sys
import tempfile
import unittest
import zipfile
from datetime import date, timedelta
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["KIISCAN_DATA"] = os.path.join(tempfile.mkdtemp(), "data")

from kiiscan.amlich import gio_to, lunar_to_solar, tet  # noqa: E402
from kiiscan.config import load_config  # noqa: E402
from kiiscan.db import Database  # noqa: E402
from kiiscan.hanhchinh import phan_loai_linh_vuc, phan_tich  # noqa: E402
from kiiscan.hoso import HoSoStore, _map_header  # noqa: E402
from kiiscan.ngaylamviec import Calendar  # noqa: E402
from kiiscan.xlsx_reader import read_table  # noqa: E402
from kiiscan.xlsx_writer import Workbook  # noqa: E402

try:
    import fpdf  # noqa: F401
    HAS_FPDF = True
except ImportError:
    HAS_FPDF = False

QD = """ỦY BAN NHÂN DÂN
THÀNH PHỐ ĐÀ NẴNG
CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc
Số: 1234/QĐ-UBND
MẬT
HỎA TỐC
Đà Nẵng, ngày 15 tháng 3 năm 2026
QUYẾT ĐỊNH
Về việc cấp phép thành viên Trung tâm tài chính quốc tế cho Công ty TNHH Delta
Căn cứ Nghị quyết số 222/2025/QH15; xét hồ sơ của Công ty TNHH Delta, mã số doanh nghiệp: 0401234567,
vốn điều lệ 250 tỷ đồng. Thành viên Trung tâm tài chính quốc tế hoàn thành trước ngày 30/06/2026.
"""


class LunarTests(unittest.TestCase):
    def test_known_dates(self):
        known = {2023: date(2023, 1, 22), 2024: date(2024, 2, 10), 2025: date(2025, 1, 29),
                 2026: date(2026, 2, 17), 2027: date(2027, 2, 6)}
        for y, d in known.items():
            self.assertEqual(tet(y), d, y)
        self.assertEqual(gio_to(2024), date(2024, 4, 18))
        self.assertEqual(gio_to(2025), date(2025, 4, 7))
        self.assertEqual(lunar_to_solar(15, 8, 2026), date(2026, 9, 25))  # Trung thu 2026


class CalendarTests(unittest.TestCase):
    def test_holidays_and_deadlines(self):
        c = Calendar()
        h = c.holidays_in(2027)
        self.assertIn(date(2027, 2, 10), h)    # nghỉ bù Tết (mùng 1 rơi vào Thứ Bảy)
        self.assertIn(date(2027, 5, 3), h)     # nghỉ bù 1/5 (Thứ Bảy)
        self.assertEqual(c.add_working_days(date(2026, 2, 12), 15), date(2026, 3, 12))  # qua Tết
        self.assertEqual(c.add_working_days(date(2026, 12, 25), 15), date(2027, 1, 18))  # qua 1/1
        self.assertEqual(c.add_working_days(date(2026, 12, 31), 0), date(2026, 12, 31))
        self.assertEqual(c.working_days_between(date(2026, 12, 22), date(2026, 12, 31)), 7)
        self.assertEqual(c.working_days_between(date(2026, 12, 31), date(2026, 12, 22)), -7)

    def test_custom_days(self):
        c = Calendar({"ngay_nghi": {"them": ["24/12/2026"], "lam_viec": ["26/12/2026"]}})
        self.assertFalse(c.is_working(date(2026, 12, 24)))
        self.assertTrue(c.is_working(date(2026, 12, 26)))  # Thứ Bảy làm bù


class DocumentTests(unittest.TestCase):
    def test_decision(self):
        m = phan_tich(QD, "qd.docx")
        self.assertEqual(m["so_ky_hieu"], "1234/QĐ-UBND")
        self.assertEqual(m["loai_van_ban"], "Quyết định")
        self.assertEqual(m["ngay_ban_hanh"], "15/03/2026")
        self.assertEqual(m["co_quan"], "ỦY BAN NHÂN DÂN – THÀNH PHỐ ĐÀ NẴNG")
        self.assertTrue(m["trich_yeu"].startswith("cấp phép thành viên"))
        self.assertEqual(m["do_mat"], "Mật")
        self.assertEqual(m["do_khan"], "Hỏa tốc")
        self.assertEqual(m["ma_so_dn"], "0401234567")
        self.assertEqual(m["han_trong_vb"], "30/06/2026")
        self.assertEqual(m["so_tien"], "250 tỷ đồng")
        self.assertTrue(m["linh_vuc"].startswith("Trung tâm tài chính quốc tế"))

    def test_letter_and_plain(self):
        m = phan_tich("Công văn số 56/SKHĐT-ĐKKD ngày 02/01/2026 V/v hướng dẫn đăng ký doanh nghiệp", "cv")
        self.assertEqual((m["so_ky_hieu"], m["loai_van_ban"], m["ngay_ban_hanh"]),
                         ("56/SKHĐT-ĐKKD", "Công văn", "02/01/2026"))
        self.assertEqual(phan_tich("Danh sách mua văn phòng phẩm tháng này", "x"), {})
        self.assertEqual(phan_loai_linh_vuc("Hồ sơ cấp giấy phép xây dựng công trình nhà xưởng"),
                         ["Xây dựng - Quy hoạch"])


class HoSoTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.db = Database(os.path.join(tempfile.mkdtemp(), "t.db"))
        self.s = HoSoStore(self.db, self.cfg)

    def test_lifecycle(self):
        hid = self.s.save({"doanh_nghiep": "Công ty CP Alpha", "thu_tuc": "Cấp Giấy chứng nhận đăng ký đầu tư",
                           "ngay_nhan": "01/12/2026"})
        r = self.s.get(hid)
        self.assertEqual((r["linh_vuc"], r["so_ngay"], r["han_xl"]), ("Đầu tư", 15, "2026-12-22"))
        self.assertTrue(r["ma_ho_so"].startswith("HS-20261201-"))
        self.assertEqual(self.s.tinh_trang(r, date(2026, 12, 31))[0], "qua_han")
        self.assertEqual(self.s.tinh_trang(r, date(2026, 12, 21))[0], "sap_han")
        self.assertEqual(self.s.tinh_trang(r, date(2026, 12, 22))[0], "het_han_hom_nay")
        self.assertEqual(self.s.tinh_trang(r, date(2026, 12, 2))[0], "trong_han")
        # chờ bổ sung: thời gian chờ không tính vào hạn
        with mock.patch("kiiscan.hoso.date") as md:
            md.today.return_value = date(2026, 12, 7)
            md.fromisoformat = date.fromisoformat
            self.s.save({"trang_thai": "Chờ bổ sung"}, hid)
            md.today.return_value = date(2026, 12, 14)
            self.s.save({"trang_thai": "Đang thẩm định"}, hid)
        r = self.s.get(hid)
        self.assertEqual(r["han_xl"], "2026-12-29")  # +5 ngày làm việc
        self.assertIn("Gia hạn 5 ngày LV", r["ghi_chu"])
        self.s.save({"trang_thai": "Đã cấp phép", "ngay_hoan_thanh": "29/12/2026", "so_giay_phep": "GCN-01"}, hid)
        r = self.s.get(hid)
        self.assertEqual((r["ngay_cap"], self.s.tinh_trang(r, date(2026, 12, 31))[0]), ("2026-12-29", "dung_han"))
        log = self.s.history(hid)
        self.assertGreaterEqual(len(log), 4)
        self.assertIn("Trạng thái", log[0]["noi_dung"])

    def test_import_xlsx_and_report(self):
        tmp = tempfile.mkdtemp()
        p = os.path.join(tmp, "ds.xlsx")
        wb = Workbook()
        sh = wb.add_sheet("DS")
        sh.add_row(["DANH SÁCH HỒ SƠ THÁNG 12"])
        sh.add_table(["STT", "Số hồ sơ", "Tên doanh nghiệp", "MST", "Tên thủ tục", "Ngày tiếp nhận",
                      "Hạn giải quyết", "Tình trạng", "Cán bộ thụ lý", "Ngày trả kết quả", "Số GCN", "Ghi chú"],
                     [[1, "A-01", "Công ty Alpha", "0101234567", "Đăng ký thành lập doanh nghiệp", "01/12/2026",
                       "", "Đã trả kết quả", "Lan", "03/12/2026", "0101234567", ""],
                      [2, "A-02", "Beta Fund", "", "Đăng ký thành viên Trung tâm tài chính quốc tế", "10/12/2026",
                       "", "Đang xử lý", "Minh", "", "", "nộp trực tuyến"],
                      [3, "A-03", "Gamma", "", "Cấp giấy phép xây dựng", "20/11/2026", "30/11/2026",
                       "Đang thẩm định", "Lan", "", "", ""],
                      ["", "", "", "", "", "", "", "", "", "", "", ""]])
        wb.save(p)
        rows = read_table(p)
        self.assertEqual(rows[1][1], "Số hồ sơ")
        res = self.s.import_rows(rows)
        self.assertEqual((res["them"], res["cap_nhat"], res["loi"]), (3, 0, []))
        a1 = self.s.get_by_code("A-01")
        self.assertEqual((a1["trang_thai"], a1["han_xl"], a1["linh_vuc"]),
                         ("Đã cấp phép", "2026-12-04", "Doanh nghiệp"))
        self.assertEqual(self.s.get_by_code("A-03")["han_xl"], "2026-11-30")   # giữ hạn có sẵn
        self.assertEqual(self.s.import_rows(rows)["cap_nhat"], 3)               # nhập lại = cập nhật
        csvp = os.path.join(tmp, "ds.csv")
        with open(csvp, "w", encoding="utf-8-sig") as f:
            f.write("Mã hồ sơ;Doanh nghiệp;Thủ tục;Ngày nhận\nC-1;Omega;Cấp giấy phép môi trường;05/12/2026\n")
        self.assertEqual(self.s.import_rows(read_table(csvp))["them"], 1)

        from kiiscan.lanhdao import build, thong_ke
        t, by_lv, by_cb, _ = thong_ke(self.s, date(2026, 12, 1), date(2026, 12, 31))
        self.assertEqual((t["tong"], t["ky_truoc"], t["moi"], t["da_gq"], t["truoc_han"], t["dang_gq"],
                          t["dang_qua_han"]), (4, 1, 3, 1, 1, 3, 1))
        self.assertEqual(by_cb["Lan"]["tong"], 2)
        fmts = ["xlsx", "docx", "md"] + (["pdf"] if HAS_FPDF else [])
        with mock.patch("kiiscan.lanhdao.date") as md:
            md.today.return_value = date(2026, 12, 31)
            r = build(self.cfg, self.db, "range", date(2026, 12, 1), date(2026, 12, 31), fmts)
        self.assertEqual(len(r["paths"]), len(fmts))
        with open(next(p for p in r["paths"] if p.endswith(".md")), encoding="utf-8") as f:
            md_text = f.read()
        for s in ("Tỷ lệ giải quyết đúng hạn", "100.0%", "Hồ sơ đã quá hạn (1)", "A-03", "Trung tâm tài chính quốc tế"):
            self.assertIn(s, md_text)
        with zipfile.ZipFile(next(p for p in r["paths"] if p.endswith(".xlsx"))) as z:
            wbx = z.read("xl/workbook.xml").decode()
        for s in ("Tổng hợp", "Theo lĩnh vực", "Theo cán bộ", "Cảnh báo", "Danh sách hồ sơ"):
            self.assertIn(s, wbx)

    def test_header_mapping(self):
        m = _map_header(["STT", "Mã HS", "Tên tổ chức", "Lĩnh vực", "Thời hạn giải quyết", "Ngày hẹn trả"])
        self.assertEqual(sorted(m.values()), sorted(["ma_ho_so", "doanh_nghiep", "linh_vuc", "so_ngay", "han_xl"]))


class BackupTests(unittest.TestCase):
    def test_backup_restore(self):
        from kiiscan.backup import make_backup, restore_backup
        from kiiscan.paths import data_path
        cfg = load_config()
        db = Database()
        HoSoStore(db, cfg).save({"doanh_nghiep": "Sao lưu", "thu_tuc": "Thủ tục khác"})
        z = make_backup(cfg)
        with zipfile.ZipFile(z) as f:
            self.assertIn("kiiscan.db", f.namelist())
            self.assertIn("config.json", f.namelist())
        db.close()
        os.remove(data_path("kiiscan.db"))
        restore_backup(z)
        db = Database()
        self.assertEqual(HoSoStore(db, cfg).all()[0]["doanh_nghiep"], "Sao lưu")
        db.close()


class ReportIntegrationTests(unittest.TestCase):
    def test_document_columns_in_report(self):
        from kiiscan.docx_writer import Docx
        from kiiscan.report import build_report
        from kiiscan.scanner import Scanner
        folder = tempfile.mkdtemp()
        cfg = load_config()
        cfg["folders"] = [folder]
        db = Database(os.path.join(tempfile.mkdtemp(), "r.db"))
        Scanner(cfg, db).scan()
        d = Docx()
        for line in QD.splitlines():
            d.paragraph(line)
        d.save(os.path.join(folder, "QD_1234.docx"))
        Scanner(cfg, db).scan()
        cfg["report"]["columns"] = ["stt", "so_ky_hieu", "ngay_ban_hanh", "trich_yeu", "do_mat", "linh_vuc"]
        r = build_report(cfg, db, "day", formats=["md", "xlsx"])
        md = r["markdown"]
        for s in ("1234/QĐ-UBND", "15/03/2026", "Sổ văn bản (1 văn bản", "Văn bản MẬT / KHẨN", "Theo lĩnh vực"):
            self.assertIn(s, md)
        with zipfile.ZipFile(next(p for p in r["paths"] if p.endswith(".xlsx"))) as z:
            self.assertIn("Sổ văn bản", z.read("xl/workbook.xml").decode())
        db.close()


if __name__ == "__main__":
    unittest.main()
