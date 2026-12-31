"""Thực thi công việc: quét, quét + báo cáo, lập kế hoạch tuần sau."""
import logging
import os
from datetime import date

from .planner import create_next_week_plan
from .report import build_report
from .scanner import Scanner

log = logging.getLogger("kiscan")

ACTIONS = {
    "scan": "Quét thay đổi",
    "scan_report": "Quét + lập báo cáo",
    "report": "Chỉ lập báo cáo",
    "weekly_plan": "Lập kế hoạch tuần sau (+ báo cáo tuần)",
}


def run_job(cfg, db, job: dict, progress=None) -> str:
    action = job.get("action", "scan")
    msgs = []
    if action in ("scan", "scan_report", "weekly_plan"):
        res = Scanner(cfg, db).scan(progress=progress, trigger=f"lịch:{job.get('name', '')}")
        msgs.append(res.summary_text())
    if action in ("scan_report", "report"):
        r = build_report(cfg, db, job.get("period", "day"), progress=progress)
        msgs.append("Báo cáo: " + ", ".join(os.path.basename(p) for p in r["paths"]))
    if action == "weekly_plan":
        r = build_report(cfg, db, "week", progress=progress)
        msgs.append("Báo cáo tuần: " + ", ".join(os.path.basename(p) for p in r["paths"]))
        plan = create_next_week_plan(cfg, db, date.today())
        msgs.append(f"Đã lập kế hoạch tuần {plan['week']:02d}/{plan['year']} "
                    f"({len(plan['tasks'])} việc)")
    text = " | ".join(msgs)
    log.info("[%s] %s", job.get("name"), text)
    return text
