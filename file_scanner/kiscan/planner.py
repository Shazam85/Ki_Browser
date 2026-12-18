"""Kế hoạch tuần: tạo / lặp kế hoạch cho tuần sau, ghi số tuần, ngày tháng năm chi tiết.

Mỗi tuần lưu 1 file JSON (data/plans/json/2026-W52.json) + xuất md/html/docx theo mẫu tên.
"""
import json
import logging
import os
import uuid
from datetime import date, datetime, timedelta

from . import timeutil as tu
from .paths import data_path, resolve
from .report import build_context, output_name, write_outputs

log = logging.getLogger("kiscan")


def plan_json_path(year: int, week: int) -> str:
    return data_path("plans", "json", f"{year}-W{week:02d}.json")


def new_task(title, day="", source="manual", note="", done=False):
    return {"id": uuid.uuid4().hex[:8], "title": title.strip(), "day": day, "done": done,
            "source": source, "note": note, "priority": "", "result": ""}


def empty_plan(year: int, week: int) -> dict:
    monday = tu.monday_of_iso_week(year, week)
    return {"year": year, "week": week, "start": monday.isoformat(),
            "end": (monday + timedelta(days=6)).isoformat(),
            "created": datetime.now().isoformat(timespec="seconds"),
            "updated": datetime.now().isoformat(timespec="seconds"),
            "goals": "", "notes": "", "review": "", "tasks": []}


def load_plan(year: int, week: int) -> dict | None:
    p = plan_json_path(year, week)
    if not os.path.exists(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def load_or_create(year: int, week: int) -> dict:
    return load_plan(year, week) or empty_plan(year, week)


def task_date(plan: dict, day_key: str) -> date | None:
    if day_key not in tu.DAY_KEYS:
        return None
    return date.fromisoformat(plan["start"]) + timedelta(days=tu.DAY_KEYS.index(day_key))


def _has(plan, title, day):
    t = title.strip().lower()
    return any(x["title"].strip().lower() == t and x["day"] == day for x in plan["tasks"])


def add_task(plan, title, day="", source="manual", note=""):
    if title.strip() and not _has(plan, title, day):
        plan["tasks"].append(new_task(title, day, source, note))
        return True
    return False


def week_review(cfg, db, plan_prev: dict | None, ref: date) -> str:
    """Tổng kết tuần hiện tại: tiến độ việc + hoạt động file."""
    w = tu.week_info(ref)
    lines = []
    if plan_prev and plan_prev["tasks"]:
        total = len(plan_prev["tasks"])
        done = sum(1 for t in plan_prev["tasks"] if t["done"])
        lines.append(f"Tuần {w['week']:02d}/{w['year']}: hoàn thành {done}/{total} việc "
                     f"({done * 100 // total}%).")
    if db is not None:
        try:
            ctx = build_context({**cfg, "summary": {**cfg.get("summary", {}), "enabled": False}},
                                db, "week", w["monday"], w["sunday"])
            lines.append(f"Hoạt động file tuần {w['week']:02d}: {ctx['so_moi']} file tạo mới, "
                         f"{ctx['so_sua']} file chỉnh sửa, {ctx['so_xoa']} file đã xóa.")
            top = [it["ten_file"] for it in (ctx["ds_moi"] + ctx["ds_sua"])[:8]]
            if top:
                lines.append("File tiêu biểu: " + "; ".join(top) + ".")
        except Exception as e:
            log.warning("Không lấy được hoạt động file cho tổng kết tuần: %s", e)
    return " ".join(lines)


def create_next_week_plan(cfg, db=None, ref: date | None = None, repeat_all=None, save=True) -> dict:
    """Lặp kế hoạch sang tuần sau của tuần chứa ngày `ref` (mặc định hôm nay)."""
    pcfg = cfg.get("plan", {})
    ref = ref or date.today()
    cur = tu.week_info(ref)
    nxt = tu.week_info(cur["monday"] + timedelta(days=7))
    prev_plan = load_plan(cur["year"], cur["week"])
    plan = load_or_create(nxt["year"], nxt["week"])
    repeat_all = pcfg.get("repeat_all_tasks", False) if repeat_all is None else repeat_all

    # 1) việc lặp lại cố định
    rec = pcfg.get("recurring", {})
    for key in tu.DAY_KEYS:
        for t in rec.get(key, []):
            add_task(plan, t, key, "recurring")
    for t in rec.get("*", []):
        for key in tu.DAY_KEYS[:5]:
            add_task(plan, t, key, "recurring")
    for t in rec.get("week", []):
        add_task(plan, t, "", "recurring")

    # 2) việc chưa xong tuần này -> chuyển tiếp; hoặc lặp lại toàn bộ
    if prev_plan:
        tag = f"Tuần {cur['week']:02d}/{cur['year']}"
        for t in prev_plan["tasks"]:
            if t["source"] == "recurring":
                continue
            if not t["done"] and pcfg.get("carry_over_unfinished", True):
                add_task(plan, t["title"], t["day"], "carry", f"Chuyển tiếp từ {tag}")
            elif repeat_all:
                add_task(plan, t["title"], t["day"], "repeat", f"Lặp lại từ {tag}")
        if not plan.get("goals") and prev_plan.get("goals"):
            plan["goals"] = prev_plan["goals"]

    if pcfg.get("include_week_review", True):
        plan["review"] = week_review(cfg, db, prev_plan, ref)
    if save:
        save_plan(cfg, plan)
    return plan


SOURCE_LABEL = {"recurring": "định kỳ", "carry": "chuyển tiếp", "repeat": "lặp lại", "manual": ""}


def render_plan_md(plan: dict, cfg: dict) -> str:
    start = date.fromisoformat(plan["start"])
    end = date.fromisoformat(plan["end"])
    total = len(plan["tasks"])
    done = sum(1 for t in plan["tasks"] if t["done"])
    rcfg = cfg.get("report", {})
    L = [f"# KẾ HOẠCH CÔNG VIỆC TUẦN {plan['week']:02d}/{plan['year']}", ""]
    if rcfg.get("department"):
        L.append(f"**Đơn vị:** {rcfg['department']}")
    if rcfg.get("author"):
        L.append(f"**Người lập:** {rcfg['author']}")
    L += [f"**Thời gian:** từ Thứ Hai, ngày {tu.fmt_date(start)} đến Chủ Nhật, ngày {tu.fmt_date(end)}",
          f"**Tuần thứ:** {plan['week']:02d} / {tu.week_info(start)['weeks_in_year']} tuần của năm {plan['year']}",
          f"**Ngày lập:** {tu.vn_full(datetime.now())}",
          f"**Tiến độ:** {done}/{total} việc đã hoàn thành", ""]
    if plan.get("goals"):
        L += ["## Mục tiêu tuần", "", plan["goals"], ""]
    if plan.get("review"):
        L += ["## Tổng kết tuần trước", "", plan["review"], ""]

    L += ["## Bảng tổng hợp", "", "| Thứ | Ngày | Số việc | Đã xong |", "|---|---|---|---|"]
    for i, key in enumerate(tu.DAY_KEYS):
        ts = [t for t in plan["tasks"] if t["day"] == key]
        d = start + timedelta(days=i)
        L.append(f"| {tu.VN_DAYS[i]} | {tu.fmt_date(d)} | {len(ts)} | {sum(t['done'] for t in ts)} |")
    L.append("")
    L += ["## Chi tiết theo ngày", ""]

    def task_line(t):
        extra = [x for x in (t.get("priority") and f"ưu tiên: {t['priority']}",
                             SOURCE_LABEL.get(t["source"]), t.get("note"),
                             t.get("result") and f"kết quả: {t['result']}") if x]
        return f"- [{'x' if t['done'] else ' '}] {t['title']}" + (f" *({'; '.join(extra)})*" if extra else "")

    week_tasks = [t for t in plan["tasks"] if t["day"] not in tu.DAY_KEYS]
    if week_tasks:
        L += ["### Cả tuần", ""] + [task_line(t) for t in week_tasks] + [""]
    for i, key in enumerate(tu.DAY_KEYS):
        ts = [t for t in plan["tasks"] if t["day"] == key]
        if not ts and i >= 5:
            continue
        d = start + timedelta(days=i)
        L += [f"### {tu.VN_DAYS[i]} — ngày {tu.fmt_date(d)}", ""]
        L += [task_line(t) for t in ts] if ts else ["- (chưa có việc)"]
        L.append("")
    if plan.get("notes"):
        L += ["## Ghi chú", "", plan["notes"], ""]
    try:
        upd = tu.fmt_dt(datetime.fromisoformat(plan.get("updated", "")))
    except ValueError:
        upd = ""
    L.append(f"*Kế hoạch được tạo bởi KiScan. Cập nhật lúc {upd}.*")
    return "\n".join(L)


def save_plan(cfg: dict, plan: dict, export=True) -> list:
    plan["updated"] = datetime.now().isoformat(timespec="seconds")
    p = plan_json_path(plan["year"], plan["week"])
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)
    if not export:
        return [p]
    pcfg = cfg.get("plan", {})
    start, end = date.fromisoformat(plan["start"]), date.fromisoformat(plan["end"])
    base = output_name(pcfg, "KeHoach", start, end, "KeHoach_{nam}-W{tuan:02d}_{tu}_den_{den}")
    md = render_plan_md(plan, cfg)
    paths = write_outputs(md, f"Kế hoạch tuần {plan['week']}/{plan['year']}",
                          resolve(pcfg.get("output_dir", "plans")), base,
                          [f for f in pcfg.get("formats", ["md", "html"]) if f != "csv"], True)
    log.info("Đã lưu kế hoạch tuần %s/%s: %s", plan["week"], plan["year"], ", ".join(paths))
    return [p] + paths


def list_plans() -> list:
    d = data_path("plans", "json", "x")
    folder = os.path.dirname(d)
    out = []
    for n in sorted(os.listdir(folder)):
        if n.endswith(".json"):
            try:
                y, w = n[:-5].split("-W")
                out.append((int(y), int(w)))
            except ValueError:
                pass
    return out
