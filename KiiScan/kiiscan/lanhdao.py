"""Báo cáo cho lãnh đạo: tình hình, kết quả giải quyết hồ sơ / thủ tục hành chính và hoạt động văn bản.

Bố cục số liệu theo cách báo cáo kết quả giải quyết TTHC thường dùng: số hồ sơ nhận giải quyết
(kỳ trước chuyển qua, mới tiếp nhận, trong đó trực tuyến), đã giải quyết (trước hạn, đúng hạn, quá hạn),
đang giải quyết (trong hạn, quá hạn), tỷ lệ đúng hạn; kèm theo lĩnh vực, theo cán bộ, danh sách cảnh báo.
"""
import json
import logging
import re
from collections import OrderedDict
from datetime import date, datetime

from . import timeutil as tu
from .hoso import DONE, FIELDS, HoSoStore, d, vn
from .paths import resolve
from .report import collect, md_table, output_name, pdf_options, write_outputs
from .xlsx_writer import S_BOLD, S_TITLE, Workbook

log = logging.getLogger("kiiscan")

COLS_KQ = ["Tổng số nhận", "Kỳ trước chuyển qua", "Mới tiếp nhận", "Trong đó trực tuyến",
           "Đã giải quyết", "Trước hạn", "Đúng hạn", "Quá hạn",
           "Đang giải quyết", "Còn trong hạn", "Đã quá hạn", "Tỷ lệ đúng hạn"]


def _blank():
    return OrderedDict((k, 0) for k in ("tong", "ky_truoc", "moi", "truc_tuyen", "da_gq", "truoc_han",
                                        "dung_han", "qua_han", "dang_gq", "trong_han", "dang_qua_han"))


def _rate(c):
    return f"{(c['truoc_han'] + c['dung_han']) * 100 / c['da_gq']:.1f}%" if c["da_gq"] else "—"


def thong_ke(store: HoSoStore, start: date, end: date, ref: date | None = None):
    """Phân loại từng hồ sơ trong kỳ; trả về (tổng, theo lĩnh vực, theo cán bộ, danh sách đã giải quyết)."""
    ref = min(ref or date.today(), end)
    total, by_lv, by_cb = _blank(), OrderedDict(), OrderedDict()
    resolved = []
    for r in store.all():
        nhan = d(r.get("ngay_nhan"))
        if not nhan or nhan > end:
            continue
        xong = d(r.get("ngay_hoan_thanh")) if r.get("trang_thai") in DONE else None
        if xong and xong < start:
            continue  # đã xong trước kỳ
        c = _blank()
        c["tong"] = 1
        if nhan < start:
            c["ky_truoc"] = 1
        else:
            c["moi"] = 1
            if (r.get("kenh") or "").lower().startswith("trực tuyến"):
                c["truc_tuyen"] = 1
        if xong and xong <= end:
            c["da_gq"] = 1
            code = store.tinh_trang(r, end)[0]
            c[{"truoc_han": "truoc_han", "dung_han": "dung_han"}.get(code, "qua_han")] = 1
            resolved.append(r)
        else:
            c["dang_gq"] = 1
            han = d(r.get("han_xl"))
            if han and han < ref and r.get("trang_thai") != "Chờ bổ sung":
                c["dang_qua_han"] = 1
            else:
                c["trong_han"] = 1
        for bucket, key in ((by_lv, r.get("linh_vuc") or "(Chưa phân loại)"), (by_cb, r.get("can_bo") or "(Chưa giao)")):
            b = bucket.setdefault(key, _blank())
            for k, v in c.items():
                b[k] += v
        for k, v in c.items():
            total[k] += v
    return total, by_lv, by_cb, resolved


def _row(name, c):
    return [name] + [c[k] for k in c] + [_rate(c)]


def build_context(cfg, db, kind="month", start=None, end=None):
    start, end = tu.period_range(kind, ref=None if kind == "range" else start, start=start, end=end)
    store = HoSoStore(db, cfg)
    ref = min(date.today(), end)
    total, by_lv, by_cb, resolved = thong_ke(store, start, end)
    cb = store.canh_bao(ref)
    created, modified, _deleted = collect(cfg, db, start, end)
    van_ban, mat_khan, lv_vb = [], [], {}
    for rec in created + modified:
        try:
            meta = json.loads(rec.get("meta") or "{}")
        except ValueError:
            meta = {}
        if meta.get("so_ky_hieu") or meta.get("loai_van_ban"):
            van_ban.append((rec, meta))
        if meta.get("do_mat") or meta.get("do_khan"):
            mat_khan.append((rec, meta))
        for lv in (meta.get("linh_vuc") or "").split(", "):
            if lv:
                lv_vb[lv] = lv_vb.get(lv, 0) + 1
    rcfg = cfg.get("report", {})
    ctx = {
        "tieu_de": cfg.get("hoso", {}).get("tieu_de_bao_cao", "BÁO CÁO TÌNH HÌNH, KẾT QUẢ GIẢI QUYẾT HỒ SƠ"),
        "ky_bao_cao": tu.period_label(kind, start, end), "tu": tu.fmt_date(start), "den": tu.fmt_date(end),
        "tuan": tu.week_info(start)["week"], "nam": tu.week_info(start)["year"],
        "ngay_lap": tu.vn_full(datetime.now()) + datetime.now().strftime(", %H:%M"),
        "don_vi": rcfg.get("department", ""), "nguoi_lap": rcfg.get("author", ""),
        "tong": total, "ty_le": _rate(total), "by_lv": by_lv, "by_cb": by_cb, "da_cap": [
            r for r in resolved if r.get("trang_thai") == "Đã cấp phép"],
        "canh_bao": cb, "so_moi_file": len(created), "so_sua_file": len(modified),
        "van_ban": van_ban, "mat_khan": mat_khan, "lv_vb": sorted(lv_vb.items(), key=lambda x: -x[1]),
        "start": start, "end": end, "ref": ref, "store": store,
    }
    return ctx


def _hs_line(r, store, ref, extra=None):
    return [r.get("ma_ho_so"), r.get("doanh_nghiep"), r.get("thu_tuc"), r.get("can_bo"), vn(r.get("ngay_nhan")),
            vn(r.get("han_xl")), extra if extra is not None else store.tinh_trang(r, ref)[1]]


HS_HEAD = ["Mã hồ sơ", "Tổ chức / DN", "Thủ tục", "Cán bộ", "Ngày nhận", "Hạn xử lý", "Tình trạng"]


def to_markdown(ctx) -> str:
    t, store, ref = ctx["tong"], ctx["store"], ctx["ref"]
    cb = ctx["canh_bao"]
    out = [f"# {ctx['tieu_de']}", ""]
    if ctx["don_vi"]:
        out.append(f"**Đơn vị:** {ctx['don_vi']}  ")
    out += [f"**Kỳ báo cáo:** {ctx['ky_bao_cao']}  ",
            f"**Ngày lập:** {ctx['ngay_lap']}", ""]
    out += ["## I. Số liệu chính", "",
            md_table(["Chỉ tiêu", "Số lượng"], [
                ["Tổng số hồ sơ nhận giải quyết", t["tong"]],
                ["— Kỳ trước chuyển qua", t["ky_truoc"]],
                ["— Mới tiếp nhận trong kỳ", t["moi"]],
                ["— — trong đó nộp trực tuyến", t["truc_tuyen"]],
                ["Đã giải quyết", t["da_gq"]],
                ["— Trước hạn", t["truoc_han"]], ["— Đúng hạn", t["dung_han"]], ["— Quá hạn", t["qua_han"]],
                ["Đang giải quyết", t["dang_gq"]],
                ["— Còn trong hạn", t["trong_han"]], ["— Đã quá hạn", t["dang_qua_han"]],
                ["**Tỷ lệ giải quyết đúng hạn**", f"**{ctx['ty_le']}**"],
                ["Giấy phép / GCN đã cấp trong kỳ", len(ctx["da_cap"])],
            ]), ""]
    out += ["## II. Kết quả theo lĩnh vực", "",
            md_table(["Lĩnh vực"] + COLS_KQ, [_row(k, v) for k, v in ctx["by_lv"].items()] + [_row("**Tổng cộng**", t)])
            if ctx["by_lv"] else "Không có hồ sơ trong kỳ.", ""]
    out += ["## III. Kết quả theo cán bộ thụ lý", "",
            md_table(["Cán bộ"] + COLS_KQ, [_row(k, v) for k, v in ctx["by_cb"].items()])
            if ctx["by_cb"] else "Không có hồ sơ trong kỳ.", ""]
    out += [f"## IV. Cảnh báo cần chỉ đạo (tính đến {vn(ref.isoformat())})", ""]
    for title, key in (("Hồ sơ đã quá hạn", "qua_han"), ("Hồ sơ đến hạn hôm nay", "den_han_hom_nay"),
                       ("Hồ sơ sắp đến hạn", "sap_han"), ("Hồ sơ đang chờ doanh nghiệp bổ sung", "cho_bo_sung")):
        rows = cb[key]
        out.append(f"### {title} ({len(rows)})")
        out.append("")
        out.append(md_table(HS_HEAD, [_hs_line(r, store, ref) for r in rows]) if rows else "Không có.")
        out.append("")
    gp = cb["gp_sap_het_han"]
    out.append(f"### Giấy phép sắp hết hiệu lực / đã hết hiệu lực ({len(gp)})")
    out.append("")
    out.append(md_table(["Mã hồ sơ", "Tổ chức / DN", "Số giấy phép", "Hiệu lực đến", "Còn lại"],
                        [[r["ma_ho_so"], r["doanh_nghiep"], r["so_giay_phep"], vn(r["han_giay_phep"]),
                          f"{r['_con']} ngày" if r["_con"] >= 0 else f"Đã hết hạn {-r['_con']} ngày"] for r in gp])
               if gp else "Không có.")
    out.append("")
    if ctx["da_cap"]:
        out += [f"## V. Giấy phép / GCN đã cấp trong kỳ ({len(ctx['da_cap'])})", "",
                md_table(["Mã hồ sơ", "Tổ chức / DN", "Thủ tục", "Số giấy phép", "Ngày cấp", "Hiệu lực đến"],
                         [[r["ma_ho_so"], r["doanh_nghiep"], r["thu_tuc"], r["so_giay_phep"], vn(r["ngay_cap"]),
                           vn(r["han_giay_phep"])] for r in ctx["da_cap"]]), ""]
    out += ["## VI. Văn bản, tài liệu trong kỳ", "",
            f"- File tạo mới: **{ctx['so_moi_file']}**, chỉnh sửa: **{ctx['so_sua_file']}**; "
            f"nhận diện được **{len(ctx['van_ban'])}** văn bản hành chính (có số / ký hiệu).", ""]
    if ctx["lv_vb"]:
        out += [md_table(["Lĩnh vực", "Số văn bản / tài liệu"], ctx["lv_vb"]), ""]
    if ctx["mat_khan"]:
        out += [f"**Văn bản MẬT / KHẨN cần lưu ý ({len(ctx['mat_khan'])}):**", "",
                md_table(["Số / ký hiệu", "Trích yếu", "Độ mật", "Độ khẩn", "File"],
                         [[m.get("so_ky_hieu", ""), m.get("trich_yeu", ""), m.get("do_mat", ""), m.get("do_khan", ""),
                           rec["name"]] for rec, m in ctx["mat_khan"]]), ""]
    if ctx["van_ban"]:
        out += ["**Sổ văn bản nhận diện tự động:**", "",
                md_table(["Số / ký hiệu", "Ngày", "Loại", "Cơ quan ban hành", "Trích yếu", "Lĩnh vực"],
                         [[m.get("so_ky_hieu", ""), m.get("ngay_ban_hanh", ""), m.get("loai_van_ban", ""),
                           m.get("co_quan", ""), m.get("trich_yeu", ""), m.get("linh_vuc", "")]
                          for rec, m in ctx["van_ban"][:200]]), ""]
    out += ["## VII. Đề xuất, kiến nghị", "", "- …", "",
            "*Báo cáo được tạo tự động bởi KiiScan.*"]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


def workbook(ctx, cfg):
    def make(path):
        store, ref, t = ctx["store"], ctx["ref"], ctx["tong"]
        wb = Workbook(cfg.get("report", {}).get("accent_color", "#1F3864"))
        sh = wb.add_sheet("Tổng hợp")
        sh.add_row([ctx["tieu_de"]], S_TITLE)
        for k, v in (("Kỳ báo cáo", f"{ctx['ky_bao_cao']} ({ctx['tu']} – {ctx['den']})"),
                     ("Đơn vị", ctx["don_vi"]), ("Ngày lập", ctx["ngay_lap"])):
            if v:
                sh.add_row([k, v], S_BOLD)
        sh.add_row([])
        sh.add_table(["Phạm vi"] + COLS_KQ, [_row("Toàn đơn vị", t)],
                     widths=[22] + [12] * len(COLS_KQ), autofilter=False, freeze=False)
        sh2 = wb.add_sheet("Theo lĩnh vực")
        sh2.add_table(["Lĩnh vực"] + COLS_KQ, [_row(k, v) for k, v in ctx["by_lv"].items()] + [_row("Tổng cộng", t)],
                      widths=[34] + [12] * len(COLS_KQ))
        sh3 = wb.add_sheet("Theo cán bộ")
        sh3.add_table(["Cán bộ"] + COLS_KQ, [_row(k, v) for k, v in ctx["by_cb"].items()],
                      widths=[26] + [12] * len(COLS_KQ))
        cbk = ctx["canh_bao"]
        warn = [_hs_line(r, store, ref) for key in ("qua_han", "den_han_hom_nay", "sap_han", "cho_bo_sung")
                for r in cbk[key]]
        sh4 = wb.add_sheet("Cảnh báo")
        sh4.add_table(HS_HEAD, warn, widths=[18, 34, 40, 18, 12, 12, 26])
        gp = cbk["gp_sap_het_han"]
        sh5 = wb.add_sheet("GP sắp hết hạn")
        sh5.add_table(["Mã hồ sơ", "Tổ chức / DN", "Số giấy phép", "Hiệu lực đến", "Còn (ngày)"],
                      [[r["ma_ho_so"], r["doanh_nghiep"], r["so_giay_phep"], vn(r["han_giay_phep"]), r["_con"]]
                       for r in gp], widths=[18, 34, 20, 14, 12])
        header, rows = store.export_rows(ref=ref)
        sh6 = wb.add_sheet("Danh sách hồ sơ")
        sh6.add_table(header, rows, widths=[6] + [min(40, int(FIELDS[k][1] * 12)) for k in FIELDS if k != "thu_muc"] + [24])
        if ctx["van_ban"]:
            sh7 = wb.add_sheet("Sổ văn bản")
            sh7.add_table(["STT", "Số / ký hiệu", "Ngày ban hành", "Loại", "Cơ quan ban hành", "Trích yếu", "Độ mật",
                           "Độ khẩn", "Lĩnh vực", "Mã số DN", "File", "Đường dẫn"],
                          [[i, m.get("so_ky_hieu", ""), m.get("ngay_ban_hanh", ""), m.get("loai_van_ban", ""),
                            m.get("co_quan", ""), m.get("trich_yeu", ""), m.get("do_mat", ""), m.get("do_khan", ""),
                            m.get("linh_vuc", ""), m.get("ma_so_dn", ""), rec["name"], rec["path"]]
                           for i, (rec, m) in enumerate(ctx["van_ban"], 1)],
                          widths=[6, 18, 13, 14, 30, 50, 9, 10, 26, 14, 30, 50])
        wb.save(path)
    return make


def build(cfg, db, kind="month", start=None, end=None, formats=None):
    ctx = build_context(cfg, db, kind, start, end)
    md = to_markdown(ctx)
    hcfg = cfg.get("hoso", {})
    base = output_name(hcfg, {"day": "Ngay", "week": "Tuan", "last_week": "Tuan", "month": "Thang",
                              "last_month": "Thang"}.get(kind, "GiaiDoan"), ctx["start"], ctx["end"],
                       "BaoCaoLanhDao_{kieu}_{nam}-W{tuan:02d}_{tu}_den_{den}")
    formats = formats or hcfg.get("formats") or ["xlsx", "docx", "pdf"]
    opts = pdf_options(cfg)
    opts["orientation"] = "L"
    warns = []
    paths = write_outputs(md, ctx["tieu_de"], resolve(hcfg.get("output_dir", "reports")), base,
                          [f for f in formats if f != "csv"], True, xlsx_maker=workbook(ctx, cfg),
                          pdf_options=opts, warnings=warns)
    log.info("Đã lập báo cáo lãnh đạo %s: %s", ctx["ky_bao_cao"], ", ".join(paths))
    return {"paths": paths, "markdown": md, "context": ctx, "warnings": warns}


def export_list(cfg, db, rows=None, formats=("xlsx",), name=None):
    store = HoSoStore(db, cfg)
    header, data = store.export_rows(rows)
    md = f"# DANH SÁCH HỒ SƠ\n\nNgày xuất: {tu.vn_full(datetime.now())}\n\n" + md_table(header, data) + "\n"

    def make(path):
        wb = Workbook(cfg.get("report", {}).get("accent_color", "#1F3864"))
        wb.add_sheet("Hồ sơ").add_table(header, data, widths=[6] + [min(40, int(FIELDS[k][1] * 12))
                                                                    for k in FIELDS if k != "thu_muc"] + [24])
        wb.save(path)
    opts = pdf_options(cfg)
    opts["orientation"] = "L"
    opts["font_size"] = 7
    base = name or "DanhSachHoSo_" + datetime.now().strftime("%Y%m%d_%H%M")
    return write_outputs(md, "Danh sách hồ sơ", resolve(cfg.get("hoso", {}).get("output_dir", "reports")), base,
                         list(formats), True, xlsx_maker=make, pdf_options=opts)
