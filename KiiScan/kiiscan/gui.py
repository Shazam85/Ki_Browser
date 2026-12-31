"""Giao diện đồ họa KiiScan (Tkinter - có sẵn trong Python, chạy offline)."""
import logging
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from . import APP_NAME, __version__
from . import timeutil as tu
from .config import load_config, save_config, template_path
from .db import Database
from .extract import file_type_label
from .jobs import ACTIONS, run_job
from .paths import data_dir, data_path, resolve
from .planner import (SOURCE_LABEL, add_task, create_next_week_plan, load_or_create,
                      save_plan)
from .report import build_report, human_size
from .scanner import Scanner, list_drives
from .scheduler import Scheduler, install_windows_tasks, uninstall_windows_tasks
from .columns import COLUMNS, DEFAULT_COLUMNS as DEFAULT_COLUMNS_GUI, SECTIONS, SORT_KEYS
from .columns import active_columns, column_label, sections
from .filetypes import DEFAULT_GROUPS, FILE_GROUPS
from .theme import COLOR_KEYS, THEMES, apply_theme, resolve_colors
from .theme import _recolor as recolor_tree

log = logging.getLogger("kiiscan")
FORMATS = [("xlsx", "Excel (.xlsx)"), ("docx", "Word (.docx)"), ("pdf", "PDF"),
           ("html", "HTML"), ("md", "Markdown"), ("csv", "CSV"), ("txt", "TXT")]
KIND_VI = {"new": "Mới", "modified": "Đã sửa", "deleted": "Đã xóa"}


def open_path(path):
    try:
        if os.name == "nt":
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception as e:
        messagebox.showerror(APP_NAME, f"Không mở được:\n{path}\n{e}")


def scrollable(parent):
    """Khung cuộn dọc (cho màn hình nhỏ / cỡ chữ lớn)."""
    canvas = tk.Canvas(parent, highlightthickness=0, borderwidth=0)
    sb = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
    inner = ttk.Frame(canvas, padding=8)
    inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    win = canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
    canvas.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)

    def wheel(e):
        if canvas.winfo_containing(e.x_root, e.y_root) is None:
            return
        w = canvas.winfo_containing(e.x_root, e.y_root)
        if str(w).startswith(str(inner)) and not isinstance(w, (tk.Text, tk.Listbox)):
            canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.num == 4 else 1), "units")
    canvas.bind_all("<MouseWheel>", wheel, add="+")
    return inner


class QueueLogHandler(logging.Handler):
    def __init__(self, q):
        super().__init__()
        self.q = q

    def emit(self, record):
        self.q.put(("log", self.format(record)))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.db = Database()
        self.q = queue.Queue()
        self.stop_event = threading.Event()
        self.worker = None
        self.title(f"{APP_NAME} {__version__} — Quản lý hồ sơ, văn bản, báo cáo & kế hoạch (offline)")
        self.geometry("1200x740")
        self.minsize(900, 560)
        self.colors = apply_theme(self, self.cfg.get("ui", {}))
        h = QueueLogHandler(self.q)
        h.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))
        log.addHandler(h)

        self._build_header()
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=(0, 4))
        self.nb = nb
        self.tab_dash = ttk.Frame(nb)
        self.tab_hoso = ttk.Frame(nb)
        self.tab_scan = ttk.Frame(nb)
        self.tab_report = ttk.Frame(nb)
        self.tab_plan = ttk.Frame(nb)
        self.tab_sched = ttk.Frame(nb)
        self.tab_settings = ttk.Frame(nb)
        self.tab_theme = ttk.Frame(nb)
        self.tab_log = ttk.Frame(nb)
        nb.add(self.tab_dash, text="  Tổng quan  ")
        nb.add(self.tab_hoso, text="  Hồ sơ cấp phép  ")
        nb.add(self.tab_scan, text="  Thư mục & Quét  ")
        nb.add(self.tab_report, text="  Báo cáo  ")
        nb.add(self.tab_plan, text="  Kế hoạch tuần  ")
        nb.add(self.tab_sched, text="  Lịch trình  ")
        nb.add(self.tab_settings, text="  Cài đặt & Mẫu  ")
        nb.add(self.tab_theme, text="  Giao diện & màu  ")
        nb.add(self.tab_log, text="  Nhật ký  ")
        self._build_scan_tab()
        self._build_report_tab()
        self._build_plan_tab()
        self._build_sched_tab()
        self._build_settings_tab()
        self._build_theme_tab()
        self._build_log_tab()

        self.status = tk.StringVar(value=f"Dữ liệu lưu tại: {data_dir()}")
        ttk.Label(self, textvariable=self.status, anchor="w", style="Status.TLabel").pack(fill="x", side="bottom")
        from .gui_hoso import DashboardTab, HoSoTab
        self.hoso_tab = HoSoTab(self, self.tab_hoso)
        self.dash = DashboardTab(self, self.tab_dash)

        self.colors = apply_theme(self, self.cfg.get("ui", {}))
        self.scheduler = Scheduler(lambda: self.cfg, self.db,
                                   on_message=lambda m: self.q.put(("sched", m)))
        self.scheduler.start()
        self.after(150, self._poll)
        self._tick_clock()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ chung
    def _build_header(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=6)
        self.clock = tk.StringVar()
        ttk.Label(bar, textvariable=self.clock, style="Clock.TLabel").pack(side="left")
        self.sched_lbl = tk.StringVar()
        ttk.Label(bar, textvariable=self.sched_lbl, style="Accent.TLabel").pack(side="right")
        self.alert = tk.StringVar()
        lbl = ttk.Label(bar, textvariable=self.alert, style="Bad.TLabel", cursor="hand2")
        lbl.pack(side="right", padx=16)
        lbl.bind("<Button-1>", lambda e: self.hoso_tab.show_filter("qua_han"))

    def _tick_clock(self):
        now = datetime.now()
        self.clock.set(tu.vn_full(now) + now.strftime("  —  %H:%M:%S"))
        self.sched_lbl.set("Lịch tự động: BẬT" if self.cfg["schedule"].get("enabled")
                           else "Lịch tự động: TẮT")
        self.after(1000, self._tick_clock)

    def _poll(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    self.log_text.insert("end", payload + "\n")
                    self.log_text.see("end")
                elif kind == "status":
                    self.status.set(payload)
                elif kind == "sched":
                    self.status.set(payload)
                    self._refresh_scan_history()
                elif kind == "call":
                    payload()
        except queue.Empty:
            pass
        self.after(150, self._poll)

    def run_bg(self, func, done=None, busy_text="Đang xử lý…"):
        if self.worker and self.worker.is_alive():
            messagebox.showinfo(APP_NAME, "Đang có tác vụ chạy, vui lòng đợi hoặc bấm Dừng.")
            return
        self.stop_event.clear()
        self.status.set(busy_text)

        def target():
            try:
                res = func()
                if done:
                    self.q.put(("call", lambda: done(res)))
            except Exception as e:
                log.exception("Lỗi")
                msg = str(e)
                self.q.put(("call", lambda: messagebox.showerror(APP_NAME, f"Lỗi: {msg}")))
                self.q.put(("status", f"Lỗi: {msg}"))

        self.worker = threading.Thread(target=target, daemon=True)
        self.worker.start()

    def progress(self, msg, n=None):
        self.q.put(("status", msg))

    def save_cfg(self):
        save_config(self.cfg)
        self.status.set("Đã lưu cấu hình.")

    def _on_close(self):
        if self.cfg["schedule"].get("enabled"):
            if not messagebox.askyesno(APP_NAME, "Lịch tự động đang bật. Đóng ứng dụng thì lịch trong "
                                       "ứng dụng sẽ dừng (lịch đã cài vào Windows Task Scheduler vẫn chạy).\n\nĐóng?"):
                return
        self.stop_event.set()
        self.scheduler.stop()
        self.destroy()

    # ------------------------------------------------------------------ tab Quét
    def _build_scan_tab(self):
        t = self.tab_scan
        left = ttk.LabelFrame(t, text="Thư mục / ổ đĩa theo dõi")
        left.pack(side="left", fill="y", padx=6, pady=6)
        self.folder_list = tk.Listbox(left, width=45, height=12, selectmode="extended")
        self.folder_list.pack(fill="both", expand=True, padx=4, pady=4)
        for f in self.cfg["folders"]:
            self.folder_list.insert("end", f)
        b = ttk.Frame(left)
        b.pack(fill="x", padx=4)
        ttk.Button(b, text="+ Thư mục…", command=self.add_folder).pack(side="left")
        ttk.Button(b, text="Bỏ chọn", command=self.remove_folder).pack(side="left", padx=4)
        d = ttk.Frame(left)
        d.pack(fill="x", padx=4, pady=4)
        ttk.Label(d, text="Ổ đĩa:").pack(side="left")
        self.drive_cb = ttk.Combobox(d, values=list_drives(), width=14, state="readonly")
        self.drive_cb.pack(side="left", padx=4)
        ttk.Button(d, text="+ Thêm ổ", command=self.add_drive).pack(side="left")

        opt = ttk.LabelFrame(left, text="Tùy chọn quét")
        opt.pack(fill="x", padx=4, pady=6)
        self.v_hash = tk.BooleanVar(value=self.cfg.get("use_hash", False))
        self.v_hidden = tk.BooleanVar(value=self.cfg.get("skip_hidden", True))
        ttk.Checkbutton(opt, text="So sánh nội dung (hash) — chính xác hơn, chậm hơn",
                        variable=self.v_hash).pack(anchor="w")
        ttk.Checkbutton(opt, text="Bỏ qua file/thư mục ẩn & hệ thống",
                        variable=self.v_hidden).pack(anchor="w")
        ttk.Label(opt, text="Loại file được quét:").pack(anchor="w", pady=(4, 0))
        grp = ttk.Frame(opt)
        grp.pack(anchor="w")
        self.v_groups = {}
        for i, (key, (label, exts)) in enumerate(FILE_GROUPS.items()):
            v = tk.BooleanVar(value=key in self.cfg.get("scan_groups", DEFAULT_GROUPS))
            self.v_groups[key] = v
            ttk.Checkbutton(grp, text=label, variable=v).grid(row=0, column=i, sticky="w", padx=(0, 8))
        ttk.Label(opt, text="Ảnh: jpg png gif bmp tif webp heic svg…  |  Excel gồm cả csv",
                  style="Hint.TLabel").pack(anchor="w")
        ttk.Label(opt, text="Đuôi bổ sung (tùy chọn, vd: .pptx .dwg):").pack(anchor="w")
        self.v_incl = tk.StringVar(value=" ".join(self.cfg.get("extra_ext", [])))
        ttk.Entry(opt, textvariable=self.v_incl).pack(fill="x")

        act = ttk.Frame(left)
        act.pack(fill="x", padx=4, pady=6)
        ttk.Button(act, text="▶ QUÉT NGAY", command=self.do_scan, style="Accent.TButton").pack(side="left", fill="x", expand=True)
        ttk.Button(act, text="■ Dừng", command=self.stop_event.set).pack(side="left", padx=4)
        ttk.Label(left, text="Lần quét đầu của mỗi thư mục chỉ lập mốc;\n"
                             "từ lần sau sẽ nhận diện file mới / đã sửa / đã xóa.",
                  style="Hint.TLabel").pack(anchor="w", padx=4)

        right = ttk.Frame(t)
        right.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        hist = ttk.LabelFrame(right, text="Lịch sử quét (chọn để xem chi tiết)")
        hist.pack(fill="x")
        self.hist_tree = ttk.Treeview(hist, columns=("time", "total", "new", "mod", "del", "trig"),
                                      show="headings", height=5)
        for c, txt, w in (("time", "Thời gian", 170), ("total", "Tổng file", 80), ("new", "Mới", 60),
                          ("mod", "Đã sửa", 60), ("del", "Đã xóa", 60), ("trig", "Nguồn", 200)):
            self.hist_tree.heading(c, text=txt)
            self.hist_tree.column(c, width=w, anchor="w")
        self.hist_tree.pack(fill="x")
        self.hist_tree.bind("<<TreeviewSelect>>", lambda e: self._show_scan_events())

        res = ttk.LabelFrame(right, text="File mới / thay đổi (nháy đúp để mở file)")
        res.pack(fill="both", expand=True, pady=(6, 0))
        cols = ("kind", "name", "type", "size", "mtime", "path")
        self.res_tree = ttk.Treeview(res, columns=cols, show="headings")
        for c, txt, w in (("kind", "Loại thay đổi", 90), ("name", "Tên file", 220), ("type", "Kiểu", 80),
                          ("size", "Dung lượng", 80), ("mtime", "Sửa lúc", 130), ("path", "Đường dẫn", 400)):
            self.res_tree.heading(c, text=txt)
            self.res_tree.column(c, width=w, anchor="w")
        sb = ttk.Scrollbar(res, orient="vertical", command=self.res_tree.yview)
        self.res_tree.configure(yscrollcommand=sb.set)
        self.res_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.res_tree.bind("<Double-1>", self._open_selected_file)
        self._refresh_scan_history()

    def _sync_folders(self):
        self.cfg["folders"] = list(self.folder_list.get(0, "end"))
        self.cfg["use_hash"] = self.v_hash.get()
        self.cfg["skip_hidden"] = self.v_hidden.get()
        exts = []
        for e in self.v_incl.get().replace(",", " ").split():
            exts.append(e.lower() if e.startswith(".") else "." + e.lower())
        self.cfg["extra_ext"] = exts
        self.cfg["include_ext"] = []
        self.cfg["scan_groups"] = [k for k, v in self.v_groups.items() if v.get()]
        if not self.cfg["scan_groups"] and not exts:
            self.cfg["scan_groups"] = list(DEFAULT_GROUPS)
            for v in self.v_groups.values():
                v.set(True)
        self.save_cfg()

    def add_folder(self):
        d = filedialog.askdirectory(title="Chọn thư mục cần theo dõi")
        if d:
            d = os.path.normpath(d)
            if d not in self.folder_list.get(0, "end"):
                self.folder_list.insert("end", d)
                self._sync_folders()

    def add_drive(self):
        d = self.drive_cb.get()
        if d and d not in self.folder_list.get(0, "end"):
            if messagebox.askyesno(APP_NAME, f"Quét toàn bộ ổ {d} có thể mất vài phút ở lần đầu.\nThêm?"):
                self.folder_list.insert("end", d)
                self._sync_folders()

    def remove_folder(self):
        for i in reversed(self.folder_list.curselection()):
            self.folder_list.delete(i)
        self._sync_folders()

    def do_scan(self):
        self._sync_folders()
        if not self.cfg["folders"]:
            messagebox.showinfo(APP_NAME, "Hãy thêm ít nhất một thư mục hoặc ổ đĩa.")
            return

        def work():
            return Scanner(self.cfg, self.db).scan(progress=self.progress, stop_event=self.stop_event)

        def done(res):
            self.status.set(res.summary_text())
            self._refresh_scan_history(select_first=True)
            if res.errors:
                log.warning("%d lỗi truy cập (xem nhật ký)", len(res.errors))

        self.run_bg(work, done, "Đang quét…")

    def _refresh_scan_history(self, select_first=False):
        self.hist_tree.delete(*self.hist_tree.get_children())
        for s in self.db.recent_scans(30):
            trig = s["trigger"] or ""
            if s["baseline"]:
                trig += " (có lập mốc)"
            self.hist_tree.insert("", "end", iid=str(s["id"]), values=(
                tu.fmt_dt(s["started"]), s["n_total"] or 0, s["n_new"] or 0,
                s["n_modified"] or 0, s["n_deleted"] or 0, trig))
        kids = self.hist_tree.get_children()
        if select_first and kids:
            self.hist_tree.selection_set(kids[0])

    def _show_scan_events(self):
        sel = self.hist_tree.selection()
        if not sel:
            return
        self.res_tree.delete(*self.res_tree.get_children())
        for e in self.db.scan_events(int(sel[0]))[:5000]:
            self.res_tree.insert("", "end", values=(
                KIND_VI.get(e["kind"], e["kind"]), e["name"] or os.path.basename(e["path"]),
                file_type_label(e["ext"] or os.path.splitext(e["path"])[1]), human_size(e["size"]),
                tu.fmt_dt(e["mtime"]), e["path"]))

    def _open_selected_file(self, _evt=None):
        sel = self.res_tree.selection()
        if sel:
            path = self.res_tree.item(sel[0], "values")[5]
            if os.path.exists(path):
                open_path(path)

    # ------------------------------------------------------------------ tab Báo cáo
    def _build_report_tab(self):
        t = self.tab_report
        top = ttk.LabelFrame(t, text="Kỳ báo cáo")
        top.pack(fill="x", padx=6, pady=6)
        self.v_period = tk.StringVar(value="day")
        for i, (k, v) in enumerate(tu.PERIODS.items()):
            ttk.Radiobutton(top, text=v, value=k, variable=self.v_period,
                            command=self._update_period_preview).grid(row=0, column=i, padx=6, sticky="w")
        ttk.Label(top, text="Ngày tham chiếu / Từ ngày:").grid(row=1, column=0, columnspan=2, sticky="e")
        self.v_from = tk.StringVar(value=tu.fmt_date(date.today()))
        self.v_to = tk.StringVar(value=tu.fmt_date(date.today()))
        ttk.Entry(top, textvariable=self.v_from, width=12).grid(row=1, column=2, sticky="w")
        ttk.Label(top, text="Đến ngày:").grid(row=1, column=3, sticky="e")
        ttk.Entry(top, textvariable=self.v_to, width=12).grid(row=1, column=4, sticky="w")
        ttk.Button(top, text="Xem kỳ", command=self._update_period_preview).grid(row=1, column=5)
        self.v_period_info = tk.StringVar()
        ttk.Label(top, textvariable=self.v_period_info, style="Accent.TLabel").grid(
            row=2, column=0, columnspan=8, sticky="w", pady=4)

        mid = ttk.LabelFrame(t, text="Xuất file & nội dung báo cáo")
        mid.pack(fill="x", padx=6)
        self.v_formats = {}
        ttk.Label(mid, text="Định dạng:").grid(row=0, column=0, sticky="w", padx=6)
        for i, (f, label) in enumerate(FORMATS):
            v = tk.BooleanVar(value=f in self.cfg["report"]["formats"])
            self.v_formats[f] = v
            ttk.Checkbutton(mid, text=label, variable=v).grid(row=0, column=i + 1, padx=6, sticky="w")
        ttk.Button(mid, text="⚙ Chọn cột & mục báo cáo…", command=self.open_columns_dialog).grid(
            row=2, column=0, columnspan=3, sticky="w", padx=6, pady=4)
        self.v_cols_info = tk.StringVar()
        ttk.Label(mid, textvariable=self.v_cols_info, style="Hint.TLabel").grid(
            row=2, column=3, columnspan=6, sticky="w")
        self._update_cols_info()
        self.v_scan_first = tk.BooleanVar(value=self.cfg["report"].get("scan_before_report", True))
        self.v_sum = tk.BooleanVar(value=self.cfg["summary"].get("enabled", True))
        ttk.Checkbutton(mid, text="Quét trước khi lập báo cáo", variable=self.v_scan_first).grid(
            row=1, column=0, columnspan=3, sticky="w", padx=6)
        ttk.Checkbutton(mid, text="Đọc & tóm tắt nội dung file", variable=self.v_sum).grid(
            row=1, column=3, columnspan=3, sticky="w")

        act = ttk.Frame(t)
        act.pack(fill="x", padx=6, pady=6)
        ttk.Button(act, text="📄 LẬP BÁO CÁO", command=self.do_report, style="Accent.TButton").pack(side="left")
        ttk.Button(act, text="Mở thư mục báo cáo",
                   command=lambda: open_path(resolve(self.cfg["report"]["output_dir"]))).pack(side="left", padx=6)
        ttk.Button(act, text="Mở file vừa lập", command=self._open_last_html).pack(side="left")
        self.last_paths = []
        self.preview = tk.Text(t, wrap="word", font=("Consolas", 10))
        self.preview.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self._update_period_preview()

    def _period_args(self):
        kind = self.v_period.get()
        try:
            s = tu.parse_date(self.v_from.get())
            e = tu.parse_date(self.v_to.get())
        except ValueError as ex:
            raise ValueError(str(ex))
        return kind, s, (e if kind == "range" else None)

    def _update_period_preview(self):
        try:
            kind, s, e = self._period_args()
            start, end = tu.period_range(kind, ref=None if kind == "range" else s, start=s, end=e)
            w1, w2 = tu.week_info(start), tu.week_info(end)
            wk = f"tuần {w1['week']:02d}" + (f"–{w2['week']:02d}" if w2["week"] != w1["week"] else "")
            self.v_period_info.set(f"Kỳ: {tu.period_label(kind, start, end)}  ({wk}/{w1['year']}, "
                                   f"{(end - start).days + 1} ngày)")
        except ValueError as ex:
            self.v_period_info.set(str(ex))

    def do_report(self):
        try:
            kind, s, e = self._period_args()
        except ValueError as ex:
            messagebox.showerror(APP_NAME, str(ex))
            return
        fmts = [f for f, v in self.v_formats.items() if v.get()] or ["xlsx"]
        self.cfg["report"]["formats"] = fmts
        self.cfg["report"]["scan_before_report"] = self.v_scan_first.get()
        self.cfg["summary"]["enabled"] = self.v_sum.get()
        self.save_cfg()

        scan_first = self.v_scan_first.get()  # đọc biến Tk ở luồng chính

        def work():
            if scan_first and self.cfg["folders"]:
                Scanner(self.cfg, self.db).scan(progress=self.progress, stop_event=self.stop_event,
                                                trigger="trước báo cáo")
            return build_report(self.cfg, self.db, kind, s, e, fmts, progress=self.progress)

        def done(r):
            self.last_paths = r["paths"]
            self.preview.delete("1.0", "end")
            self.preview.insert("1.0", r["markdown"])
            c = r["context"]
            self.status.set(f"Đã lập báo cáo {c['ky_bao_cao']}: {c['so_moi']} mới, {c['so_sua']} sửa, "
                            f"{c['so_xoa']} xóa → {', '.join(os.path.basename(p) for p in r['paths'])}")
            if r.get("warnings"):
                messagebox.showwarning(APP_NAME, "Báo cáo đã lập, nhưng:\n\n" + "\n".join(r["warnings"]))

        self.run_bg(work, done, "Đang lập báo cáo…")

    def _open_last_html(self):
        for ext in (".xlsx", ".pdf", ".docx", ".html"):
            for p in self.last_paths:
                if p.endswith(ext):
                    return open_path(p)
        if self.last_paths:
            open_path(self.last_paths[0])

    # ------------------------------------------------------------------ tab Kế hoạch
    def _build_plan_tab(self):
        t = self.tab_plan
        top = ttk.Frame(t)
        top.pack(fill="x", padx=6, pady=6)
        ttk.Button(top, text="◀ Tuần trước", command=lambda: self._plan_shift(-7)).pack(side="left")
        ttk.Button(top, text="Tuần này", command=lambda: self._plan_goto(date.today())).pack(side="left", padx=4)
        ttk.Button(top, text="Tuần sau ▶", command=lambda: self._plan_shift(7)).pack(side="left")
        self.v_plan_title = tk.StringVar()
        ttk.Label(top, textvariable=self.v_plan_title, style="Accent.TLabel").pack(side="left", padx=12)

        act = ttk.Frame(t)
        act.pack(fill="x", padx=6)
        ttk.Button(act, text="🔁 LẶP KẾ HOẠCH SANG TUẦN SAU", command=self.do_repeat_plan,
                   style="Accent.TButton").pack(side="left")
        self.v_repeat_all = tk.BooleanVar(value=self.cfg["plan"].get("repeat_all_tasks", False))
        ttk.Checkbutton(act, text="Lặp lại cả việc đã xong", variable=self.v_repeat_all).pack(side="left", padx=6)
        ttk.Button(act, text="💾 Lưu & xuất (md/html/docx)", command=self.save_current_plan).pack(side="left", padx=6)
        ttk.Button(act, text="Mở thư mục kế hoạch",
                   command=lambda: open_path(resolve(self.cfg["plan"]["output_dir"]))).pack(side="left")

        body = ttk.Frame(t)
        body.pack(fill="both", expand=True, padx=6, pady=6)
        cols = ("done", "day", "date", "title", "prio", "src", "note", "result")
        self.plan_tree = ttk.Treeview(body, columns=cols, show="headings")
        for c, txt, w in (("done", "Xong", 45), ("day", "Thứ", 80), ("date", "Ngày", 90),
                          ("title", "Công việc", 280), ("prio", "Ưu tiên", 70), ("src", "Nguồn", 90),
                          ("note", "Ghi chú", 150), ("result", "Kết quả", 110)):
            self.plan_tree.heading(c, text=txt)
            self.plan_tree.column(c, width=w, anchor="w")
        self.plan_tree.bind("<Double-1>", lambda e: self._edit_task())
        self.plan_tree.bind("<space>", lambda e: self._toggle_task())

        side = ttk.Frame(body)
        side.pack(side="right", fill="y", padx=(6, 0))
        self.plan_tree.pack(side="left", fill="both", expand=True)
        ttk.Label(side, text="Thêm việc:").pack(anchor="w")
        self.v_task = tk.StringVar()
        ttk.Entry(side, textvariable=self.v_task, width=32).pack(fill="x")
        self.v_task_day = ttk.Combobox(side, values=["Cả tuần"] + tu.VN_DAYS, state="readonly", width=12)
        self.v_task_day.current(1)
        self.v_task_day.pack(anchor="w", pady=2)
        ttk.Button(side, text="+ Thêm", command=self._add_task).pack(fill="x")
        ttk.Separator(side).pack(fill="x", pady=6)
        ttk.Button(side, text="☑ Đánh dấu xong / chưa (Space)", command=self._toggle_task).pack(fill="x")
        ttk.Button(side, text="✎ Sửa việc (nháy đúp)", command=self._edit_task).pack(fill="x", pady=2)
        ttk.Button(side, text="🗑 Xóa việc", command=self._delete_task).pack(fill="x")
        ttk.Separator(side).pack(fill="x", pady=6)
        ttk.Label(side, text="Mục tiêu tuần:").pack(anchor="w")
        self.goals_text = tk.Text(side, width=32, height=5, wrap="word")
        self.goals_text.pack(fill="x")
        ttk.Label(side, text="Ghi chú:").pack(anchor="w")
        self.notes_text = tk.Text(side, width=32, height=5, wrap="word")
        self.notes_text.pack(fill="x")
        ttk.Label(side, text="Tổng kết tuần trước:").pack(anchor="w")
        self.review_text = tk.Text(side, width=32, height=5, wrap="word")
        self.review_text.pack(fill="x")
        self._plan_goto(date.today())

    def _plan_goto(self, d):
        w = tu.week_info(d)
        self.plan = load_or_create(w["year"], w["week"])
        self._render_plan()

    def _plan_shift(self, days):
        self._collect_plan_text()
        self._plan_goto(date.fromisoformat(self.plan["start"]) + timedelta(days=days))

    def _render_plan(self):
        p = self.plan
        s, e = date.fromisoformat(p["start"]), date.fromisoformat(p["end"])
        done = sum(1 for x in p["tasks"] if x["done"])
        cur = tu.week_info(date.today())
        tag = " (tuần này)" if (p["year"], p["week"]) == (cur["year"], cur["week"]) else ""
        self.v_plan_title.set(f"TUẦN {p['week']:02d}/{p['year']}{tag}: Thứ Hai {tu.fmt_date(s)} → "
                              f"Chủ Nhật {tu.fmt_date(e)}   —   {done}/{len(p['tasks'])} việc xong")
        self.plan_tree.delete(*self.plan_tree.get_children())
        order = {k: i for i, k in enumerate([""] + tu.DAY_KEYS)}
        for x in sorted(p["tasks"], key=lambda x: order.get(x["day"], 0)):
            if x["day"] in tu.DAY_KEYS:
                i = tu.DAY_KEYS.index(x["day"])
                day, dd = tu.VN_DAYS[i], tu.fmt_date(s + timedelta(days=i))
            else:
                day, dd = "Cả tuần", ""
            self.plan_tree.insert("", "end", iid=x["id"], values=(
                "☑" if x["done"] else "☐", day, dd, x["title"], x.get("priority", ""),
                SOURCE_LABEL.get(x["source"], x["source"]), x.get("note", ""), x.get("result", "")))
        for w, key in ((self.goals_text, "goals"), (self.notes_text, "notes"), (self.review_text, "review")):
            w.delete("1.0", "end")
            w.insert("1.0", p.get(key, ""))

    def _collect_plan_text(self):
        for w, key in ((self.goals_text, "goals"), (self.notes_text, "notes"), (self.review_text, "review")):
            self.plan[key] = w.get("1.0", "end").strip()

    def _task_by_id(self, tid):
        return next((x for x in self.plan["tasks"] if x["id"] == tid), None)

    def _day_key(self, label):
        return tu.DAY_KEYS[tu.VN_DAYS.index(label)] if label in tu.VN_DAYS else ""

    def _add_task(self):
        title = self.v_task.get().strip()
        if not title:
            return
        add_task(self.plan, title, self._day_key(self.v_task_day.get()))
        self.v_task.set("")
        self._autosave_plan()

    def _toggle_task(self):
        for tid in self.plan_tree.selection():
            x = self._task_by_id(tid)
            if x:
                x["done"] = not x["done"]
        self._autosave_plan()

    def _delete_task(self):
        sel = set(self.plan_tree.selection())
        if sel and messagebox.askyesno(APP_NAME, f"Xóa {len(sel)} việc?"):
            self.plan["tasks"] = [x for x in self.plan["tasks"] if x["id"] not in sel]
            self._autosave_plan()

    def _edit_task(self):
        sel = self.plan_tree.selection()
        if not sel:
            return
        x = self._task_by_id(sel[0])
        win = tk.Toplevel(self)
        self.after_idle(lambda: recolor_tree(win, self.colors))
        win.title("Sửa công việc")
        win.transient(self)
        fields = {}
        for r, (key, label) in enumerate((("title", "Công việc"), ("priority", "Ưu tiên (Cao/TB/Thấp)"),
                                          ("note", "Ghi chú"), ("result", "Kết quả"))):
            ttk.Label(win, text=label).grid(row=r, column=0, sticky="e", padx=4, pady=3)
            v = tk.StringVar(value=x.get(key, ""))
            ttk.Entry(win, textvariable=v, width=55).grid(row=r, column=1, padx=4, pady=3)
            fields[key] = v
        ttk.Label(win, text="Thứ").grid(row=4, column=0, sticky="e")
        dcb = ttk.Combobox(win, values=["Cả tuần"] + tu.VN_DAYS, state="readonly", width=12)
        dcb.set(tu.VN_DAYS[tu.DAY_KEYS.index(x["day"])] if x["day"] in tu.DAY_KEYS else "Cả tuần")
        dcb.grid(row=4, column=1, sticky="w", padx=4)
        v_done = tk.BooleanVar(value=x["done"])
        ttk.Checkbutton(win, text="Đã hoàn thành", variable=v_done).grid(row=5, column=1, sticky="w")

        def ok():
            for k, v in fields.items():
                x[k] = v.get().strip()
            x["day"] = self._day_key(dcb.get())
            x["done"] = v_done.get()
            win.destroy()
            self._autosave_plan()

        ttk.Button(win, text="Lưu", command=ok).grid(row=6, column=1, sticky="e", padx=4, pady=6)

    def _autosave_plan(self):
        self._collect_plan_text()
        save_plan(self.cfg, self.plan, export=False)
        self._render_plan()

    def save_current_plan(self):
        self._collect_plan_text()
        paths = save_plan(self.cfg, self.plan, export=True)
        self.status.set("Đã lưu kế hoạch: " + ", ".join(os.path.basename(p) for p in paths[1:]))

    def do_repeat_plan(self):
        """Lặp kế hoạch của tuần đang xem sang tuần kế tiếp."""
        self._collect_plan_text()
        save_plan(self.cfg, self.plan, export=False)
        ref = date.fromisoformat(self.plan["start"])
        repeat_all = self.v_repeat_all.get()

        def work():
            return create_next_week_plan(self.cfg, self.db, ref, repeat_all=repeat_all)

        def done(plan):
            self.plan = plan
            self._render_plan()
            self.status.set(f"Đã lập kế hoạch tuần {plan['week']:02d}/{plan['year']} "
                            f"({len(plan['tasks'])} việc) — đã xuất file vào thư mục kế hoạch")

        self.run_bg(work, done, "Đang lập kế hoạch tuần sau…")

    # ------------------------------------------------------------------ tab Lịch trình
    def _build_sched_tab(self):
        t = self.tab_sched
        top = ttk.Frame(t)
        top.pack(fill="x", padx=6, pady=6)
        self.v_sched_on = tk.BooleanVar(value=self.cfg["schedule"].get("enabled", False))
        ttk.Checkbutton(top, text="BẬT lịch tự động trong ứng dụng (khi KiiScan đang mở)",
                        variable=self.v_sched_on, command=self._toggle_sched).pack(side="left")
        self.v_catch = tk.BooleanVar(value=self.cfg["schedule"].get("catch_up", True))
        ttk.Checkbutton(top, text="Chạy bù nếu lỡ giờ trong ngày", variable=self.v_catch,
                        command=self._toggle_sched).pack(side="left", padx=12)

        cols = ("on", "name", "action", "when", "period")
        self.job_tree = ttk.Treeview(t, columns=cols, show="headings", height=8)
        for c, txt, w in (("on", "Bật", 45), ("name", "Tên lịch", 150), ("action", "Công việc", 250),
                          ("when", "Thời gian", 300), ("period", "Kỳ báo cáo", 120)):
            self.job_tree.heading(c, text=txt)
            self.job_tree.column(c, width=w, anchor="w")
        self.job_tree.pack(fill="x", padx=6)
        self.job_tree.bind("<Double-1>", lambda e: self._edit_job())
        b = ttk.Frame(t)
        b.pack(fill="x", padx=6, pady=6)
        ttk.Button(b, text="+ Thêm lịch", command=lambda: self._edit_job(new=True)).pack(side="left")
        ttk.Button(b, text="✎ Sửa", command=self._edit_job).pack(side="left", padx=4)
        ttk.Button(b, text="🗑 Xóa", command=self._delete_job).pack(side="left")
        ttk.Button(b, text="▶ Chạy thử ngay", command=self._run_job_now).pack(side="left", padx=12)

        win = ttk.LabelFrame(t, text="Chạy cả khi chưa mở KiiScan (Windows Task Scheduler)")
        win.pack(fill="x", padx=6, pady=6)
        ttk.Label(win, text="Đăng ký các lịch đang bật vào Task Scheduler của Windows (thư mục \\KiiScan). "
                            "Máy chỉ cần bật, không cần mở ứng dụng.").pack(anchor="w", padx=4)
        bb = ttk.Frame(win)
        bb.pack(anchor="w", padx=4, pady=4)
        ttk.Button(bb, text="Cài vào Task Scheduler", command=lambda: self._win_tasks(True)).pack(side="left")
        ttk.Button(bb, text="Gỡ khỏi Task Scheduler", command=lambda: self._win_tasks(False)).pack(side="left", padx=6)
        self._refresh_jobs()

    def _toggle_sched(self):
        self.cfg["schedule"]["enabled"] = self.v_sched_on.get()
        self.cfg["schedule"]["catch_up"] = self.v_catch.get()
        self.save_cfg()

    def _refresh_jobs(self):
        self.job_tree.delete(*self.job_tree.get_children())
        for i, j in enumerate(self.cfg["schedule"]["jobs"]):
            if j.get("every_minutes"):
                when = f"Mỗi {j['every_minutes']} phút"
            else:
                days = j.get("days") or []
                dl = "Hằng ngày" if not days or len(days) == 7 else \
                    ", ".join(tu.DAY_SHORT[tu.DAY_KEYS.index(d)] for d in days if d in tu.DAY_KEYS)
                when = f"{dl} lúc {j.get('time', '')}"
            self.job_tree.insert("", "end", iid=str(i), values=(
                "✔" if j.get("enabled", True) else "", j.get("name"), ACTIONS.get(j.get("action"), j.get("action")),
                when, tu.PERIODS.get(j.get("period", ""), "")))

    def _edit_job(self, new=False):
        if new:
            job = {"name": f"Lich{len(self.cfg['schedule']['jobs']) + 1}", "action": "scan_report",
                   "period": "day", "time": "17:30", "days": tu.DAY_KEYS[:5], "enabled": True}
            idx = None
        else:
            sel = self.job_tree.selection()
            if not sel:
                return
            idx = int(sel[0])
            job = dict(self.cfg["schedule"]["jobs"][idx])
        win = tk.Toplevel(self)
        self.after_idle(lambda: recolor_tree(win, self.colors))
        win.title("Lịch trình")
        win.transient(self)
        v_name = tk.StringVar(value=job.get("name", ""))
        v_on = tk.BooleanVar(value=job.get("enabled", True))
        ttk.Label(win, text="Tên (không dấu, không cách)").grid(row=0, column=0, sticky="e", padx=4, pady=3)
        ttk.Entry(win, textvariable=v_name, width=30).grid(row=0, column=1, sticky="w", columnspan=7)
        ttk.Label(win, text="Công việc").grid(row=1, column=0, sticky="e", padx=4)
        acb = ttk.Combobox(win, values=list(ACTIONS.values()), state="readonly", width=40)
        acb.set(ACTIONS.get(job.get("action"), ACTIONS["scan_report"]))
        acb.grid(row=1, column=1, sticky="w", columnspan=7)
        ttk.Label(win, text="Kỳ báo cáo").grid(row=2, column=0, sticky="e", padx=4)
        pcb = ttk.Combobox(win, values=[v for k, v in tu.PERIODS.items() if k != "range"], state="readonly")
        pcb.set(tu.PERIODS.get(job.get("period", "day"), "Hôm nay"))
        pcb.grid(row=2, column=1, sticky="w", columnspan=7)
        ttk.Label(win, text="Giờ chạy (HH:MM)").grid(row=3, column=0, sticky="e", padx=4)
        v_time = tk.StringVar(value=job.get("time", "17:30"))
        ttk.Entry(win, textvariable=v_time, width=8).grid(row=3, column=1, sticky="w")
        ttk.Label(win, text="Các thứ").grid(row=4, column=0, sticky="e", padx=4)
        v_days = {}
        for i, k in enumerate(tu.DAY_KEYS):
            v = tk.BooleanVar(value=k in (job.get("days") or tu.DAY_KEYS))
            v_days[k] = v
            ttk.Checkbutton(win, text=tu.DAY_SHORT[i], variable=v).grid(row=4, column=1 + i, sticky="w")
        ttk.Label(win, text="Hoặc lặp mỗi N phút (0 = theo giờ)").grid(row=5, column=0, sticky="e", padx=4)
        v_every = tk.StringVar(value=str(job.get("every_minutes") or 0))
        ttk.Entry(win, textvariable=v_every, width=8).grid(row=5, column=1, sticky="w")
        ttk.Checkbutton(win, text="Bật", variable=v_on).grid(row=6, column=1, sticky="w")

        def ok():
            name = "".join(ch for ch in v_name.get() if ch.isalnum() or ch in "_-") or "Lich"
            try:
                hh, mm = map(int, v_time.get().split(":"))
                assert 0 <= hh < 24 and 0 <= mm < 60
                every = int(v_every.get() or 0)
            except (ValueError, AssertionError):
                messagebox.showerror(APP_NAME, "Giờ phải dạng HH:MM, số phút là số nguyên.", parent=win)
                return
            j = {"name": name, "enabled": v_on.get(),
                 "action": next(k for k, v in ACTIONS.items() if v == acb.get()),
                 "period": next(k for k, v in tu.PERIODS.items() if v == pcb.get()),
                 "time": f"{hh:02d}:{mm:02d}", "days": [k for k, v in v_days.items() if v.get()]}
            if every > 0:
                j["every_minutes"] = every
            jobs = self.cfg["schedule"]["jobs"]
            if idx is None:
                jobs.append(j)
            else:
                jobs[idx] = j
            self.save_cfg()
            self._refresh_jobs()
            win.destroy()

        ttk.Button(win, text="Lưu", command=ok).grid(row=7, column=6, columnspan=2, pady=6)

    def _delete_job(self):
        sel = self.job_tree.selection()
        if sel and messagebox.askyesno(APP_NAME, "Xóa lịch đã chọn?"):
            del self.cfg["schedule"]["jobs"][int(sel[0])]
            self.save_cfg()
            self._refresh_jobs()

    def _run_job_now(self):
        sel = self.job_tree.selection()
        if not sel:
            return
        job = self.cfg["schedule"]["jobs"][int(sel[0])]
        self.run_bg(lambda: run_job(self.cfg, self.db, job, self.progress),
                    lambda msg: (self.status.set(msg), self._refresh_scan_history()),
                    f"Đang chạy {job['name']}…")

    def _win_tasks(self, install):
        msg = install_windows_tasks(self.cfg) if install else uninstall_windows_tasks(self.cfg)
        messagebox.showinfo(APP_NAME, msg)

    # ------------------------------------------------------------------ tab Cài đặt
    def _build_settings_tab(self):
        frm = scrollable(self.tab_settings)
        self.svars = {}

        def row(r, label, key_path, width=60, show=None):
            ttk.Label(frm, text=label).grid(row=r, column=0, sticky="e", padx=4, pady=3)
            cur = self.cfg
            for k in key_path[:-1]:
                cur = cur[k]
            val = cur.get(key_path[-1], "")
            if isinstance(val, list):
                val = "; ".join(val)
            v = tk.StringVar(value=str(val))
            ttk.Entry(frm, textvariable=v, width=width, show=show).grid(row=r, column=1, sticky="w", columnspan=3)
            self.svars[tuple(key_path)] = v

        row(0, "Tiêu đề báo cáo", ["report", "title"])
        row(1, "Người lập", ["report", "author"])
        row(2, "Đơn vị / phòng ban", ["report", "department"])
        row(3, "Mẫu tên file báo cáo", ["report", "name_pattern"])
        ttk.Label(frm, text="Biến: {kieu} {nam} {tuan:02d} {thang} {ngay} {tu} {den} {gio} {lap_luc}",
                  style="Hint.TLabel").grid(row=4, column=1, sticky="w")
        row(5, "Mẫu tên file kế hoạch", ["plan", "name_pattern"])
        row(6, "Thư mục lưu báo cáo", ["report", "output_dir"])
        row(7, "Thư mục lưu kế hoạch", ["plan", "output_dir"])
        row(8, "Bỏ qua thư mục (;)", ["exclude_dirs"], 90)
        row(9, "Bỏ qua đuôi file (;)", ["exclude_ext"], 90)
        row(10, "Số câu tóm tắt", ["summary", "max_sentences"], 6)
        row(11, "Số từ khóa", ["summary", "max_keywords"], 6)

        ttk.Label(frm, text="Bộ tóm tắt").grid(row=12, column=0, sticky="e", padx=4)
        self.engine_cb = ttk.Combobox(frm, values=["offline", "claude"], state="readonly", width=10)
        self.engine_cb.set(self.cfg["summary"].get("engine", "offline"))
        self.engine_cb.grid(row=12, column=1, sticky="w")
        ttk.Label(frm, text="offline: không cần mạng | claude: AI Claude (cần Internet + API key)",
                  style="Hint.TLabel").grid(row=12, column=2, sticky="w")
        row(13, "Claude API key", ["claude", "api_key"], 60, show="•")
        row(14, "Claude model", ["claude", "model"], 30)
        row(15, "Phông chữ PDF (.ttf, trống = tự tìm)", ["report", "pdf_font"], 60)
        row(16, "Định dạng kế hoạch (xlsx; docx; pdf; html; md)", ["plan", "formats"], 30)

        rec = ttk.LabelFrame(frm, text="Việc định kỳ lặp lại mỗi tuần (mỗi dòng: thứ = việc1; việc2)")
        rec.grid(row=17, column=0, columnspan=4, sticky="we", pady=6)
        self.rec_text = tk.Text(rec, height=5, width=100)
        self.rec_text.pack(fill="x")
        lines = []
        labels = dict(zip(tu.DAY_KEYS, tu.DAY_SHORT))
        labels.update({"*": "T2-T6", "week": "Cả tuần"})
        for k, lab in labels.items():
            lines.append(f"{lab} = " + "; ".join(self.cfg["plan"]["recurring"].get(k, [])))
        self.rec_text.insert("1.0", "\n".join(lines))
        self.rec_labels = {v: k for k, v in labels.items()}

        b = ttk.Frame(frm)
        b.grid(row=18, column=0, columnspan=4, sticky="w", pady=6)
        ttk.Button(b, text="💾 Lưu cài đặt", command=self._save_settings).pack(side="left")
        ttk.Button(b, text="Sửa mẫu báo cáo…",
                   command=lambda: open_path(template_path(self.cfg["report"]["template"]))).pack(side="left", padx=6)
        ttk.Button(b, text="Sửa mẫu tóm tắt từng file…",
                   command=lambda: open_path(template_path(self.cfg["report"]["form_template"]))).pack(side="left")
        ttk.Button(b, text="Mở thư mục dữ liệu", command=lambda: open_path(data_dir())).pack(side="left", padx=6)
        ttk.Button(b, text="Kiểm tra Claude", command=self._check_claude).pack(side="left")

    def _save_settings(self):
        for path, v in self.svars.items():
            cur = self.cfg
            for k in path[:-1]:
                cur = cur[k]
            old = cur.get(path[-1])
            val = v.get().strip()
            if isinstance(old, list):
                cur[path[-1]] = [x.strip() for x in val.split(";") if x.strip()]
            elif isinstance(old, int):
                try:
                    cur[path[-1]] = int(val)
                except ValueError:
                    pass
            else:
                cur[path[-1]] = val
        self.cfg["summary"]["engine"] = self.engine_cb.get()
        rec = {}
        for line in self.rec_text.get("1.0", "end").splitlines():
            if "=" not in line:
                continue
            lab, items = line.split("=", 1)
            key = self.rec_labels.get(lab.strip())
            if key:
                rec[key] = [x.strip() for x in items.split(";") if x.strip()]
        self.cfg["plan"]["recurring"] = rec
        self.save_cfg()
        messagebox.showinfo(APP_NAME, "Đã lưu cài đặt.")

    def _check_claude(self):
        from .ai_claude import claude_available
        messagebox.showinfo(APP_NAME, claude_available(self.cfg))

    # ------------------------------------------------------------------ cột & mục báo cáo
    def _update_cols_info(self):
        r = self.cfg["report"]
        cols = [column_label(r, c) for c in active_columns(r)]
        self.v_cols_info.set("Cột: " + ", ".join(cols))

    def open_columns_dialog(self):
        r = self.cfg["report"]
        win = tk.Toplevel(self)
        win.title("Cấu hình nội dung báo cáo")
        win.transient(self)
        labels = dict(r.get("column_labels") or {})
        chosen = list(active_columns(r))

        def lab(k):
            return labels.get(k) or COLUMNS[k][0]

        top = ttk.Frame(win)
        top.pack(fill="both", expand=True, padx=8, pady=8)
        f1 = ttk.LabelFrame(top, text="Cột có sẵn")
        f1.grid(row=0, column=0, sticky="nsew")
        f2 = ttk.Frame(top)
        f2.grid(row=0, column=1, padx=6)
        f3 = ttk.LabelFrame(top, text="Cột trong báo cáo (theo thứ tự)")
        f3.grid(row=0, column=2, sticky="nsew")
        f4 = ttk.Frame(top)
        f4.grid(row=0, column=3, padx=6, sticky="n")
        top.columnconfigure(0, weight=1)
        top.columnconfigure(2, weight=1)
        top.rowconfigure(0, weight=1)
        lb_all = tk.Listbox(f1, selectmode="extended", height=16, exportselection=False)
        lb_all.pack(fill="both", expand=True, padx=4, pady=4)
        lb_sel = tk.Listbox(f3, selectmode="browse", height=16, exportselection=False)
        lb_sel.pack(fill="both", expand=True, padx=4, pady=4)

        def refresh(keep=None):
            lb_all.delete(0, "end")
            for k in COLUMNS:
                if k not in chosen:
                    lb_all.insert("end", f"{lab(k)}   [{k}]")
            lb_sel.delete(0, "end")
            for k in chosen:
                lb_sel.insert("end", f"{lab(k)}   [{k}]")
            if keep is not None and 0 <= keep < len(chosen):
                lb_sel.selection_set(keep)
                lb_sel.see(keep)

        def key_of(text):
            return text.rsplit("[", 1)[1].rstrip("]")

        def add():
            for i in lb_all.curselection():
                chosen.append(key_of(lb_all.get(i)))
            refresh(len(chosen) - 1)

        def remove():
            for i in reversed(lb_sel.curselection()):
                del chosen[i]
            refresh()

        def move(d):
            sel = lb_sel.curselection()
            if not sel:
                return
            i = sel[0]
            j = i + d
            if 0 <= j < len(chosen):
                chosen[i], chosen[j] = chosen[j], chosen[i]
                refresh(j)

        def rename():
            sel = lb_sel.curselection()
            if not sel:
                return
            k = chosen[sel[0]]
            new = simpledialog.askstring("Đổi tên cột", f"Tên cột cho '{COLUMNS[k][0]}':",
                                         initialvalue=lab(k), parent=win)
            if new is not None:
                if new.strip() and new.strip() != COLUMNS[k][0]:
                    labels[k] = new.strip()
                else:
                    labels.pop(k, None)
                refresh(sel[0])

        lb_all.bind("<Double-1>", lambda e: add())
        lb_sel.bind("<Double-1>", lambda e: rename())
        ttk.Button(f2, text="Thêm →", command=add).pack(fill="x", pady=2)
        ttk.Button(f2, text="← Bỏ", command=remove).pack(fill="x", pady=2)
        ttk.Button(f4, text="▲ Lên", command=lambda: move(-1)).pack(fill="x", pady=2)
        ttk.Button(f4, text="▼ Xuống", command=lambda: move(1)).pack(fill="x", pady=2)
        ttk.Button(f4, text="✎ Đổi tên cột", command=rename).pack(fill="x", pady=2)

        bottom = ttk.Frame(win)
        bottom.pack(fill="x", padx=8)
        sf = ttk.LabelFrame(bottom, text="Mục hiển thị trong báo cáo")
        sf.pack(side="left", fill="y")
        cur_sec = sections(r)
        v_sec = {}
        for i, (k, label) in enumerate(SECTIONS.items()):
            v = tk.BooleanVar(value=cur_sec[k])
            v_sec[k] = v
            ttk.Checkbutton(sf, text=label, variable=v).grid(row=i // 2, column=i % 2, sticky="w", padx=4)
        of = ttk.LabelFrame(bottom, text="Sắp xếp & trình bày")
        of.pack(side="left", fill="both", expand=True, padx=(8, 0))
        ttk.Label(of, text="Sắp xếp theo").grid(row=0, column=0, sticky="e", padx=4, pady=2)
        sort_cb = ttk.Combobox(of, values=list(SORT_KEYS.values()), state="readonly", width=14)
        sort_cb.set(SORT_KEYS.get(r.get("sort_by", "thoi_gian"), "Thời gian"))
        sort_cb.grid(row=0, column=1, sticky="w")
        v_desc = tk.BooleanVar(value=r.get("sort_desc", False))
        ttk.Checkbutton(of, text="Giảm dần", variable=v_desc).grid(row=0, column=2, sticky="w", padx=4)
        ttk.Label(of, text="Khổ giấy PDF").grid(row=1, column=0, sticky="e", padx=4, pady=2)
        orient = {"auto": "Tự động", "portrait": "Dọc", "landscape": "Ngang"}
        or_cb = ttk.Combobox(of, values=list(orient.values()), state="readonly", width=14)
        or_cb.set(orient.get(r.get("pdf_orientation", "auto"), "Tự động"))
        or_cb.grid(row=1, column=1, sticky="w")
        ttk.Label(of, text="Màu tiêu đề bảng (Excel/PDF)").grid(row=2, column=0, sticky="e", padx=4, pady=2)
        v_acc = tk.StringVar(value=r.get("accent_color", "#1F3864"))
        sw = tk.Label(of, width=4, background=v_acc.get(), relief="solid", borderwidth=1)
        sw.grid(row=2, column=1, sticky="w")

        def pick():
            c = colorchooser.askcolor(v_acc.get(), parent=win, title="Chọn màu")[1]
            if c:
                v_acc.set(c)
                sw.configure(background=c)
        ttk.Button(of, text="Chọn màu…", command=pick).grid(row=2, column=2, sticky="w", padx=4)

        def reset():
            chosen[:] = list(DEFAULT_COLUMNS_GUI)
            labels.clear()
            refresh()

        def ok():
            if not chosen:
                messagebox.showerror(APP_NAME, "Hãy chọn ít nhất 1 cột.", parent=win)
                return
            r["columns"] = list(chosen)
            r["column_labels"] = labels
            r["sections"] = {k: v.get() for k, v in v_sec.items()}
            r["sort_by"] = next(k for k, v in SORT_KEYS.items() if v == sort_cb.get())
            r["sort_desc"] = v_desc.get()
            r["pdf_orientation"] = next(k for k, v in orient.items() if v == or_cb.get())
            r["accent_color"] = v_acc.get()
            self.save_cfg()
            self._update_cols_info()
            win.destroy()

        btn = ttk.Frame(win)
        btn.pack(fill="x", padx=8, pady=8)
        ttk.Button(btn, text="Khôi phục cột mặc định", command=reset).pack(side="left")
        ttk.Button(btn, text="Hủy", command=win.destroy).pack(side="right")
        ttk.Button(btn, text="Lưu", command=ok, style="Accent.TButton").pack(side="right", padx=6)
        refresh()
        self.after_idle(lambda: recolor_tree(win, self.colors))
        return win

    # ------------------------------------------------------------------ tab Giao diện
    def _build_theme_tab(self):
        t = self.tab_theme
        ui = self.cfg.setdefault("ui", {"theme": "Sáng", "colors": {}, "font_size": 10})
        top = ttk.LabelFrame(t, text="Mẫu màu có sẵn")
        top.pack(fill="x", padx=8, pady=8)
        self.v_theme = tk.StringVar(value=ui.get("theme", "Sáng"))
        for i, name in enumerate(THEMES):
            ttk.Radiobutton(top, text=name, value=name, variable=self.v_theme,
                            command=self._theme_changed).grid(row=i // 4, column=i % 4, sticky="w", padx=8, pady=2)
        cf = ttk.LabelFrame(t, text="Tùy chỉnh từng màu (ghi đè lên mẫu)")
        cf.pack(fill="x", padx=8)
        self.swatches = {}
        for i, (key, label) in enumerate(COLOR_KEYS):
            ttk.Label(cf, text=label).grid(row=i, column=0, sticky="e", padx=4, pady=2)
            sw = tk.Label(cf, width=6, relief="solid", borderwidth=1)
            sw.grid(row=i, column=1, sticky="w", padx=4)
            self.swatches[key] = sw
            ttk.Button(cf, text="Chọn…", command=lambda k=key: self._pick_color(k)).grid(row=i, column=2, padx=2)
            ttk.Button(cf, text="Mặc định", command=lambda k=key: self._reset_color(k)).grid(row=i, column=3, padx=2)
        ff = ttk.Frame(t)
        ff.pack(fill="x", padx=8, pady=8)
        ttk.Label(ff, text="Cỡ chữ giao diện:").pack(side="left")
        self.v_font = tk.IntVar(value=int(ui.get("font_size", 10)))
        ttk.Spinbox(ff, from_=8, to=18, width=4, textvariable=self.v_font,
                    command=self._theme_changed).pack(side="left", padx=4)
        ttk.Button(ff, text="Áp dụng", command=self._theme_changed, style="Accent.TButton").pack(side="left", padx=8)
        ttk.Button(ff, text="Xóa mọi màu tự chọn", command=self._reset_all_colors).pack(side="left")
        ttk.Label(t, text="Màu được lưu vào cấu hình và áp dụng ngay, kể cả lần mở sau.",
                  style="Hint.TLabel").pack(anchor="w", padx=8)
        self._refresh_swatches()

    def _refresh_swatches(self):
        c = resolve_colors(self.cfg["ui"])
        custom = self.cfg["ui"].get("colors") or {}
        for k, sw in self.swatches.items():
            h = c[k].lstrip("#")
            h = "".join(ch * 2 for ch in h) if len(h) == 3 else h
            lum = 0.299 * int(h[0:2], 16) + 0.587 * int(h[2:4], 16) + 0.114 * int(h[4:6], 16)
            sw.configure(background=c[k], text="✱" if k in custom else "",
                         foreground="#000000" if lum > 140 else "#FFFFFF")

    def _theme_changed(self):
        ui = self.cfg["ui"]
        if ui.get("theme") != self.v_theme.get():
            ui["colors"] = {}  # đổi mẫu thì bỏ các màu tự chọn của mẫu cũ
        ui["theme"] = self.v_theme.get()
        try:
            ui["font_size"] = max(8, min(18, int(self.v_font.get())))
        except (tk.TclError, ValueError):
            pass
        self.save_cfg()
        self.apply_ui()

    def apply_ui(self):
        self.colors = apply_theme(self, self.cfg["ui"])
        self._refresh_swatches()
        if getattr(self, "dash", None):
            self.dash.refresh()
            self.hoso_tab.refresh()

    def open_file(self, path):
        open_path(path)

    def open_dir(self, path):
        os.makedirs(path, exist_ok=True)
        open_path(path)

    def _pick_color(self, key):
        cur = resolve_colors(self.cfg["ui"])[key]
        c = colorchooser.askcolor(cur, parent=self, title="Chọn màu")[1]
        if c:
            self.cfg["ui"].setdefault("colors", {})[key] = c
            self.save_cfg()
            self.apply_ui()

    def _reset_color(self, key):
        self.cfg["ui"].get("colors", {}).pop(key, None)
        self.save_cfg()
        self.apply_ui()

    def _reset_all_colors(self):
        self.cfg["ui"]["colors"] = {}
        self.save_cfg()
        self.apply_ui()

    # ------------------------------------------------------------------ tab Nhật ký
    def _build_log_tab(self):
        self.log_text = tk.Text(self.tab_log, wrap="word", font=("Consolas", 9))
        self.log_text.pack(fill="both", expand=True, padx=6, pady=6)
        ttk.Button(self.tab_log, text="Mở file nhật ký đầy đủ",
                   command=lambda: open_path(data_path("kiiscan.log"))).pack(anchor="e", padx=6, pady=4)


def run_gui():
    app = App()
    app.mainloop()
    return 0
