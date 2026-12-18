"""Tạo báo cáo công việc theo ngày / tuần / tháng / giai đoạn tùy chọn."""
import csv
import logging
import os
from collections import Counter, OrderedDict
from datetime import datetime, timedelta

from . import md_convert, timeutil as tu
from .config import template_path
from .extract import can_extract, extract_text, file_type_label
from .paths import resolve
from .summarize import summarize
from .templating import render, safe_format

log = logging.getLogger("kiscan")

KIND_FILE_LABEL = {"day": "Ngay", "yesterday": "Ngay", "week": "Tuan", "last_week": "Tuan",
                   "month": "Thang", "last_month": "Thang", "range": "GiaiDoan"}
KIND_TITLE = {"day": "NGÀY", "yesterday": "NGÀY", "week": "TUẦN", "last_week": "TUẦN",
              "month": "THÁNG", "last_month": "THÁNG", "range": "GIAI ĐOẠN"}


def human_size(n) -> str:
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def read_template(name: str, fallback: str = "") -> str:
    try:
        with open(template_path(name), "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return fallback


def ensure_summary(cfg, db, rec, progress=None):
    scfg = cfg.get("summary", {})
    if not scfg.get("enabled", True) or rec.get("deleted"):
        return rec
    if rec.get("summary_mtime") == rec.get("mtime") and rec.get("summary") is not None:
        return rec
    if not can_extract(rec.get("ext") or "") or (rec.get("size") or 0) > scfg.get("max_file_mb", 30) * 1048576:
        return rec
    try:
        if progress:
            progress(f"Đang đọc & tóm tắt: {rec['name']}", None)
        text = extract_text(rec["path"], int(scfg.get("max_chars", 200000)))
        r = summarize(text, cfg, rec["name"])
    except Exception as e:  # file đang mở, hỏng, thiếu pypdf…
        log.warning("Không đọc được %s: %s", rec["path"], e)
        r = {"summary": "", "keywords": "", "word_count": 0, "engine": f"lỗi: {e}"}
    db.save_summary(rec["path"], r["summary"], r["keywords"], r["word_count"], rec["mtime"], r["engine"])
    rec.update(summary=r["summary"], keywords=r["keywords"], word_count=r["word_count"],
               summary_mtime=rec["mtime"], summary_engine=r["engine"])
    return rec


def collect(cfg, db, start, end):
    s_ts, e_ts = tu.to_ts_range(start, end)
    roots = [os.path.normpath(f) for f in cfg.get("folders", []) if f]
    if roots:
        rows = db.files_in_roots(roots, "deleted=0 AND ((ctime>=? AND ctime<?) OR (mtime>=? AND mtime<?))",
                                 (s_ts, e_ts, s_ts, e_ts))
    else:
        rows = db.query("SELECT * FROM files WHERE deleted=0 AND ((ctime>=? AND ctime<?) OR "
                        "(mtime>=? AND mtime<?))", (s_ts, e_ts, s_ts, e_ts))
    created, modified = [], []
    for r in rows:
        if r["ctime"] is not None and s_ts <= r["ctime"] < e_ts:
            r["status"], r["t"] = "Tạo mới", r["ctime"]
            created.append(r)
        else:
            r["status"], r["t"] = "Chỉnh sửa", r["mtime"]
            modified.append(r)
    deleted = []
    if cfg.get("report", {}).get("include_deleted", True):
        seen = set()
        for ev in db.events_between(s_ts, e_ts, ["deleted"], roots or None):
            if ev["path"] not in seen:
                seen.add(ev["path"])
                deleted.append({"path": ev["path"], "name": os.path.basename(ev["path"]),
                                "t": ev["time"], "status": "Đã xóa", "size": ev["size"]})
    created.sort(key=lambda r: r["t"])
    modified.sort(key=lambda r: r["t"])
    return created, modified, deleted


def _item(rec, stt, form_tpl):
    dt = datetime.fromtimestamp(rec["t"])
    item = {
        "stt": stt, "ten_file": rec["name"], "duong_dan": rec["path"],
        "thu_muc": os.path.dirname(rec["path"]), "loai_file": file_type_label(rec.get("ext") or ""),
        "phan_mo_rong": rec.get("ext") or "", "trang_thai": rec["status"],
        "kich_thuoc": human_size(rec.get("size")), "thoi_gian": tu.fmt_dt(dt),
        "thu": tu.weekday_name(dt), "tuan": tu.week_info(dt)["week"],
        "ngay_tao": tu.fmt_dt(rec.get("ctime")), "ngay_sua": tu.fmt_dt(rec.get("mtime")),
        "tom_tat": rec.get("summary") or "", "tu_khoa": rec.get("keywords") or "",
        "so_tu": rec.get("word_count") or "", "so_lan_sua": rec.get("change_count") or 0,
        "ghi_chu": "" if not str(rec.get("summary_engine", "")).startswith("lỗi")
        else "Không đọc được nội dung (" + rec["summary_engine"][5:] + ")",
    }
    item["phieu"] = render(form_tpl, item).rstrip() + "\n"
    return item


def build_context(cfg, db, kind, start, end, progress=None):
    rcfg = cfg.get("report", {})
    created, modified, deleted = collect(cfg, db, start, end)
    limit = int(cfg.get("summary", {}).get("max_files_per_report", 300))
    for i, rec in enumerate(created + modified):
        if i >= limit:
            break
        ensure_summary(cfg, db, rec, progress)
    form_tpl = read_template(rcfg.get("form_template", "mau_tom_tat.txt"),
                             "**{{stt}}. {{ten_file}}**\n- {{trang_thai}}: {{thoi_gian}}\n")
    ds_moi = [_item(r, i, form_tpl) for i, r in enumerate(created, 1)]
    ds_sua = [_item(r, i, form_tpl) for i, r in enumerate(modified, 1)]
    ds_xoa = [{"duong_dan": r["path"], "ten_file": r["name"], "thoi_gian": tu.fmt_dt(r["t"])}
              for r in deleted]

    days = OrderedDict()
    d = start
    while d <= end:
        days[d] = Counter()
        d += timedelta(days=1)
    for lst, key in ((created, "moi"), (modified, "sua"), (deleted, "xoa")):
        for r in lst:
            day = datetime.fromtimestamp(r["t"]).date()
            if day in days:
                days[day][key] += 1
    theo_ngay = [{"ngay": tu.fmt_date(k), "thu": tu.weekday_name(k), "tuan": tu.week_info(k)["week"],
                  "moi": v["moi"], "sua": v["sua"], "xoa": v["xoa"]} for k, v in days.items()
                 if v or len(days) <= 31]
    active = created + modified
    by_type = Counter(file_type_label(r.get("ext") or "") for r in active)
    by_dir = Counter(os.path.dirname(r["path"]) for r in active)
    w = tu.week_info(start)
    title = rcfg.get("title", "BÁO CÁO CÔNG VIỆC")
    ctx = {
        "tieu_de": f"{title} {KIND_TITLE.get(kind, '')}".strip(),
        "ky_bao_cao": tu.period_label(kind, start, end),
        "tu_ngay": tu.fmt_date(start), "den_ngay": tu.fmt_date(end),
        "tuan": f"{w['week']:02d}" if start == end or kind in ("week", "last_week")
        else f"{w['week']:02d}–{tu.week_info(end)['week']:02d}",
        "nam": w["year"], "tuan_tu": tu.fmt_date(w["monday"]), "tuan_den": tu.fmt_date(w["sunday"]),
        "ngay_lap": tu.vn_full(datetime.now()) + datetime.now().strftime(", %H:%M"),
        "nguoi_lap": rcfg.get("author", ""), "don_vi": rcfg.get("department", ""),
        "so_moi": len(created), "so_sua": len(modified), "so_xoa": len(deleted),
        "tong": len(created) + len(modified) + len(deleted),
        "tong_dung_luong": human_size(sum(r.get("size") or 0 for r in active)),
        "theo_ngay": theo_ngay,
        "theo_loai": [{"loai": k, "so": v} for k, v in by_type.most_common()],
        "theo_thu_muc": [{"thu_muc": k, "so": v} for k, v in by_dir.most_common(30)],
        "ds_moi": ds_moi, "ds_sua": ds_sua, "ds_xoa": ds_xoa, "co_xoa": bool(ds_xoa),
    }
    return ctx


def output_name(cfg_section: dict, kind_label: str, start, end, default_pattern: str) -> str:
    vars_ = tu.date_vars(start, end, kind_label)
    return safe_format(cfg_section.get("name_pattern") or default_pattern, vars_)


def write_outputs(md: str, title: str, out_dir: str, base: str, formats, overwrite=True,
                  csv_rows=None) -> list:
    os.makedirs(out_dir, exist_ok=True)
    if not overwrite:
        n, cand = 1, base
        while any(os.path.exists(os.path.join(out_dir, f"{cand}.{f}")) for f in formats):
            n += 1
            cand = f"{base}_{n}"
        base = cand
    paths = []
    for fmt in formats:
        p = os.path.join(out_dir, f"{base}.{fmt}")
        if fmt == "md":
            with open(p, "w", encoding="utf-8") as f:
                f.write(md)
        elif fmt == "txt":
            with open(p, "w", encoding="utf-8-sig") as f:
                f.write(md_convert.to_text(md))
        elif fmt == "html":
            with open(p, "w", encoding="utf-8") as f:
                f.write(md_convert.to_html(md, title))
        elif fmt == "docx":
            md_convert.to_docx(md, p)
        elif fmt == "csv":
            if csv_rows is None:
                continue
            with open(p, "w", encoding="utf-8-sig", newline="") as f:  # mở thẳng bằng Excel
                wr = csv.writer(f)
                for row in csv_rows:
                    wr.writerow(row)
        else:
            continue
        paths.append(p)
    return paths


def build_report(cfg, db, kind="day", start=None, end=None, formats=None, progress=None):
    """Trả về dict: paths, markdown, context."""
    # kind != "range": start (nếu có) là ngày tham chiếu, vd. báo cáo "tuần" chứa ngày đó
    start, end = tu.period_range(kind, ref=None if kind == "range" else start, start=start, end=end)
    rcfg = cfg.get("report", {})
    ctx = build_context(cfg, db, kind, start, end, progress)
    tpl = read_template(rcfg.get("template", "mau_bao_cao.md"), "# {{tieu_de}}\n")
    md = render(tpl, ctx)
    label = KIND_FILE_LABEL.get(kind, "BaoCao")
    if kind == "range" and start == end:
        label = "Ngay"
    base = output_name(rcfg, label, start, end, "BaoCao_{kieu}_{nam}-W{tuan:02d}_{tu}_den_{den}")
    rows = [["STT", "Trạng thái", "Tên file", "Loại", "Dung lượng", "Thời gian", "Thứ", "Tuần",
             "Thư mục", "Tóm tắt", "Từ khóa"]]
    for it in ctx["ds_moi"] + ctx["ds_sua"]:
        rows.append([it["stt"], it["trang_thai"], it["ten_file"], it["loai_file"], it["kich_thuoc"],
                     it["thoi_gian"], it["thu"], it["tuan"], it["thu_muc"], it["tom_tat"], it["tu_khoa"]])
    for it in ctx["ds_xoa"]:
        rows.append(["", "Đã xóa", it["ten_file"], "", "", it["thoi_gian"], "", "", it["duong_dan"], "", ""])
    formats = formats or rcfg.get("formats", ["md", "html"])
    paths = write_outputs(md, ctx["tieu_de"], resolve(rcfg.get("output_dir", "reports")), base,
                          formats, rcfg.get("overwrite", True), rows)
    log.info("Đã tạo báo cáo %s: %s", ctx["ky_bao_cao"], ", ".join(paths))
    return {"paths": paths, "markdown": md, "context": ctx, "start": start, "end": end}
