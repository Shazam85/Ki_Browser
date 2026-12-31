"""Tạo báo cáo công việc theo ngày / tuần / tháng / giai đoạn tùy chọn."""
import csv
import json
import logging
import os
import re
from collections import Counter, OrderedDict
from datetime import datetime, timedelta

from . import md_convert, timeutil as tu
from .columns import COLUMNS, SECTIONS, active_columns, column_label, sections
from .config import template_path
from .extract import can_extract, extract_meta, extract_text, file_type_label
from .filetypes import IMAGE_EXT, allowed_extensions
from .hanhchinh import phan_loai_linh_vuc, phan_tich
from .imageinfo import describe
from .paths import resolve
from .pdf_writer import write_pdf
from .summarize import summarize
from .templating import render, safe_format
from .xlsx_writer import S_BOLD, S_TITLE, Workbook

log = logging.getLogger("kiiscan")
META_VERSION = 3  # tăng khi bổ sung trường siêu dữ liệu -> file cũ được phân tích lại
VB_KEYS = ("so_ky_hieu", "ngay_ban_hanh", "loai_van_ban", "co_quan", "trich_yeu", "do_mat", "do_khan",
           "linh_vuc", "ma_so_dn", "han_trong_vb", "so_tien")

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


def analyze(cfg, rec) -> dict:
    """Đọc nội dung + siêu dữ liệu của 1 file; ảnh thì mô tả (offline) hoặc nhờ Claude nhìn ảnh."""
    scfg = cfg.get("summary", {})
    path, ext = rec["path"], (rec.get("ext") or "").lower()
    meta = extract_meta(path)
    image = meta.pop("_image", None)
    err = meta.pop("_error", None)
    if ext in IMAGE_EXT:
        r = {"summary": describe(image or {}, ext), "keywords": "", "word_count": 0, "engine": "offline"}
        if scfg.get("engine") == "claude":
            try:
                from .ai_claude import claude_describe_image
                c = claude_describe_image(path, cfg)
                if c:
                    r = {**c, "summary": c["summary"] + " [" + r["summary"].rstrip(".") + "]",
                         "word_count": 0}
            except Exception as e:
                log.warning("Claude không mô tả được ảnh %s (%s) — dùng thông tin offline", path, e)
        lv = phan_loai_linh_vuc(rec["name"] + "\n" + (r.get("summary") or ""), cfg, 1)
        if lv:
            meta["linh_vuc"] = lv[0]
    else:
        text = extract_text(path, int(scfg.get("max_chars", 200000)))
        r = summarize(text, cfg, rec["name"])
        if not text.strip() and ext == ".pdf":
            r["summary"] = "(PDF dạng ảnh scan hoặc không có lớp chữ — cần OCR để đọc nội dung)"
        try:
            meta.update(phan_tich(text, rec["name"], cfg))
        except Exception as e:  # không để lỗi nhận diện làm hỏng báo cáo
            log.warning("Không nhận diện được văn bản %s: %s", path, e)
    if err and not r.get("summary"):
        r["engine"] = f"lỗi: {err}"
    meta["_v"] = META_VERSION
    r["meta"] = meta
    return r


def _meta_current(rec) -> bool:
    try:
        return json.loads(rec.get("meta") or "{}").get("_v") == META_VERSION
    except ValueError:
        return False


def ensure_summary(cfg, db, rec, progress=None):
    scfg = cfg.get("summary", {})
    if not scfg.get("enabled", True) or rec.get("deleted"):
        return rec
    if (rec.get("summary_mtime") == rec.get("mtime") and rec.get("summary") is not None
            and rec.get("meta") is not None and _meta_current(rec)):
        return rec
    ext = (rec.get("ext") or "").lower()
    if not (can_extract(ext) or ext in IMAGE_EXT) or \
            (rec.get("size") or 0) > scfg.get("max_file_mb", 30) * 1048576:
        return rec
    try:
        if progress:
            progress(f"Đang đọc & tóm tắt: {rec['name']}", None)
        r = analyze(cfg, rec)
    except Exception as e:  # file đang mở, hỏng, thiếu pypdf…
        log.warning("Không đọc được %s: %s", rec["path"], e)
        r = {"summary": "", "keywords": "", "word_count": 0, "engine": f"lỗi: {e}", "meta": {}}
    meta_json = json.dumps(r.get("meta") or {}, ensure_ascii=False)
    db.save_summary(rec["path"], r["summary"], r["keywords"], r["word_count"], rec["mtime"],
                    r["engine"], meta_json)
    rec.update(summary=r["summary"], keywords=r["keywords"], word_count=r["word_count"],
               summary_mtime=rec["mtime"], summary_engine=r["engine"], meta=meta_json)
    return rec


def in_scope(cfg, path) -> bool:
    """File có thuộc loại đang được quét (Word/Excel/PDF/ảnh…) không."""
    name = os.path.basename(path)
    if name.startswith(tuple(cfg.get("exclude_prefix", []))):
        return False
    allowed = allowed_extensions(cfg)
    ext = os.path.splitext(name)[1].lower()
    if ext in {e.lower() for e in cfg.get("exclude_ext", [])}:
        return False
    return not allowed or ext in allowed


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
        if not in_scope(cfg, r["path"]):
            continue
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
            if ev["path"] not in seen and in_scope(cfg, ev["path"]):
                seen.add(ev["path"])
                deleted.append({"path": ev["path"], "name": os.path.basename(ev["path"]),
                                "t": ev["time"], "status": "Đã xóa", "size": ev["size"]})
    created.sort(key=lambda r: r["t"])
    modified.sort(key=lambda r: r["t"])
    return created, modified, deleted


def _item(rec, stt, form_tpl):
    dt = datetime.fromtimestamp(rec["t"])
    try:
        meta = json.loads(rec.get("meta") or "{}")
    except ValueError:
        meta = {}
    engine = str(rec.get("summary_engine") or "")
    item = {
        "stt": stt, "ten_file": rec["name"], "duong_dan": rec["path"],
        "thu_muc": os.path.dirname(rec["path"]), "loai_file": file_type_label(rec.get("ext") or ""),
        "phan_mo_rong": rec.get("ext") or "", "trang_thai": rec["status"],
        "kich_thuoc": human_size(rec.get("size")), "kich_thuoc_byte": rec.get("size") or 0,
        "thoi_gian": tu.fmt_dt(dt), "t": rec["t"],
        "thu": tu.weekday_name(dt), "tuan": tu.week_info(dt)["week"],
        "ngay_tao": tu.fmt_dt(rec.get("ctime")), "ngay_sua": tu.fmt_dt(rec.get("mtime")),
        "tom_tat": rec.get("summary") or "", "tu_khoa": rec.get("keywords") or "",
        "so_tu": rec.get("word_count") or "", "so_lan_sua": rec.get("change_count") or 0,
        "so_trang": meta.get("so_trang", ""), "kich_thuoc_anh": meta.get("kich_thuoc_anh", ""),
        "ngay_chup": meta.get("ngay_chup", ""), "thiet_bi": meta.get("thiet_bi", ""),
        "tac_gia": meta.get("tac_gia", ""), "tieu_de_tl": meta.get("tieu_de_tl", ""),
        **{k: meta.get(k, "") for k in VB_KEYS},
        "ghi_chu": "" if not engine.startswith("lỗi") else "Không đọc được nội dung (" + engine[5:] + ")",
    }
    item["phieu"] = render(form_tpl, item).rstrip() + "\n"
    return item


def _md_cell(v) -> str:
    return re.sub(r"\s+", " ", str("" if v is None else v)).replace("|", "\\|").strip()


def md_table(header, rows) -> str:
    out = ["| " + " | ".join(_md_cell(h) for h in header) + " |",
           "|" + "---|" * len(header)]
    out += ["| " + " | ".join(_md_cell(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"]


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

    # bảng chi tiết: gộp mới + sửa, sắp xếp theo lựa chọn, đánh lại STT
    sort_key = rcfg.get("sort_by", "thoi_gian")
    tat_ca = [dict(x) for x in ds_moi + ds_sua]
    keyf = (lambda x: x["t"]) if sort_key == "thoi_gian" else (lambda x: str(x.get(sort_key, "")).lower())
    tat_ca.sort(key=keyf, reverse=bool(rcfg.get("sort_desc", False)))
    for i, x in enumerate(tat_ca, 1):
        x["stt"] = i
    cols = active_columns(rcfg)
    headers = [column_label(rcfg, c) for c in cols]
    table_rows = [[x.get(c, "") for c in cols] for x in tat_ca]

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
    lv_count = Counter()
    for x in tat_ca:
        for lv in (x.get("linh_vuc") or "").split(", "):
            if lv:
                lv_count[lv] += 1
    so_vb = [x for x in tat_ca if x.get("so_ky_hieu") or x.get("loai_van_ban")]
    so_vb.sort(key=lambda x: (tu.parse_date(x["ngay_ban_hanh"]) if x.get("ngay_ban_hanh") else datetime.min.date(),
                              x.get("so_ky_hieu", "")))
    mat_khan = [x for x in tat_ca if x.get("do_mat") or x.get("do_khan")]
    by_type = Counter(file_type_label(r.get("ext") or "") for r in active)
    by_dir = Counter(os.path.dirname(r["path"]) for r in active)
    w = tu.week_info(start)
    title = rcfg.get("title", "BÁO CÁO CÔNG VIỆC")
    sec = sections(rcfg)
    if not ds_xoa:
        sec["ds_xoa"] = False
    if not mat_khan:
        sec["vb_mat_khan"] = False
    vb_head = ["STT", "Số / ký hiệu", "Ngày", "Loại", "Cơ quan ban hành", "Trích yếu", "Độ mật/khẩn", "Lĩnh vực", "File"]
    vb_rows = [[i, x.get("so_ky_hieu", ""), x.get("ngay_ban_hanh", ""), x.get("loai_van_ban", ""),
                x.get("co_quan", ""), x.get("trich_yeu", ""),
                " ".join(v for v in (x.get("do_mat"), x.get("do_khan")) if v), x.get("linh_vuc", ""), x["ten_file"]]
               for i, x in enumerate(so_vb, 1)]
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
        "theo_linh_vuc": [{"linh_vuc": k, "so": v} for k, v in lv_count.most_common()],
        "so_vb": len(so_vb), "vb_head": vb_head, "vb_rows": vb_rows,
        "bang_so_van_ban": md_table(vb_head, vb_rows) if vb_rows else "Chưa nhận diện được văn bản hành chính nào trong kỳ.",
        "so_mat_khan": len(mat_khan),
        "bang_mat_khan": md_table(["Số / ký hiệu", "Trích yếu", "Độ mật", "Độ khẩn", "File"],
                                  [[x.get("so_ky_hieu", ""), x.get("trich_yeu", ""), x.get("do_mat", ""),
                                    x.get("do_khan", ""), x["ten_file"]] for x in mat_khan]),
        "ds_moi": ds_moi, "ds_sua": ds_sua, "ds_xoa": ds_xoa, "co_xoa": bool(ds_xoa),
        "ds_tat_ca": tat_ca,
        "cot_khoa": cols, "cot_tieu_de": headers, "bang_dong": table_rows,
        "bang_chi_tiet": md_table(headers, table_rows) if table_rows else "Không có file nào trong kỳ.",
    }
    n = 0
    for key in SECTIONS:
        ctx[f"hien_{key}"] = sec[key]
        if sec[key]:
            ctx[f"so_{key}"] = ROMAN[n] if n < len(ROMAN) else str(n + 1)
            n += 1
    return ctx


def output_name(cfg_section: dict, kind_label: str, start, end, default_pattern: str) -> str:
    vars_ = tu.date_vars(start, end, kind_label)
    return safe_format(cfg_section.get("name_pattern") or default_pattern, vars_)


def write_outputs(md: str, title: str, out_dir: str, base: str, formats, overwrite=True,
                  csv_rows=None, xlsx_maker=None, pdf_options=None, warnings=None) -> list:
    """Ghi báo cáo ra các định dạng. Định dạng nào không tạo được (vd thiếu bộ tạo PDF) thì bỏ qua,
    ghi lý do vào `warnings` — các định dạng còn lại vẫn được xuất."""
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
        try:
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
            elif fmt == "pdf":
                try:
                    how = write_pdf(md, p, title, pdf_options or {},
                                    docx_maker=lambda tmp: md_convert.to_docx(md, tmp))
                except RuntimeError as e:
                    log.warning("Bỏ qua PDF: %s", e)
                    if warnings is not None:
                        warnings.append(str(e))
                    continue
                log.info("PDF tạo bằng %s", how)
            elif fmt == "xlsx":
                if xlsx_maker is None:
                    continue
                xlsx_maker(p)
            elif fmt == "csv":
                if csv_rows is None:
                    continue
                with open(p, "w", encoding="utf-8-sig", newline="") as f:  # mở thẳng bằng Excel
                    csv.writer(f).writerows(csv_rows)
            else:
                continue
        except PermissionError:
            raise PermissionError(f"Không ghi được {p} — file đang mở trong Word/Excel? Hãy đóng file rồi thử lại.")
        paths.append(p)
    return paths


def _xlsx_widths(cols):
    return [min(70, max(6, COLUMNS[c][1] * 12)) for c in cols]


def report_workbook(ctx, rcfg):
    def make(path):
        wb = Workbook(rcfg.get("accent_color", "#1F3864"))
        sec = {k: ctx.get(f"hien_{k}") for k in SECTIONS}
        sh = wb.add_sheet("Tổng quan")
        sh.add_row([ctx["tieu_de"]], S_TITLE)
        for label, val in (("Kỳ báo cáo", ctx["ky_bao_cao"]),
                           ("Tuần", f"{ctx['tuan']}/{ctx['nam']} (Thứ Hai {ctx['tuan_tu']} – Chủ Nhật {ctx['tuan_den']})"),
                           ("Ngày lập", ctx["ngay_lap"]), ("Người lập", ctx["nguoi_lap"]),
                           ("Đơn vị", ctx["don_vi"])):
            if val:
                sh.add_row([label, val], S_BOLD)
        sh.add_row([])
        sh.add_table(["Chỉ tiêu", "Số lượng"],
                     [["File tạo mới", ctx["so_moi"]], ["File chỉnh sửa", ctx["so_sua"]],
                      ["File đã xóa", ctx["so_xoa"]], ["Tổng file có hoạt động", ctx["tong"]],
                      ["Tổng dung lượng file mới/sửa", ctx["tong_dung_luong"]]],
                     widths=[34, 60], autofilter=False, freeze=False)
        if sec.get("bang_chi_tiet", True):
            d = wb.add_sheet("Chi tiết")
            d.add_table(ctx["cot_tieu_de"], ctx["bang_dong"], widths=_xlsx_widths(ctx["cot_khoa"]))
        if sec.get("theo_ngay"):
            d = wb.add_sheet("Theo ngày")
            d.add_table(["Ngày", "Thứ", "Tuần", "Tạo mới", "Chỉnh sửa", "Đã xóa"],
                        [[x["ngay"], x["thu"], x["tuan"], x["moi"], x["sua"], x["xoa"]] for x in ctx["theo_ngay"]],
                        widths=[12, 11, 7, 10, 10, 10])
        if sec.get("theo_loai"):
            d = wb.add_sheet("Theo loại file")
            d.add_table(["Loại file", "Số file"], [[x["loai"], x["so"]] for x in ctx["theo_loai"]], widths=[20, 10])
        if sec.get("theo_thu_muc"):
            d = wb.add_sheet("Theo thư mục")
            d.add_table(["Thư mục", "Số file"], [[x["thu_muc"], x["so"]] for x in ctx["theo_thu_muc"]], widths=[80, 10])
        if sec.get("theo_linh_vuc") and ctx["theo_linh_vuc"]:
            d = wb.add_sheet("Theo lĩnh vực")
            d.add_table(["Lĩnh vực", "Số file"], [[x["linh_vuc"], x["so"]] for x in ctx["theo_linh_vuc"]], widths=[34, 10])
        if sec.get("so_van_ban") and ctx["vb_rows"]:
            d = wb.add_sheet("Sổ văn bản")
            d.add_table(ctx["vb_head"], ctx["vb_rows"], widths=[6, 18, 12, 14, 30, 60, 14, 26, 30])
        if ctx["ds_xoa"]:
            d = wb.add_sheet("Đã xóa")
            d.add_table(["Đường dẫn", "Phát hiện lúc"], [[x["duong_dan"], x["thoi_gian"]] for x in ctx["ds_xoa"]],
                        widths=[90, 18])
        wb.save(path)
    return make


def pdf_options(cfg, cols=None, headers=None):
    rcfg = cfg.get("report", {})
    orient = rcfg.get("pdf_orientation", "auto")
    if orient == "auto":
        weight = sum(COLUMNS[c][1] for c in cols or [])
        orient = "L" if cols and (len(cols) > 6 or weight > 12) else "P"
    else:
        orient = "L" if orient in ("landscape", "L", "ngang") else "P"
    opts = {"orientation": orient, "accent": rcfg.get("accent_color", "#1F3864"),
            "font": rcfg.get("pdf_font", ""), "font_size": rcfg.get("pdf_font_size", 10),
            "author": rcfg.get("author", "")}
    if cols:
        opts["col_weights"] = {"header": list(headers or []), "weights": [COLUMNS[c][1] for c in cols]}
    return opts


def build_report(cfg, db, kind="day", start=None, end=None, formats=None, progress=None):
    """Trả về dict: paths, markdown, context."""
    # kind != "range": start (nếu có) là ngày tham chiếu, vd. báo cáo "tuần" chứa ngày đó
    start, end = tu.period_range(kind, ref=None if kind == "range" else start, start=start, end=end)
    rcfg = cfg.get("report", {})
    ctx = build_context(cfg, db, kind, start, end, progress)
    tpl = read_template(rcfg.get("template", "mau_bao_cao.md"), "# {{tieu_de}}\n")
    md = render(tpl, ctx)
    md = re.sub(r"\n{3,}", "\n\n", md)
    label = KIND_FILE_LABEL.get(kind, "BaoCao")
    if kind == "range" and start == end:
        label = "Ngay"
    base = output_name(rcfg, label, start, end, "BaoCao_{kieu}_{nam}-W{tuan:02d}_{tu}_den_{den}")
    rows = [ctx["cot_tieu_de"]] + ctx["bang_dong"]
    for it in ctx["ds_xoa"]:
        r = {"trang_thai": "Đã xóa", "ten_file": it["ten_file"], "duong_dan": it["duong_dan"],
             "thoi_gian": it["thoi_gian"], "thu_muc": os.path.dirname(it["duong_dan"])}
        rows.append([r.get(c, "") for c in ctx["cot_khoa"]])
    formats = formats or rcfg.get("formats", ["xlsx", "docx", "pdf"])
    warns = []
    paths = write_outputs(md, ctx["tieu_de"], resolve(rcfg.get("output_dir", "reports")), base,
                          formats, rcfg.get("overwrite", True), rows,
                          xlsx_maker=report_workbook(ctx, rcfg),
                          pdf_options=pdf_options(cfg, ctx["cot_khoa"], ctx["cot_tieu_de"]),
                          warnings=warns)
    log.info("Đã tạo báo cáo %s: %s", ctx["ky_bao_cao"], ", ".join(paths))
    return {"paths": paths, "markdown": md, "context": ctx, "start": start, "end": end,
            "warnings": warns}
