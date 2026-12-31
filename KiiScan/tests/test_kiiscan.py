import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_tmp = tempfile.mkdtemp()
os.environ["KIISCAN_DATA"] = os.path.join(_tmp, "data")

from kiiscan import timeutil as tu  # noqa: E402
from kiiscan.config import load_config  # noqa: E402
from kiiscan.db import Database  # noqa: E402
from kiiscan.docx_writer import Docx  # noqa: E402
from kiiscan.extract import extract_text  # noqa: E402
from kiiscan.planner import create_next_week_plan, load_plan, save_plan  # noqa: E402
from kiiscan.report import build_report  # noqa: E402
from kiiscan.scanner import Scanner  # noqa: E402
from kiiscan.scheduler import is_due  # noqa: E402
from kiiscan.summarize import keywords, summarize_offline  # noqa: E402
from kiiscan.templating import render, safe_format  # noqa: E402

try:
    import fpdf  # noqa: F401
    HAS_FPDF = True
except ImportError:
    HAS_FPDF = False


class TimeTests(unittest.TestCase):
    def test_week(self):
        w = tu.week_info(date(2026, 12, 18))
        self.assertEqual((w["year"], w["week"]), (2026, 51))
        self.assertEqual(w["monday"], date(2026, 12, 14))
        self.assertEqual(w["weeks_in_year"], 53)
        # tuần ISO vắt năm: 01/01/2027 thuộc tuần 53 của 2026
        self.assertEqual(tu.week_info(date(2027, 1, 1))["week"], 53)

    def test_periods(self):
        self.assertEqual(tu.period_range("week", date(2026, 12, 18)), (date(2026, 12, 14), date(2026, 12, 20)))
        self.assertEqual(tu.period_range("last_month", date(2026, 3, 10)), (date(2026, 2, 1), date(2026, 2, 28)))
        self.assertEqual(tu.parse_date("05/01/2027"), date(2027, 1, 5))
        self.assertIn("Thứ Sáu", tu.vn_full(date(2026, 12, 18)))


class TemplateTests(unittest.TestCase):
    def test_render(self):
        out = render("{{a}}{{#ds}}[{{x}}]{{/ds}}{{^rong}}trống{{/rong}}", {"a": 1, "ds": [{"x": 2}, {"x": 3}], "rong": []})
        self.assertEqual(out, "1[2][3]trống")
        self.assertEqual(render("{{v}}", {"v": "{{a}}", "a": "X"}), "{{a}}")

    def test_name(self):
        self.assertEqual(safe_format("BC_{nam}-W{tuan:02d}", {"nam": 2026, "tuan": 5}), "BC_2026-W05")
        self.assertEqual(safe_format("A/{x}", {"x": "b"}), "A_b")


class SummaryTests(unittest.TestCase):
    def test_offline(self):
        txt = ("Dự án cầu đã hoàn thành 80% khối lượng. Ban quản lý dự án đề xuất tăng ca. "
               "Thời tiết hôm nay đẹp trời. Dự án cần thêm vốn để kịp tiến độ dự án.")
        s = summarize_offline(txt, 2)
        self.assertIn("Dự án", s)
        self.assertIn("dự án", keywords(txt))


def make_png(path, w=40, h=30):
    import struct
    import zlib
    raw = b"".join(b"\x00" + b"\xff\x80\x00" * w for _ in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def make_xlsx(path):
    from kiiscan.xlsx_writer import Workbook
    wb = Workbook()
    sh = wb.add_sheet("Doanh thu")
    sh.add_table(["Tháng", "Doanh thu"], [["Tháng 11", 1200], ["Tháng 12", 1500]])
    wb.save(path)


def make_pdf(path):
    from kiiscan.pdf_writer import md_to_pdf
    md_to_pdf("# Biên bản nghiệm thu\n\nBiên bản nghiệm thu công trình trường học đã được ký kết "
              "giữa chủ đầu tư và nhà thầu thi công vào cuối tháng.", path, "Biên bản")


class EndToEnd(unittest.TestCase):
    def test_scan_report_plan(self):
        cfg = load_config()
        folder = os.path.join(_tmp, "docs")
        os.makedirs(folder)
        cfg["folders"] = [folder]
        db = Database(os.path.join(_tmp, "t.db"))
        d = Docx()
        d.paragraph("Nội dung ban đầu của tài liệu kế hoạch.")
        d.save(os.path.join(folder, "a.docx"))
        open(os.path.join(folder, "ghi_chu.txt"), "w", encoding="utf-8").write("không quét file txt")
        r1 = Scanner(cfg, db).scan()
        self.assertEqual(r1.baseline_roots, [folder])
        self.assertEqual(r1.total, 1)  # chỉ Word/Excel/PDF/ảnh, bỏ .txt

        d = Docx()
        d.paragraph("Hợp đồng mua bán thiết bị văn phòng giữa hai công ty.")
        d.save(os.path.join(folder, "hop_dong.docx"))
        make_xlsx(os.path.join(folder, "doanh_thu.xlsx"))
        make_png(os.path.join(folder, "anh_hien_truong.png"))
        if HAS_FPDF:
            make_pdf(os.path.join(folder, "bien_ban.pdf"))
        time.sleep(0.05)
        d = Docx()
        d.paragraph("Nội dung đã sửa đổi của tài liệu kế hoạch, bổ sung thêm phần ngân sách.")
        d.save(os.path.join(folder, "a.docx"))
        r2 = Scanner(cfg, db).scan()
        expect = {"hop_dong.docx", "doanh_thu.xlsx", "anh_hien_truong.png"} | ({"bien_ban.pdf"} if HAS_FPDF else set())
        self.assertEqual({os.path.basename(x) for x in r2.new}, expect)
        self.assertEqual([os.path.basename(x) for x in r2.modified], ["a.docx"])
        self.assertIn("Hợp đồng", extract_text(os.path.join(folder, "hop_dong.docx")))
        os.remove(os.path.join(folder, "a.docx"))
        r3 = Scanner(cfg, db).scan()
        self.assertEqual(len(r3.deleted), 1)

        # chọn cột + đổi tên cột + tắt mục
        cfg["report"]["columns"] = ["stt", "ten_file", "loai_file", "so_trang", "kich_thuoc_anh", "tom_tat"]
        cfg["report"]["column_labels"] = {"tom_tat": "Nội dung chính"}
        cfg["report"]["sections"] = {"theo_thu_muc": False}
        fmts = ["xlsx", "docx", "md", "html", "csv", "txt"] + (["pdf"] if HAS_FPDF else [])
        rep = build_report(cfg, db, "day", formats=fmts)
        self.assertEqual(len(rep["paths"]), len(fmts))
        md = rep["markdown"]
        self.assertIn("| STT | Tên file | Loại | Số trang / sheet | Kích thước ảnh | Nội dung chính |", md)
        self.assertIn("40×30 px", md)
        self.assertIn("1 sheet", md)
        self.assertIn("Hợp đồng mua bán", md)
        self.assertNotIn("Theo thư mục", md)
        self.assertNotIn("ghi_chu.txt", md)

        import zipfile
        xlsx = next(p for p in rep["paths"] if p.endswith(".xlsx"))
        with zipfile.ZipFile(xlsx) as z:
            names = z.namelist()
            sheet2 = z.read("xl/worksheets/sheet2.xml").decode("utf-8")
        self.assertIn("xl/worksheets/sheet2.xml", names)
        self.assertIn("Nội dung chính", sheet2)
        try:
            import openpyxl  # kiểm tra Excel đọc được (nếu có thư viện)
            wb = openpyxl.load_workbook(xlsx)
            self.assertEqual(wb.sheetnames[:2], ["Tổng quan", "Chi tiết"])
            self.assertEqual(wb["Chi tiết"]["F1"].value, "Nội dung chính")
        except ImportError:
            pass
        if HAS_FPDF:
            pdf = next(p for p in rep["paths"] if p.endswith(".pdf"))
            with open(pdf, "rb") as f:
                self.assertTrue(f.read(5) == b"%PDF-")
            try:
                from pypdf import PdfReader
                text = "".join(pg.extract_text() for pg in PdfReader(pdf).pages)
                self.assertIn("Hợp đồng", text)
                self.assertIn("Biên bản nghiệm thu", md)
            except ImportError:
                pass

        plan = create_next_week_plan(cfg, db, date(2026, 12, 18))
        self.assertEqual((plan["year"], plan["week"]), (2026, 52))
        plan["tasks"].append({"id": "x1", "title": "Việc dang dở", "day": "tue", "done": False,
                              "source": "manual", "note": ""})
        paths = save_plan(cfg, plan, export=True)
        self.assertTrue(any(p.endswith(".xlsx") for p in paths))
        nxt = create_next_week_plan(cfg, db, date(2026, 12, 21))
        self.assertEqual((nxt["year"], nxt["week"]), (2026, 53))
        self.assertTrue(any(t["title"] == "Việc dang dở" and t["source"] == "carry" for t in nxt["tasks"]))
        nxt2 = create_next_week_plan(cfg, db, date(2026, 12, 28))
        self.assertEqual((nxt2["year"], nxt2["week"]), (2027, 1))
        self.assertIsNotNone(load_plan(2027, 1))
        db.close()

    def test_filter_change_is_not_deletion(self):
        cfg = load_config()
        folder = os.path.join(_tmp, "loc")
        os.makedirs(folder)
        cfg["folders"] = [folder]
        db = Database(os.path.join(_tmp, "loc.db"))
        make_png(os.path.join(folder, "x.png"))
        Docx().save(os.path.join(folder, "y.docx"))
        Scanner(cfg, db).scan()
        cfg["scan_groups"] = ["word"]  # bỏ nhóm ảnh
        r = Scanner(cfg, db).scan()
        self.assertEqual(r.deleted, [])
        db.close()


class PdfFallbackTests(unittest.TestCase):
    def test_missing_pdf_engine_keeps_other_formats(self):
        from unittest import mock

        from kiiscan import report
        out = tempfile.mkdtemp()
        warns = []
        with mock.patch.object(report, "write_pdf", side_effect=RuntimeError("thiếu fpdf2")):
            paths = report.write_outputs("# Tiêu đề\n\nNội dung", "T", out, "bc", ["docx", "pdf", "md"],
                                         warnings=warns)
        self.assertEqual(sorted(os.path.basename(p) for p in paths), ["bc.docx", "bc.md"])
        self.assertEqual(warns, ["thiếu fpdf2"])


class ImageTests(unittest.TestCase):
    def test_png_info(self):
        from kiiscan.imageinfo import _header_size, image_info
        p = os.path.join(_tmp, "i.png")
        make_png(p, 64, 48)
        self.assertEqual(_header_size(p), ("PNG", 64, 48))
        self.assertEqual((image_info(p)["width"], image_info(p)["height"]), (64, 48))


class FileTypeTests(unittest.TestCase):
    def test_groups(self):
        from kiiscan.filetypes import allowed_extensions
        a = allowed_extensions({"scan_groups": ["word", "excel", "pdf", "image"]})
        for e in (".docx", ".doc", ".xlsx", ".xls", ".pdf", ".jpg", ".png", ".heic"):
            self.assertIn(e, a)
        self.assertNotIn(".txt", a)
        self.assertIn(".pptx", allowed_extensions({"scan_groups": ["pdf"], "extra_ext": ["pptx"]}))


class ThemeTests(unittest.TestCase):
    def test_resolve(self):
        from kiiscan.theme import THEMES, resolve_colors
        c = resolve_colors({"theme": "Tối", "colors": {"accent": "#FF0000", "bg": "sai"}})
        self.assertEqual(c["accent"], "#FF0000")
        self.assertEqual(c["bg"], THEMES["Tối"]["bg"])


class SchedulerTests(unittest.TestCase):
    def test_due(self):
        job = {"time": "17:30", "days": ["fri"], "enabled": True}
        fri = datetime(2026, 12, 18, 17, 31)
        self.assertTrue(is_due(job, fri, None))
        self.assertFalse(is_due(job, datetime(2026, 12, 18, 17, 0), None))
        self.assertFalse(is_due(job, datetime(2026, 12, 17, 18, 0), None))
        self.assertFalse(is_due(job, fri, fri.timestamp()))
        self.assertTrue(is_due({"every_minutes": 10}, fri, fri.timestamp() - 601))


if __name__ == "__main__":
    unittest.main()
