import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_tmp = tempfile.mkdtemp()
os.environ["KISCAN_DATA"] = os.path.join(_tmp, "data")

from kiscan import timeutil as tu  # noqa: E402
from kiscan.config import load_config  # noqa: E402
from kiscan.db import Database  # noqa: E402
from kiscan.docx_writer import Docx  # noqa: E402
from kiscan.extract import extract_text  # noqa: E402
from kiscan.planner import create_next_week_plan, load_plan, save_plan  # noqa: E402
from kiscan.report import build_report  # noqa: E402
from kiscan.scanner import Scanner  # noqa: E402
from kiscan.scheduler import is_due  # noqa: E402
from kiscan.summarize import keywords, summarize_offline  # noqa: E402
from kiscan.templating import render, safe_format  # noqa: E402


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


class EndToEnd(unittest.TestCase):
    def test_scan_report_plan(self):
        cfg = load_config()
        folder = os.path.join(_tmp, "docs")
        os.makedirs(folder)
        cfg["folders"] = [folder]
        db = Database(os.path.join(_tmp, "t.db"))
        open(os.path.join(folder, "a.txt"), "w", encoding="utf-8").write("Nội dung ban đầu của tài liệu a.")
        r1 = Scanner(cfg, db).scan()
        self.assertEqual(r1.baseline_roots, [folder])
        d = Docx()
        d.paragraph("Hợp đồng mua bán thiết bị văn phòng giữa hai công ty.")
        d.save(os.path.join(folder, "hop_dong.docx"))
        time.sleep(0.05)
        with open(os.path.join(folder, "a.txt"), "a", encoding="utf-8") as f:
            f.write(" Thêm dòng mới.")
        r2 = Scanner(cfg, db).scan()
        self.assertEqual([os.path.basename(x) for x in r2.new], ["hop_dong.docx"])
        self.assertEqual([os.path.basename(x) for x in r2.modified], ["a.txt"])
        self.assertIn("Hợp đồng", extract_text(os.path.join(folder, "hop_dong.docx")))
        os.remove(os.path.join(folder, "a.txt"))
        r3 = Scanner(cfg, db).scan()
        self.assertEqual(len(r3.deleted), 1)

        rep = build_report(cfg, db, "day", formats=["md", "html", "docx", "csv", "txt"])
        self.assertEqual(len(rep["paths"]), 5)
        self.assertIn("hop_dong.docx", rep["markdown"])
        self.assertIn("Hợp đồng mua bán", rep["markdown"])

        plan = create_next_week_plan(cfg, db, date(2026, 12, 18))
        self.assertEqual((plan["year"], plan["week"]), (2026, 52))
        plan["tasks"][0]["done"] = False
        plan["tasks"].append({"id": "x1", "title": "Việc dang dở", "day": "tue", "done": False,
                              "source": "manual", "note": ""})
        save_plan(cfg, plan, export=False)
        nxt = create_next_week_plan(cfg, db, date(2026, 12, 21))
        self.assertEqual((nxt["year"], nxt["week"]), (2026, 53))
        self.assertTrue(any(t["title"] == "Việc dang dở" and t["source"] == "carry" for t in nxt["tasks"]))
        nxt2 = create_next_week_plan(cfg, db, date(2026, 12, 28))
        self.assertEqual((nxt2["year"], nxt2["week"]), (2027, 1))
        self.assertIsNotNone(load_plan(2027, 1))
        db.close()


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
