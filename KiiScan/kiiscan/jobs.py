"""Thực thi công việc: quét, quét + báo cáo, lập kế hoạch tuần sau."""
import logging
import os
from datetime import date

from .planner import create_next_week_plan
from .report import build_report
from .scanner import Scanner

log = logging.getLogger("kiiscan")

ACTIONS = {
    "scan": "Quét thay đổi",
    "scan_report": "Quét + lập báo cáo",
    "report": "Chỉ lập báo cáo",
    "weekly_plan": "Lập kế hoạch tuần sau (+ báo cáo tuần)",
    "lanhdao_report": "Báo cáo lãnh đạo (hồ sơ, cảnh báo hạn, văn bản)",
    "canh_bao": "Kiểm tra hồ sơ quá hạn / sắp đến hạn",
    "backup": "Sao lưu dữ liệu",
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
    if action == "lanhdao_report":
        from .lanhdao import build as build_lanhdao
        r = build_lanhdao(cfg, db, job.get("period", "week"))
        msgs.append("Báo cáo lãnh đạo: " + ", ".join(os.path.basename(p) for p in r["paths"]))
    if action == "canh_bao":
        from .hoso import HoSoStore
        cb = HoSoStore(db, cfg).canh_bao()
        msgs.append(canh_bao_text(cb))
    if action == "backup":
        from .backup import make_backup
        msgs.append("Sao lưu: " + os.path.basename(make_backup(cfg)))
    text = " | ".join(msgs)
    log.info("[%s] %s", job.get("name"), text)
    return text


def canh_bao_text(cb: dict) -> str:
    parts = []
    for key, label in (("qua_han", "quá hạn"), ("den_han_hom_nay", "đến hạn hôm nay"), ("sap_han", "sắp đến hạn"),
                       ("cho_bo_sung", "chờ bổ sung"), ("gp_sap_het_han", "giấy phép sắp hết hiệu lực")):
        if cb.get(key):
            parts.append(f"{len(cb[key])} {label}")
    return ("Hồ sơ: " + ", ".join(parts)) if parts else "Không có hồ sơ cần cảnh báo"
