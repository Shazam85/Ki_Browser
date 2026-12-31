"""Giao diện: tab Tổng quan lãnh đạo + tab Hồ sơ cấp phép (dùng chung App trong gui.py)."""
import logging
import os
import tkinter as tk
from datetime import date, datetime
from tkinter import filedialog, messagebox, ttk

from . import APP_NAME
from . import timeutil as tu
from .hoso import DONE, FIELDS, KENH, THU_TUC_MAU, TRANG_THAI, UU_TIEN, HoSoStore, to_iso, vn
from .paths import resolve
from .theme import _recolor as recolor_tree
from .theme import status_colors

log = logging.getLogger("kiiscan")

TAG_OF = {"qua_han": "bad", "tre_han": "bad", "het_han_hom_nay": "warn", "sap_han": "warn",
          "tam_dung": "muted", "truoc_han": "good", "dung_han": "good"}
REPORT_PERIODS = [("week", "Tuần này"), ("last_week", "Tuần trước"), ("month", "Tháng này"),
                  ("last_month", "Tháng trước"), ("year", "Từ đầu năm đến nay")]


def _tags(tree, app):
    sc = status_colors(app.colors)
    tree.tag_configure("bad", foreground=sc["bad"])
    tree.tag_configure("warn", foreground=sc["warn"])
    tree.tag_configure("good", foreground=sc["good"])
    tree.tag_configure("muted", foreground=app.colors["muted"])


def _tree(parent, cols, widths, height=10):
    fr = ttk.Frame(parent)
    tree = ttk.Treeview(fr, columns=cols, show="headings", height=height)
    for c, w in zip(cols, widths):
        tree.heading(c, text=c)
        tree.column(c, width=w, anchor="w", stretch=True)
    sb = ttk.Scrollbar(fr, orient="vertical", command=tree.yview)
    sbx = ttk.Scrollbar(fr, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=sb.set, xscrollcommand=sbx.set)
    tree.grid(row=0, column=0, sticky="nsew")
    sb.grid(row=0, column=1, sticky="ns")
    sbx.grid(row=1, column=0, sticky="ew")
    fr.rowconfigure(0, weight=1)
    fr.columnconfigure(0, weight=1)
    return fr, tree


# ====================================================================== TỔNG QUAN
class DashboardTab:
    TILES = [("dang_gq", "Hồ sơ đang giải quyết", "TileNum"), ("qua_han", "Hồ sơ QUÁ HẠN", "TileBad"),
             ("sap_han", "Đến hạn hôm nay / sắp đến hạn", "TileWarn"), ("cho_bo_sung", "Chờ doanh nghiệp bổ sung", "TileNum"),
             ("da_gq", "Đã giải quyết (tháng này)", "TileGood"), ("ty_le", "Tỷ lệ đúng hạn (tháng này)", "TileGood"),
             ("gp", "Giấy phép sắp / đã hết hiệu lực", "TileWarn"), ("files", "File mới / sửa hôm nay", "TileNum")]

    def __init__(self, app, parent):
        self.app = app
        top = ttk.Frame(parent)
        top.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(top, text="TỔNG QUAN ĐIỀU HÀNH", style="Accent.TLabel").pack(side="left")
        self.v_upd = tk.StringVar()
        ttk.Button(top, text="⟳ Làm mới", command=self.refresh).pack(side="left", padx=8)
        ttk.Label(top, textvariable=self.v_upd, style="Hint.TLabel").pack(side="left", padx=4)
        ttk.Button(top, text="Mở thư mục báo cáo",
                   command=lambda: app.open_dir(resolve(app.cfg.get("hoso", {}).get("output_dir", "reports")))
                   ).pack(side="right")
        ttk.Button(top, text="💾 Sao lưu dữ liệu", command=self.do_backup).pack(side="right", padx=4)
        ttk.Button(top, text="📊 LẬP BÁO CÁO LÃNH ĐẠO", style="Accent.TButton",
                   command=self.do_report).pack(side="right", padx=4)
        self.v_period = tk.StringVar(value="Tháng này")
        ttk.Combobox(top, textvariable=self.v_period, values=[x[1] for x in REPORT_PERIODS], width=18,
                     state="readonly").pack(side="right")
        ttk.Label(top, text="Kỳ:").pack(side="right", padx=(8, 2))

        grid = ttk.Frame(parent)
        grid.pack(fill="x", padx=8, pady=4)
        self.tile_vars = {}
        for i, (key, cap, style) in enumerate(self.TILES):
            f = ttk.Frame(grid, style="Tile.TFrame", padding=(12, 6))
            f.grid(row=i // 4, column=i % 4, sticky="nsew", padx=4, pady=4)
            grid.columnconfigure(i % 4, weight=1)
            v = tk.StringVar(value="–")
            self.tile_vars[key] = v
            ttk.Label(f, textvariable=v, style=f"{style}.TLabel").pack(anchor="w")
            ttk.Label(f, text=cap, style="TileCap.TLabel").pack(anchor="w")
            if key in ("qua_han", "sap_han", "cho_bo_sung", "dang_gq"):
                for w in (f, *f.winfo_children()):
                    w.bind("<Button-1>", lambda e, k=key: app.hoso_tab.show_filter(k))

        pw = ttk.PanedWindow(parent, orient="horizontal")
        pw.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        left = ttk.LabelFrame(pw, text="Việc cần chỉ đạo (nháy đúp để mở hồ sơ)", padding=4)
        right = ttk.LabelFrame(pw, text="Kết quả theo lĩnh vực — tháng này", padding=4)
        pw.add(left, weight=3)
        pw.add(right, weight=2)
        fr, self.todo = _tree(left, ("Mức", "Mã hồ sơ", "Tổ chức / DN", "Thủ tục", "Cán bộ", "Hạn", "Tình trạng"),
                              (78, 122, 140, 170, 95, 78, 150))
        fr.pack(fill="both", expand=True)
        self.todo.bind("<Double-1>", self._open_todo)
        fr2, self.lv = _tree(right, ("Lĩnh vực", "Nhận", "Đã GQ", "Đúng hạn", "Đang GQ", "Quá hạn"),
                             (200, 55, 60, 75, 65, 60))
        fr2.pack(fill="both", expand=True)
        self.refresh()
        self._auto()

    def _auto(self):
        self.app.after(5 * 60 * 1000, lambda: (self.refresh(), self._auto()))

    def refresh(self):
        app = self.app
        try:
            from .lanhdao import _rate, thong_ke
            from .report import collect
            store = HoSoStore(app.db, app.cfg)
            today = date.today()
            cb = store.canh_bao(today)
            m_start, m_end = tu.period_range("month", ref=today)
            total, by_lv, _cb, _res = thong_ke(store, m_start, m_end)
            dang = len(app.db.query("SELECT id FROM hoso WHERE trang_thai NOT IN (%s)" % ",".join("?" * len(DONE)),
                                    tuple(DONE)))
            created, modified, _ = collect(app.cfg, app.db, today, today)
        except Exception as e:
            log.exception("Không làm mới được Tổng quan")
            self.v_upd.set(f"Lỗi: {e}")
            return
        tv = self.tile_vars
        tv["dang_gq"].set(dang)
        tv["qua_han"].set(len(cb["qua_han"]))
        tv["sap_han"].set(f"{len(cb['den_han_hom_nay'])} / {len(cb['sap_han'])}")
        tv["cho_bo_sung"].set(len(cb["cho_bo_sung"]))
        tv["da_gq"].set(total["da_gq"])
        tv["ty_le"].set(_rate(total))
        tv["gp"].set(len(cb["gp_sap_het_han"]))
        tv["files"].set(f"{len(created)} / {len(modified)}")
        _tags(self.todo, app)
        self.todo.delete(*self.todo.get_children())
        for key, lvl, tag in (("qua_han", "QUÁ HẠN", "bad"), ("den_han_hom_nay", "Hôm nay", "warn"),
                              ("sap_han", "Sắp đến hạn", "warn"), ("cho_bo_sung", "Chờ bổ sung", "muted")):
            for r in cb[key]:
                self.todo.insert("", "end", iid=f"h{r['id']}", tags=(tag,), values=(
                    lvl, r["ma_ho_so"], r["doanh_nghiep"] or "", r["thu_tuc"] or "", r["can_bo"] or "",
                    vn(r["han_xl"]), r["_tinh_trang"]))
        for r in cb["gp_sap_het_han"]:
            con = r["_con"]
            self.todo.insert("", "end", iid=f"g{r['id']}", tags=("bad" if con < 0 else "warn",), values=(
                "Giấy phép", r["ma_ho_so"], r["doanh_nghiep"] or "", f"GP số {r['so_giay_phep'] or '?'}",
                r["can_bo"] or "", vn(r["han_giay_phep"]),
                f"Hết hiệu lực {-con} ngày" if con < 0 else f"Còn {con} ngày hiệu lực"))
        self.lv.delete(*self.lv.get_children())
        for name, c in by_lv.items():
            self.lv.insert("", "end", values=(name, c["tong"], c["da_gq"], _rate(c), c["dang_gq"], c["dang_qua_han"]))
        if by_lv:
            self.lv.insert("", "end", values=("TỔNG CỘNG", total["tong"], total["da_gq"], _rate(total),
                                              total["dang_gq"], total["dang_qua_han"]))
        self.v_upd.set("cập nhật lúc " + datetime.now().strftime("%H:%M"))
        n_bad = len(cb["qua_han"])
        app.alert.set(f"⚠ {n_bad} hồ sơ quá hạn" if n_bad else "")

    def _open_todo(self, _e=None):
        sel = self.todo.selection()
        if sel:
            self.app.nb.select(self.app.tab_hoso)
            self.app.hoso_tab.edit(int(sel[0][1:]))

    def do_report(self):
        app = self.app
        kind = dict((v, k) for k, v in REPORT_PERIODS).get(self.v_period.get(), "month")
        start = end = None
        if kind == "year":
            kind, start, end = "range", date(date.today().year, 1, 1), date.today()

        def work():
            from .lanhdao import build
            return build(app.cfg, app.db, kind, start, end)

        def done(r):
            app.last_paths = r["paths"]
            t = r["context"]["tong"]
            app.status.set(f"Đã lập báo cáo lãnh đạo {r['context']['ky_bao_cao']}: {t['tong']} hồ sơ, "
                           f"đúng hạn {r['context']['ty_le']} → "
                           + ", ".join(os.path.basename(p) for p in r["paths"]))
            if r.get("warnings"):
                messagebox.showwarning(APP_NAME, "Báo cáo đã lập, nhưng:\n\n" + "\n".join(r["warnings"]))
            for ext in (".xlsx", ".pdf", ".docx"):
                p = next((x for x in r["paths"] if x.endswith(ext)), None)
                if p and app.cfg.get("hoso", {}).get("mo_sau_khi_lap", True) and not getattr(app, "testing", False):
                    app.open_file(p)
                    break
        app.run_bg(work, done, "Đang lập báo cáo lãnh đạo…")

    def do_backup(self):
        app = self.app

        def work():
            from .backup import make_backup
            return make_backup(app.cfg)
        app.run_bg(work, lambda p: app.status.set(f"Đã sao lưu dữ liệu: {p}"), "Đang sao lưu…")


# ====================================================================== HỒ SƠ
FILTERS = [("all", "Tất cả"), ("dang_gq", "Đang giải quyết"), ("qua_han", "Quá hạn"),
           ("sap_han", "Đến hạn hôm nay / sắp đến hạn"), ("cho_bo_sung", "Chờ bổ sung"),
           ("done", "Đã giải quyết"), ("gp", "Giấy phép sắp hết hiệu lực")]
LIST_COLS = ("Mã hồ sơ", "Tổ chức / DN", "Lĩnh vực", "Thủ tục", "Ngày nhận", "Hạn xử lý", "Trạng thái",
             "Tình trạng hạn", "Cán bộ", "Số GP")


class HoSoTab:
    def __init__(self, app, parent):
        self.app = app
        bar = ttk.Frame(parent)
        bar.pack(fill="x", padx=8, pady=(8, 2))
        ttk.Button(bar, text="+ TIẾP NHẬN HỒ SƠ", style="Accent.TButton", command=self.add).pack(side="left")
        ttk.Button(bar, text="Sửa", command=self.edit).pack(side="left", padx=(6, 2))
        self.mb = ttk.Menubutton(bar, text="Chuyển trạng thái ▾")
        menu = tk.Menu(self.mb, tearoff=False)
        for st in TRANG_THAI:
            menu.add_command(label=st, command=lambda s=st: self.set_status(s))
        self.mb["menu"] = menu
        self.mb.pack(side="left", padx=2)
        ttk.Button(bar, text="Xóa", command=self.delete).pack(side="left", padx=2)
        ttk.Button(bar, text="Lịch sử", command=self.show_history).pack(side="left", padx=2)
        ttk.Button(bar, text="Mở thư mục HS", command=self.open_folder).pack(side="left", padx=2)
        ttk.Button(bar, text="⚙ Danh mục & ngày nghỉ…", command=self.open_settings).pack(side="right")
        ttk.Button(bar, text="Xuất danh sách…", command=self.export).pack(side="right", padx=4)
        ttk.Button(bar, text="Nhập Excel/CSV…", command=self.do_import).pack(side="right")

        flt = ttk.Frame(parent)
        flt.pack(fill="x", padx=8, pady=4)
        ttk.Label(flt, text="Lọc:").pack(side="left")
        self.v_filter = tk.StringVar(value=FILTERS[0][1])
        ttk.Combobox(flt, textvariable=self.v_filter, values=[f[1] for f in FILTERS], width=28,
                     state="readonly").pack(side="left", padx=4)
        ttk.Label(flt, text="Lĩnh vực:").pack(side="left", padx=(8, 0))
        self.v_lv = tk.StringVar(value="Tất cả")
        self.cb_lv = ttk.Combobox(flt, textvariable=self.v_lv, width=26, state="readonly")
        self.cb_lv.pack(side="left", padx=4)
        ttk.Label(flt, text="Cán bộ:").pack(side="left", padx=(8, 0))
        self.v_cb = tk.StringVar(value="Tất cả")
        self.cb_cb = ttk.Combobox(flt, textvariable=self.v_cb, width=18, state="readonly")
        self.cb_cb.pack(side="left", padx=4)
        ttk.Label(flt, text="Tìm:").pack(side="left", padx=(8, 0))
        self.v_q = tk.StringVar()
        ent = ttk.Entry(flt, textvariable=self.v_q, width=24)
        ent.pack(side="left", padx=4, fill="x", expand=True)
        for v in (self.v_filter, self.v_lv, self.v_cb):
            v.trace_add("write", lambda *a: self.refresh())
        ent.bind("<KeyRelease>", lambda e: self.refresh())

        fr, self.tree = _tree(parent, LIST_COLS, (130, 200, 130, 230, 85, 85, 110, 170, 110, 100), height=18)
        fr.pack(fill="both", expand=True, padx=8, pady=4)
        self.tree.bind("<Double-1>", lambda e: self.edit())
        self.v_sum = tk.StringVar()
        ttk.Label(parent, textvariable=self.v_sum, style="Hint.TLabel").pack(anchor="w", padx=10, pady=(0, 6))
        self.refresh()

    @property
    def store(self):
        return HoSoStore(self.app.db, self.app.cfg)

    def show_filter(self, key):
        label = dict(FILTERS).get(key)
        if label:
            self.app.nb.select(self.app.tab_hoso)
            self.v_lv.set("Tất cả")
            self.v_cb.set("Tất cả")
            self.v_q.set("")
            self.v_filter.set(label)

    def _matches(self, r, code, fkey, today, store):
        if fkey == "dang_gq" and r["trang_thai"] in DONE:
            return False
        if fkey == "qua_han" and code != "qua_han":
            return False
        if fkey == "sap_han" and code not in ("sap_han", "het_han_hom_nay"):
            return False
        if fkey == "cho_bo_sung" and r["trang_thai"] != "Chờ bổ sung":
            return False
        if fkey == "done" and r["trang_thai"] not in DONE:
            return False
        if fkey == "gp":
            if not r.get("han_giay_phep"):
                return False
            days = int(self.app.cfg.get("hoso", {}).get("canh_bao_gp_truoc_ngay", 60))
            if (date.fromisoformat(r["han_giay_phep"]) - today).days > days:
                return False
        if self.v_lv.get() not in ("", "Tất cả") and (r["linh_vuc"] or "") != self.v_lv.get():
            return False
        if self.v_cb.get() not in ("", "Tất cả") and (r["can_bo"] or "") != self.v_cb.get():
            return False
        q = self.v_q.get().strip().lower()
        if q and q not in " ".join(str(r.get(k) or "") for k in
                                   ("ma_ho_so", "doanh_nghiep", "ma_so_dn", "thu_tuc", "so_giay_phep", "ghi_chu",
                                    "linh_vuc", "can_bo")).lower():
            return False
        return True

    def refresh(self):
        store, today = self.store, date.today()
        rows = store.all()
        lvs = sorted({r["linh_vuc"] for r in rows if r["linh_vuc"]})
        cbs = sorted({r["can_bo"] for r in rows if r["can_bo"]} | set(self.app.cfg.get("hoso", {}).get("can_bo", [])))
        self.cb_lv["values"] = ["Tất cả"] + lvs
        self.cb_cb["values"] = ["Tất cả"] + cbs
        fkey = dict((v, k) for k, v in FILTERS).get(self.v_filter.get(), "all")
        _tags(self.tree, self.app)
        self.tree.delete(*self.tree.get_children())
        shown, counts = [], {"dang": 0, "qua": 0, "sap": 0}
        for r in rows:
            code, label = store.tinh_trang(r, today)
            if r["trang_thai"] not in DONE:
                counts["dang"] += 1
                counts["qua"] += code == "qua_han"
                counts["sap"] += code in ("sap_han", "het_han_hom_nay")
            if not self._matches(r, code, fkey, today, store):
                continue
            shown.append(r)
            self.tree.insert("", "end", iid=str(r["id"]), tags=(TAG_OF.get(code, ""),), values=(
                r["ma_ho_so"], r["doanh_nghiep"] or "", r["linh_vuc"] or "", r["thu_tuc"] or "", vn(r["ngay_nhan"]),
                vn(r["han_xl"]), r["trang_thai"] or "", label, r["can_bo"] or "", r["so_giay_phep"] or ""))
        self.shown = shown
        self.v_sum.set(f"Hiển thị {len(shown)}/{len(rows)} hồ sơ — đang giải quyết {counts['dang']}, "
                       f"quá hạn {counts['qua']}, sắp đến hạn {counts['sap']}.  "
                       "Hạn tính theo ngày làm việc (trừ T7, CN, lễ, Tết, nghỉ bù).")

    def _changed(self):
        self.refresh()
        if getattr(self.app, "dash", None):
            self.app.dash.refresh()

    def _selected(self, many=False):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo(APP_NAME, "Hãy chọn hồ sơ trong danh sách.")
            return None
        return [int(s) for s in sel] if many else int(sel[0])

    # ---------- thao tác ----------
    def add(self):
        return self.edit(new=True)

    def edit(self, hid=None, new=False):
        if not new and hid is None:
            hid = self._selected()
            if hid is None:
                return None
        return HoSoForm(self, None if new else hid).win

    def set_status(self, st):
        ids = self._selected(many=True)
        if not ids:
            return
        store = self.store
        for hid in ids:
            data = {"trang_thai": st}
            if st == "Đã cấp phép":
                r = store.get(hid)
                if not r.get("so_giay_phep"):
                    from tkinter import simpledialog
                    so = simpledialog.askstring(APP_NAME, f"Số giấy phép / GCN cho {r['ma_ho_so']} (có thể để trống):",
                                                parent=self.app)
                    if so:
                        data["so_giay_phep"] = so
            store.save(data, hid, action=f"Chuyển trạng thái: {st}")
        self.app.status.set(f"Đã chuyển {len(ids)} hồ sơ sang “{st}”.")
        self._changed()

    def delete(self):
        ids = self._selected(many=True)
        if ids and messagebox.askyesno(APP_NAME, f"Xóa {len(ids)} hồ sơ? (nội dung được lưu trong nhật ký thay đổi)"):
            for hid in ids:
                self.store.delete(hid)
            self._changed()

    def open_folder(self):
        hid = self._selected()
        if hid is None:
            return
        p = (self.store.get(hid) or {}).get("thu_muc")
        if p and os.path.exists(p):
            self.app.open_file(p)
        else:
            messagebox.showinfo(APP_NAME, "Hồ sơ chưa gắn thư mục (bấm Sửa → Thư mục hồ sơ).")

    def show_history(self):
        sel = self.tree.selection()
        store = self.store
        hist = store.history(int(sel[0]) if sel else None)
        win = tk.Toplevel(self.app)
        win.title("Lịch sử thay đổi hồ sơ" + (f" — {store.get(int(sel[0]))['ma_ho_so']}" if sel else " (toàn bộ)"))
        win.geometry("980x460")
        fr, tree = _tree(win, ("Thời gian", "Mã hồ sơ", "Người", "Thao tác", "Nội dung"), (130, 140, 100, 150, 520), 16)
        fr.pack(fill="both", expand=True, padx=6, pady=6)
        for h in hist:
            tree.insert("", "end", values=(tu.fmt_dt(h["thoi_gian"]), h["ma_ho_so"], h["nguoi"] or "",
                                           h["hanh_dong"], h["noi_dung"]))
        self.app.after_idle(lambda: recolor_tree(win, self.app.colors))

    def do_import(self):
        p = filedialog.askopenfilename(title="Chọn file danh sách hồ sơ",
                                       filetypes=[("Excel / CSV", "*.xlsx *.xlsm *.csv"), ("Tất cả", "*.*")])
        if p:
            self.import_file(p)

    def import_file(self, p):
        from .xlsx_reader import read_table
        try:
            res = self.store.import_rows(read_table(p))
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Không nhập được:\n{e}")
            return None
        msg = (f"Thêm mới {res['them']}, cập nhật {res['cap_nhat']}, bỏ qua {res['bo_qua']} dòng.\n"
               f"Cột nhận ra: {', '.join(res['cot'])}")
        if res["loi"]:
            msg += "\n\nLỗi:\n" + "\n".join(res["loi"][:10])
        self.app.status.set("Nhập hồ sơ: " + msg.split("\n")[0])
        if not getattr(self.app, "testing", False):
            messagebox.showinfo(APP_NAME, msg)
        self._changed()
        return res

    def export(self, formats=None):
        rows = getattr(self, "shown", None)
        if formats is None:
            formats = ExportAsk(self.app).result
            if not formats:
                return None
        from .lanhdao import export_list
        paths = export_list(self.app.cfg, self.app.db, rows, formats)
        self.app.status.set("Đã xuất: " + ", ".join(os.path.basename(p) for p in paths))
        if paths and not getattr(self.app, "testing", False):
            self.app.open_file(paths[0])
        return paths

    def open_settings(self):
        return HoSoSettings(self).win


class ExportAsk:
    def __init__(self, app):
        self.result = None
        win = tk.Toplevel(app)
        win.title("Xuất danh sách hồ sơ")
        win.transient(app)
        ttk.Label(win, text="Xuất danh sách đang hiển thị ra:").pack(anchor="w", padx=12, pady=(10, 4))
        vs = {}
        for k, lbl in (("xlsx", "Excel (.xlsx)"), ("docx", "Word (.docx)"), ("pdf", "PDF")):
            vs[k] = tk.BooleanVar(value=k == "xlsx")
            ttk.Checkbutton(win, text=lbl, variable=vs[k]).pack(anchor="w", padx=20)

        def ok():
            self.result = [k for k, v in vs.items() if v.get()]
            win.destroy()
        ttk.Button(win, text="Xuất", style="Accent.TButton", command=ok).pack(pady=10)
        recolor_tree(win, app.colors)
        win.grab_set()
        app.wait_window(win)


class HoSoForm:
    def __init__(self, tab, hid=None):
        self.tab, self.app, self.hid = tab, tab.app, hid
        store = tab.store
        r = store.get(hid) if hid else {}
        win = self.win = tk.Toplevel(self.app)
        win.title(("Sửa hồ sơ " + r["ma_ho_so"]) if hid else "Tiếp nhận hồ sơ mới")
        win.transient(self.app)
        frm = ttk.Frame(win, padding=10)
        frm.pack(fill="both", expand=True)
        self.v = {}
        thu_tuc = [t["ten"] for t in store.thu_tuc_list()]
        can_bo = sorted(set(self.app.cfg.get("hoso", {}).get("can_bo", []))
                        | {x["can_bo"] for x in store.all() if x.get("can_bo")})
        from .hanhchinh import LINH_VUC
        lvs = sorted(set(LINH_VUC) | set(self.app.cfg.get("linh_vuc") or {}) | {t.get("linh_vuc") for t in
                                                                                 store.thu_tuc_list() if t.get("linh_vuc")})
        layout = [("ma_ho_so", "entry"), ("doanh_nghiep", "entry"), ("ma_so_dn", "entry"),
                  ("thu_tuc", ("combo", thu_tuc)), ("linh_vuc", ("combo", lvs)), ("kenh", ("ro", KENH)),
                  ("uu_tien", ("ro", UU_TIEN)), ("ngay_nhan", "date"), ("so_ngay", "spin"), ("han_xl", "date"),
                  ("trang_thai", ("ro", TRANG_THAI)), ("can_bo", ("combo", can_bo)), ("ngay_hoan_thanh", "date"),
                  ("so_giay_phep", "entry"), ("ngay_cap", "date"), ("han_giay_phep", "date"), ("thu_muc", "dir"),
                  ("ghi_chu", "entry")]
        defaults = {"ngay_nhan": date.today().isoformat(), "kenh": KENH[0], "uu_tien": UU_TIEN[0],
                    "trang_thai": TRANG_THAI[0]}
        for i, (k, kind) in enumerate(layout):
            col, row = (i % 2) * 3, i // 2
            ttk.Label(frm, text=FIELDS[k][0] + ":").grid(row=row, column=col, sticky="w", padx=(0, 4), pady=3)
            val = r.get(k) if hid else defaults.get(k, "")
            if k in ("ngay_nhan", "han_xl", "ngay_hoan_thanh", "ngay_cap", "han_giay_phep"):
                val = vn(val)
            v = tk.StringVar(value="" if val is None else str(val))
            self.v[k] = v
            if kind == "entry" or kind == "date":
                w = ttk.Entry(frm, textvariable=v, width=34 if kind == "entry" else 14)
            elif kind == "spin":
                w = ttk.Spinbox(frm, from_=0, to=365, textvariable=v, width=8)
            elif kind == "dir":
                w = ttk.Frame(frm)
                ttk.Entry(w, textvariable=v, width=26).pack(side="left", fill="x", expand=True)
                ttk.Button(w, text="Chọn…", command=lambda v=v: v.set(filedialog.askdirectory() or v.get())).pack(side="left")
            else:
                w = ttk.Combobox(frm, textvariable=v, values=kind[1], width=32,
                                 state="readonly" if kind[0] == "ro" else "normal")
            w.grid(row=row, column=col + 1, sticky="we", pady=3)
            if kind == "date":
                ttk.Label(frm, text="dd/mm/yyyy", style="Hint.TLabel").grid(row=row, column=col + 1, sticky="e")
        frm.columnconfigure(1, weight=1)
        frm.columnconfigure(4, weight=1)
        if not hid:
            self.v["ma_ho_so"].set(store.new_code())
        self.v_han_info = tk.StringVar()
        n = (len(layout) + 1) // 2
        ttk.Label(frm, textvariable=self.v_han_info, style="Accent.TLabel").grid(row=n, column=0, columnspan=6,
                                                                                   sticky="w", pady=(6, 0))
        self.v["thu_tuc"].trace_add("write", lambda *a: self._on_thu_tuc())
        self.v["ngay_nhan"].trace_add("write", lambda *a: self._recalc())
        self.v["so_ngay"].trace_add("write", lambda *a: self._recalc())
        btn = ttk.Frame(frm)
        btn.grid(row=n + 1, column=0, columnspan=6, sticky="e", pady=(10, 0))
        ttk.Button(btn, text="Hủy", command=win.destroy).pack(side="right")
        ttk.Button(btn, text="Lưu hồ sơ", style="Accent.TButton", command=self.save).pack(side="right", padx=6)
        self._recalc(initial=True)
        self.app.after_idle(lambda: recolor_tree(win, self.app.colors))

    def _on_thu_tuc(self):
        for t in self.tab.store.thu_tuc_list():
            if t.get("ten") == self.v["thu_tuc"].get():
                if t.get("linh_vuc"):
                    self.v["linh_vuc"].set(t["linh_vuc"])
                if t.get("so_ngay") is not None:
                    self.v["so_ngay"].set(str(t["so_ngay"]))
                break

    def _recalc(self, initial=False):
        store = self.tab.store
        nhan = to_iso(self.v["ngay_nhan"].get())
        try:
            n = int(self.v["so_ngay"].get())
        except ValueError:
            n = None
        if nhan and n is not None:
            han = store.tinh_han(nhan, n)
            if not (initial and self.v["han_xl"].get()):
                self.v["han_xl"].set(vn(han))
            self.v_han_info.set(f"Hạn xử lý: {tu.vn_full(date.fromisoformat(to_iso(self.v['han_xl'].get()) or han))} "
                                f"— {n} ngày làm việc kể từ ngày sau ngày nhận (đã trừ T7, CN, lễ, Tết).")
        else:
            self.v_han_info.set("Nhập ngày nhận và thời hạn (ngày làm việc) để tự tính hạn xử lý.")

    def save(self):
        data = {k: v.get().strip() for k, v in self.v.items()}
        for k in ("ngay_nhan", "han_xl", "ngay_hoan_thanh", "ngay_cap", "han_giay_phep"):
            if data[k] and not to_iso(data[k]):
                messagebox.showerror(APP_NAME, f"{FIELDS[k][0]} không hợp lệ: “{data[k]}” (dùng dd/mm/yyyy)", parent=self.win)
                return False
        if not (data["doanh_nghiep"] or data["thu_tuc"]):
            messagebox.showerror(APP_NAME, "Cần nhập Tổ chức / Doanh nghiệp hoặc Thủ tục.", parent=self.win)
            return False
        store = self.tab.store
        other = store.get_by_code(data["ma_ho_so"]) if data["ma_ho_so"] else None
        if other and other["id"] != self.hid:
            messagebox.showerror(APP_NAME, f"Mã hồ sơ {data['ma_ho_so']} đã tồn tại.", parent=self.win)
            return False
        hid = store.save(data, self.hid)
        r = store.get(hid)
        self.app.status.set(f"Đã lưu hồ sơ {r['ma_ho_so']} — hạn {vn(r['han_xl'])} ({store.tinh_trang(r)[1]})")
        self.win.destroy()
        self.tab._changed()
        return hid


class HoSoSettings:
    """Danh mục thủ tục & thời hạn, cán bộ, ngưỡng cảnh báo, ngày nghỉ bổ sung, sao lưu / khôi phục."""

    def __init__(self, tab):
        self.tab, self.app = tab, tab.app
        cfg = self.app.cfg
        h = cfg.setdefault("hoso", {})
        nn = cfg.setdefault("ngay_nghi", {})
        win = self.win = tk.Toplevel(self.app)
        win.title("Danh mục thủ tục, cán bộ & ngày nghỉ")
        win.transient(self.app)
        nb = ttk.Notebook(win)
        nb.pack(fill="both", expand=True, padx=8, pady=8)

        f1 = ttk.Frame(nb, padding=8)
        nb.add(f1, text="Thủ tục & thời hạn")
        ttk.Label(f1, text="Mỗi dòng: Tên thủ tục | Lĩnh vực | Thời hạn (ngày làm việc). "
                           "Danh mục gợi ý — hãy đối chiếu quy định hiện hành của cơ quan.",
                  style="Hint.TLabel", wraplength=640).pack(anchor="w")
        self.t_tt = tk.Text(f1, width=90, height=14)
        self.t_tt.pack(fill="both", expand=True, pady=4)
        self.t_tt.insert("1.0", "\n".join(f"{t['ten']} | {t.get('linh_vuc', '')} | {t.get('so_ngay', '')}"
                                          for t in (h.get("thu_tuc") or THU_TUC_MAU)))
        ttk.Button(f1, text="Khôi phục danh mục gợi ý", command=lambda: (self.t_tt.delete("1.0", "end"), self.t_tt.insert(
            "1.0", "\n".join(f"{t['ten']} | {t['linh_vuc']} | {t['so_ngay']}" for t in THU_TUC_MAU)))).pack(anchor="e")

        f2 = ttk.Frame(nb, padding=8)
        nb.add(f2, text="Cán bộ & cảnh báo")
        ttk.Label(f2, text="Danh sách cán bộ thụ lý (mỗi dòng một người):").pack(anchor="w")
        self.t_cb = tk.Text(f2, width=50, height=8)
        self.t_cb.pack(fill="x", pady=4)
        self.t_cb.insert("1.0", "\n".join(h.get("can_bo", [])))
        row = ttk.Frame(f2)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text="Cảnh báo “sắp đến hạn” khi còn ≤").pack(side="left")
        self.v_warn = tk.StringVar(value=str(h.get("canh_bao_truoc_ngay", 2)))
        ttk.Spinbox(row, from_=0, to=30, textvariable=self.v_warn, width=5).pack(side="left", padx=4)
        ttk.Label(row, text="ngày làm việc;   giấy phép sắp hết hiệu lực trước").pack(side="left")
        self.v_gp = tk.StringVar(value=str(h.get("canh_bao_gp_truoc_ngay", 60)))
        ttk.Spinbox(row, from_=0, to=365, textvariable=self.v_gp, width=5).pack(side="left", padx=4)
        ttk.Label(row, text="ngày").pack(side="left")
        self.v_pause = tk.BooleanVar(value=h.get("dung_dong_ho_khi_bo_sung", True))
        ttk.Checkbutton(f2, text="Không tính thời gian chờ doanh nghiệp bổ sung hồ sơ vào hạn xử lý",
                        variable=self.v_pause).pack(anchor="w", pady=4)
        row2 = ttk.Frame(f2)
        row2.pack(fill="x", pady=4)
        ttk.Label(row2, text="Tiền tố mã hồ sơ tự sinh:").pack(side="left")
        self.v_prefix = tk.StringVar(value=h.get("tien_to_ma", "HS"))
        ttk.Entry(row2, textvariable=self.v_prefix, width=10).pack(side="left", padx=4)

        f3 = ttk.Frame(nb, padding=8)
        nb.add(f3, text="Ngày nghỉ, Tết")
        from .ngaylamviec import Calendar
        cal = Calendar(cfg)
        yr = date.today().year
        hol = ", ".join(x.strftime("%d/%m") for x in cal.holidays_in(yr))
        hol2 = ", ".join(x.strftime("%d/%m") for x in cal.holidays_in(yr + 1))
        ttk.Label(f3, text=f"Tự động (theo Bộ luật Lao động, Tết tính theo âm lịch, có nghỉ bù):\n"
                           f"  {yr}: {hol}\n  {yr + 1}: {hol2}", wraplength=640).pack(anchor="w")
        self.v_auto = tk.BooleanVar(value=nn.get("tu_dong_le_tet", True))
        ttk.Checkbutton(f3, text="Tự động tính ngày lễ, Tết", variable=self.v_auto).pack(anchor="w", pady=4)
        ttk.Label(f3, text="Ngày nghỉ thêm theo thông báo (dd/mm/yyyy, mỗi dòng một ngày):").pack(anchor="w")
        self.t_off = tk.Text(f3, width=30, height=5)
        self.t_off.pack(anchor="w", pady=2)
        self.t_off.insert("1.0", "\n".join(nn.get("them", [])))
        ttk.Label(f3, text="Ngày làm việc bù (Thứ Bảy đi làm…), dd/mm/yyyy:").pack(anchor="w")
        self.t_work = tk.Text(f3, width=30, height=4)
        self.t_work.pack(anchor="w", pady=2)
        self.t_work.insert("1.0", "\n".join(nn.get("lam_viec", [])))

        f4 = ttk.Frame(nb, padding=8)
        nb.add(f4, text="Sao lưu & khôi phục")
        ttk.Label(f4, text="Sao lưu toàn bộ dữ liệu (cấu hình, hồ sơ, lịch sử quét, mẫu, kế hoạch) ra 1 file .zip. "
                           "Có thể đặt lịch “Sao lưu dữ liệu” tự động trong tab Lịch trình.", wraplength=640).pack(anchor="w")
        ttk.Button(f4, text="💾 Sao lưu ngay", command=self.app.dash.do_backup).pack(anchor="w", pady=6)
        ttk.Button(f4, text="Khôi phục từ file sao lưu…", command=self.restore).pack(anchor="w")

        b = ttk.Frame(win)
        b.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(b, text="Đóng", command=win.destroy).pack(side="right")
        ttk.Button(b, text="Lưu", style="Accent.TButton", command=self.save).pack(side="right", padx=6)
        self.app.after_idle(lambda: recolor_tree(win, self.app.colors))

    def save(self):
        cfg = self.app.cfg
        h, nn = cfg["hoso"], cfg["ngay_nghi"]
        tt = []
        for line in self.t_tt.get("1.0", "end").splitlines():
            parts = [p.strip() for p in line.split("|")]
            if parts and parts[0]:
                try:
                    n = int(parts[2]) if len(parts) > 2 and parts[2] else 0
                except ValueError:
                    messagebox.showerror(APP_NAME, f"Thời hạn không hợp lệ ở dòng: {line}", parent=self.win)
                    return False
                tt.append({"ten": parts[0], "linh_vuc": parts[1] if len(parts) > 1 else "", "so_ngay": n})
        h["thu_tuc"] = tt
        h["can_bo"] = [x.strip() for x in self.t_cb.get("1.0", "end").splitlines() if x.strip()]
        try:
            h["canh_bao_truoc_ngay"] = int(self.v_warn.get())
            h["canh_bao_gp_truoc_ngay"] = int(self.v_gp.get())
        except ValueError:
            pass
        h["dung_dong_ho_khi_bo_sung"] = self.v_pause.get()
        h["tien_to_ma"] = self.v_prefix.get().strip() or "HS"
        nn["tu_dong_le_tet"] = self.v_auto.get()
        bad = []
        for key, widget in (("them", self.t_off), ("lam_viec", self.t_work)):
            vals = [x.strip() for x in widget.get("1.0", "end").splitlines() if x.strip()]
            bad += [x for x in vals if not to_iso(x)]
            nn[key] = [x for x in vals if to_iso(x)]
        self.app.save_cfg()
        self.tab._changed()
        self.app.status.set("Đã lưu danh mục hồ sơ & ngày nghỉ." + (f" Bỏ qua ngày sai: {', '.join(bad)}" if bad else ""))
        self.win.destroy()
        return True

    def restore(self):
        p = filedialog.askopenfilename(title="Chọn file sao lưu", filetypes=[("KiiScan sao lưu", "*.zip")])
        if not p or not messagebox.askyesno(APP_NAME, "Khôi phục sẽ GHI ĐÈ dữ liệu hiện tại (nên sao lưu trước). "
                                                       "Ứng dụng sẽ đóng sau khi khôi phục. Tiếp tục?"):
            return
        from .backup import make_backup, restore_backup
        try:
            make_backup(self.app.cfg)  # bản an toàn trước khi ghi đè
            self.app.scheduler.stop()
            self.app.db.close()
            restore_backup(p)
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Khôi phục lỗi: {e}")
            return
        messagebox.showinfo(APP_NAME, "Đã khôi phục dữ liệu. Hãy mở lại KiiScan.")
        self.app.destroy()

