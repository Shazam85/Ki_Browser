"""Bảng màu giao diện: có sẵn nhiều mẫu, người dùng chỉnh từng màu và cỡ chữ."""
# tkinter được nạp khi cần để phần bảng màu dùng được cả khi máy không có tkinter (dòng lệnh)

COLOR_KEYS = [
    ("bg", "Nền cửa sổ"),
    ("fg", "Chữ"),
    ("panel", "Nền ô nhập / bảng"),
    ("accent", "Màu nhấn (tab chọn, nút chính, tiêu đề)"),
    ("accent_fg", "Chữ trên màu nhấn"),
    ("select", "Dòng đang chọn"),
    ("header", "Tiêu đề bảng / nút"),
    ("muted", "Chữ phụ (ghi chú)"),
    ("border", "Viền"),
]

THEMES = {
    "Sáng": dict(bg="#F3F4F6", fg="#1F2937", panel="#FFFFFF", accent="#1F3864", accent_fg="#FFFFFF",
                 select="#CFE0F7", header="#DDE3EC", muted="#6B7280", border="#B8C0CC"),
    "Tối": dict(bg="#1E1F22", fg="#E6E6E6", panel="#2B2D31", accent="#4C8BF5", accent_fg="#FFFFFF",
                select="#3A4A66", header="#383A40", muted="#9AA0A6", border="#4A4D55"),
    "Xanh biển": dict(bg="#EAF3FB", fg="#0B2545", panel="#FFFFFF", accent="#13315C", accent_fg="#FFFFFF",
                      select="#BBD7F2", header="#CFE3F5", muted="#5A7184", border="#9DB8D2"),
    "Xanh lá": dict(bg="#EEF6EE", fg="#1B3A1B", panel="#FFFFFF", accent="#2E7D32", accent_fg="#FFFFFF",
                    select="#C8E6C9", header="#DCEDC8", muted="#5F7A5F", border="#A5C8A5"),
    "Cam ấm": dict(bg="#FFF6EC", fg="#3E2723", panel="#FFFFFF", accent="#D35400", accent_fg="#FFFFFF",
                   select="#FFE0B2", header="#FDE3C8", muted="#8D6E63", border="#E0B990"),
    "Hồng": dict(bg="#FDF0F5", fg="#4A1430", panel="#FFFFFF", accent="#AD1457", accent_fg="#FFFFFF",
                 select="#F8BBD0", header="#F8D7E3", muted="#8E5A72", border="#E3A9BF"),
    "Tím": dict(bg="#F4F0FA", fg="#2A1B47", panel="#FFFFFF", accent="#5E35B1", accent_fg="#FFFFFF",
                select="#D9CCF2", header="#E4DAF5", muted="#7461A0", border="#BFAEE0"),
    "Tương phản cao": dict(bg="#000000", fg="#FFFFFF", panel="#000000", accent="#FFD600", accent_fg="#000000",
                           select="#0050FF", header="#333333", muted="#E0E0E0", border="#FFFFFF"),
}
DEFAULT_THEME = "Sáng"


def resolve_colors(ui: dict) -> dict:
    base = dict(THEMES.get(ui.get("theme"), THEMES[DEFAULT_THEME]))
    for k, v in (ui.get("colors") or {}).items():
        if k in base and isinstance(v, str) and v.startswith("#") and len(v) in (4, 7):
            base[k] = v
    return base


def _shade(color: str, factor: float) -> str:
    c = color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    if factor < 1:
        r, g, b = (int(x * factor) for x in (r, g, b))
    else:
        r, g, b = (int(x + (255 - x) * (factor - 1)) for x in (r, g, b))
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"


def apply_theme(root, ui: dict) -> dict:
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import ttk
    c = resolve_colors(ui)
    size = int(ui.get("font_size", 10) or 10)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
        try:
            tkfont.nametofont(name).configure(size=size)
        except tk.TclError:
            pass
    style = ttk.Style(root)
    try:
        style.theme_use("clam")  # theme cho phép đổi màu đầy đủ trên mọi hệ điều hành
    except tk.TclError:
        pass
    bold = ("TkDefaultFont", size, "bold")
    style.configure(".", background=c["bg"], foreground=c["fg"], fieldbackground=c["panel"],
                    bordercolor=c["border"], lightcolor=c["bg"], darkcolor=c["border"],
                    troughcolor=c["header"], focuscolor=c["accent"], selectbackground=c["select"],
                    selectforeground=c["fg"], insertcolor=c["fg"], arrowcolor=c["fg"])
    style.configure("TFrame", background=c["bg"])
    style.configure("TLabel", background=c["bg"], foreground=c["fg"])
    style.configure("Hint.TLabel", background=c["bg"], foreground=c["muted"])
    style.configure("Accent.TLabel", background=c["bg"], foreground=c["accent"], font=bold)
    style.configure("Clock.TLabel", background=c["bg"], foreground=c["fg"], font=("TkDefaultFont", size + 1, "bold"))
    style.configure("Status.TLabel", background=c["header"], foreground=c["fg"], padding=(6, 2))
    style.configure("TLabelframe", background=c["bg"], bordercolor=c["border"])
    style.configure("TLabelframe.Label", background=c["bg"], foreground=c["accent"], font=bold)
    style.configure("TButton", background=c["header"], foreground=c["fg"], padding=(8, 3), bordercolor=c["border"])
    style.map("TButton", background=[("pressed", _shade(c["header"], 0.85)), ("active", c["select"])],
              foreground=[("disabled", c["muted"])])
    style.configure("Accent.TButton", background=c["accent"], foreground=c["accent_fg"], font=bold, padding=(10, 4))
    style.map("Accent.TButton", background=[("pressed", _shade(c["accent"], 0.75)),
                                            ("active", _shade(c["accent"], 1.25 if c["accent_fg"] == "#000000" else 0.85))],
              foreground=[("active", c["accent_fg"])])
    for w in ("TCheckbutton", "TRadiobutton"):
        style.configure(w, background=c["bg"], foreground=c["fg"], indicatorbackground=c["panel"],
                        indicatorforeground=c["accent"])
        style.map(w, background=[("active", c["bg"])], indicatorbackground=[("selected", c["panel"])])
    style.configure("TNotebook", background=c["bg"], bordercolor=c["border"], tabmargins=(2, 4, 2, 0))
    style.configure("TNotebook.Tab", background=c["header"], foreground=c["fg"], padding=(10, 4))
    style.map("TNotebook.Tab", background=[("selected", c["accent"]), ("active", c["select"])],
              foreground=[("selected", c["accent_fg"])], expand=[("selected", (1, 1, 1, 0))])
    style.configure("Treeview", background=c["panel"], fieldbackground=c["panel"], foreground=c["fg"],
                    bordercolor=c["border"], rowheight=int(size * 2.2))
    style.map("Treeview", background=[("selected", c["select"])], foreground=[("selected", c["fg"])])
    style.configure("Treeview.Heading", background=c["header"], foreground=c["fg"], font=bold,
                    bordercolor=c["border"])
    style.map("Treeview.Heading", background=[("active", c["select"])])
    for w in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(w, fieldbackground=c["panel"], foreground=c["fg"], background=c["header"],
                        insertcolor=c["fg"])
    style.map("TCombobox", fieldbackground=[("readonly", c["panel"])], foreground=[("readonly", c["fg"])],
              selectbackground=[("readonly", c["panel"])], selectforeground=[("readonly", c["fg"])])
    style.configure("TScrollbar", background=c["header"], troughcolor=c["bg"], bordercolor=c["border"])
    style.configure("TSeparator", background=c["border"])
    # ô số liệu (Tổng quan lãnh đạo)
    sc = status_colors(c)
    style.configure("Tile.TFrame", background=c["panel"], bordercolor=c["border"], relief="solid", borderwidth=1)
    style.configure("TileCap.TLabel", background=c["panel"], foreground=c["muted"])
    for name, col in (("TileNum", c["accent"]), ("TileBad", sc["bad"]), ("TileWarn", sc["warn"]),
                      ("TileGood", sc["good"])):
        style.configure(f"{name}.TLabel", background=c["panel"], foreground=col, font=("TkDefaultFont", size + 12, "bold"))
    style.configure("Bad.TLabel", background=c["bg"], foreground=sc["bad"], font=bold)

    # widget tk thuần (Text, Listbox, danh sách thả xuống của Combobox, cửa sổ con)
    root.option_add("*TCombobox*Listbox.background", c["panel"])
    root.option_add("*TCombobox*Listbox.foreground", c["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", c["select"])
    root.option_add("*TCombobox*Listbox.selectForeground", c["fg"])
    _recolor(root, c)
    return c


def status_colors(c: dict) -> dict:
    """Màu cảnh báo đọc rõ trên nền sáng lẫn nền tối."""
    dark = _luma(c["panel"]) < 0.45
    return {"bad": "#FF6B6B" if dark else "#C62828", "warn": "#FFB74D" if dark else "#E65100",
            "good": "#81C784" if dark else "#2E7D32"}


def _luma(hexcolor: str) -> float:
    h = hexcolor.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b


def style_tk_widget(w, c):
    import tkinter as tk
    if isinstance(w, (tk.Text, tk.Listbox)):
        w.configure(background=c["panel"], foreground=c["fg"], selectbackground=c["select"],
                    selectforeground=c["fg"], highlightbackground=c["border"], highlightcolor=c["accent"],
                    relief="flat", borderwidth=1)
        if isinstance(w, tk.Text):
            w.configure(insertbackground=c["fg"])
    elif isinstance(w, (tk.Tk, tk.Toplevel, tk.Canvas)):
        w.configure(background=c["bg"])


def _recolor(w, c):
    style_tk_widget(w, c)
    for child in w.winfo_children():
        _recolor(child, c)
