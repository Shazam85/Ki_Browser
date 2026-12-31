"""Xuất PDF có tiếng Việt.

Cách 1 (khuyên dùng, offline): thư viện fpdf2 + phông chữ có sẵn trong máy (Arial / Times New Roman
trên Windows, DejaVu trên Linux).
Cách 2 (dự phòng): chuyển file Word vừa tạo sang PDF bằng Microsoft Word hoặc LibreOffice.
"""
import logging
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime

log = logging.getLogger("kiiscan")

FONT_SETS = [
    # (thường, đậm, nghiêng, đậm nghiêng)
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\ariali.ttf", r"C:\Windows\Fonts\arialbi.ttf"),
    (r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\timesbd.ttf", r"C:\Windows\Fonts\timesi.ttf", r"C:\Windows\Fonts\timesbi.ttf"),
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\segoeuii.ttf", r"C:\Windows\Fonts\segoeuiz.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
     "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-BoldItalic.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
     "/System/Library/Fonts/Supplemental/Arial Italic.ttf", "/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf"),
]


def find_fonts(custom: str = "") -> tuple | None:
    if custom and os.path.exists(custom):
        base, ext = os.path.splitext(custom)
        cands = [custom] + [base + s + ext for s in ("bd", "i", "bi")]
        return tuple(c if os.path.exists(c) else custom for c in cands)
    windir = os.environ.get("WINDIR", r"C:\Windows")
    for fs in FONT_SETS:
        fs = tuple(f.replace(r"C:\Windows", windir) for f in fs)
        if os.path.exists(fs[0]):
            return tuple(f if os.path.exists(f) else fs[0] for f in fs)
    return None


def fpdf_available() -> bool:
    try:
        import fpdf  # noqa: F401
        return True
    except ImportError:
        return False


def _hex(c, default=(31, 56, 100)):
    c = (c or "").lstrip("#")
    if len(c) == 6:
        try:
            return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            pass
    return default


def _cells(line):
    parts = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return [p.strip().replace("\\|", "|") for p in parts]


def _is_sep(line):
    s = line.strip()
    return s.startswith("|") and set(s) <= set("|-: ") and "--" in s


def _fpdf_md(s):
    """Markdown của fpdf2: **đậm**, __nghiêng__; "--" là gạch chân nên phải tránh."""
    s = s.replace("--", "–")
    return re.sub(r"(?<!\*)\*(?!\s|\*)(.+?)(?<!\s)\*(?!\*)", r"__\1__", s)


def _strip_md(s):
    return re.sub(r"\*\*(.+?)\*\*|\*(.+?)\*", lambda m: m.group(1) or m.group(2), s)


def md_to_pdf(md: str, path: str, title: str = "", options: dict | None = None) -> str:
    """Tạo PDF từ Markdown đơn giản (tiêu đề, đoạn, danh sách, bảng). Trả về cách đã dùng."""
    options = options or {}
    from fpdf import FPDF
    from fpdf.fonts import FontFace

    fonts = find_fonts(options.get("font", ""))
    if not fonts:
        raise RuntimeError("Không tìm thấy phông chữ tiếng Việt (Arial/Times/DejaVu). "
                           "Hãy chỉ định file .ttf trong Cài đặt → Phông PDF.")
    accent = _hex(options.get("accent"))
    head_fill = _hex(options.get("header_fill"), (217, 226, 243))
    orientation = options.get("orientation", "P")

    class PDF(FPDF):
        def footer(self):
            self.set_y(-12)
            self.set_font("VN", "I", 8)
            self.set_text_color(120, 120, 120)
            self.cell(0, 6, f"{title}  —  Trang {self.page_no()}/{{nb}}  —  "
                            f"lập lúc {datetime.now():%d/%m/%Y %H:%M}", align="C")

    pdf = PDF(orientation=orientation, unit="mm", format="A4")
    pdf.set_title(title)
    pdf.set_author(options.get("author", "") or "KiiScan")
    pdf.set_creator("KiiScan")
    for style, f in zip(("", "B", "I", "BI"), fonts):
        pdf.add_font("VN", style, f)
    pdf.set_auto_page_break(True, margin=15)
    pdf.set_margins(15, 14, 15)
    pdf.add_page()
    base = float(options.get("font_size", 10))
    pdf.set_font("VN", "", base)
    lh = base * 0.5

    lines = md.splitlines() + [""]
    i = 0
    while i < len(lines):
        st = lines[i].strip()
        if st.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not _is_sep(lines[i]):
                    rows.append([_strip_md(c) for c in _cells(lines[i])])
                i += 1
            _table(pdf, rows, base, head_fill, accent, options.get("col_weights"), FontFace)
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", st)
        if m:
            lv = len(m.group(1))
            size = {1: base + 7, 2: base + 3, 3: base + 1.5}.get(lv, base + 1)
            pdf.ln(1 if lv > 1 else 0)
            pdf.set_font("VN", "B", size)
            pdf.set_text_color(*(accent if lv > 1 else (20, 20, 20)))
            pdf.multi_cell(0, size * 0.55, _strip_md(m.group(2)), align="C" if lv == 1 else "L",
                           new_x="LMARGIN", new_y="NEXT")
            if lv == 2:
                pdf.set_draw_color(*head_fill)
                pdf.set_line_width(0.6)
                pdf.line(pdf.l_margin, pdf.get_y() + 0.5, pdf.w - pdf.r_margin, pdf.get_y() + 0.5)
            pdf.ln(2)
            pdf.set_text_color(0, 0, 0)
            pdf.set_font("VN", "", base)
        elif re.match(r"^[-*•]\s+", st):
            item = re.sub(r"^[-*•]\s+", "", st)
            if item.startswith(("[ ]", "[x]", "[X]")):
                item = ("[x] " if item[1] in "xX" else "[  ] ") + item[3:].strip()
            else:
                item = "•  " + item
            pdf.set_x(pdf.l_margin + 4)
            pdf.multi_cell(0, lh + 0.6, _fpdf_md(item), markdown=True, new_x="LMARGIN", new_y="NEXT")
        elif st:
            pdf.multi_cell(0, lh + 0.8, _fpdf_md(st), markdown=True, new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.ln(lh * 0.6)
        i += 1
    pdf.output(path)
    return "fpdf2"


def _table(pdf, rows, base, head_fill, accent, weights, FontFace):
    if not rows:
        return
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    w = None
    if weights and weights.get("header") == rows[0] and len(weights["weights"]) == ncol:
        w = tuple(weights["weights"])
    elif ncol == 2:
        w = (3, 1)
    size = base - 1 if ncol <= 6 else base - 2
    pdf.set_font("VN", "", size)
    style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=accent)
    kw = dict(text_align="LEFT", line_height=size * 0.5, headings_style=style,
              cell_fill_color=(247, 249, 252), cell_fill_mode="ROWS", padding=1.2)
    if ncol <= 3:
        kw["width"] = (pdf.w - pdf.l_margin - pdf.r_margin) * (0.6 if ncol == 2 else 0.85)
        kw["align"] = "LEFT"
    if w:
        kw["col_widths"] = w
    with pdf.table(**kw) as t:
        for r in rows:
            row = t.row()
            for c in r:
                row.cell(c)
    pdf.ln(3)
    pdf.set_font("VN", "", base)


# ------------------------------------------------------------------- dự phòng: Word / LibreOffice
def docx_to_pdf(docx_path: str, pdf_path: str) -> str:
    if os.name == "nt":
        ps = ("$w = New-Object -ComObject Word.Application; $w.Visible = $false; "
              f"$d = $w.Documents.Open('{docx_path}', $false, $true); "
              f"$d.SaveAs([ref]'{pdf_path}', [ref]17); $d.Close(); $w.Quit()")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                           timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode == 0 and os.path.exists(pdf_path):
            return "Microsoft Word"
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice and os.name == "nt":
        for p in (r"C:\Program Files\LibreOffice\program\soffice.exe",
                  r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
            if os.path.exists(p):
                soffice = p
    if soffice:
        outdir = os.path.dirname(pdf_path)
        subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", outdir, docx_path],
                       capture_output=True, timeout=180)
        produced = os.path.splitext(docx_path)[0] + ".pdf"
        if os.path.exists(produced):
            if os.path.abspath(produced) != os.path.abspath(pdf_path):
                os.replace(produced, pdf_path)
            return "LibreOffice"
    raise RuntimeError("Không tạo được PDF: hãy cài thư viện fpdf2 (pip install fpdf2), "
                       "hoặc Microsoft Word / LibreOffice.")


def write_pdf(md: str, path: str, title: str, options: dict, docx_maker=None) -> str:
    if fpdf_available():
        try:
            return md_to_pdf(md, path, title, options)
        except Exception as e:
            log.warning("fpdf2 lỗi (%s) — thử cách dự phòng", e)
            if not docx_maker:
                raise
    if docx_maker is None:
        raise RuntimeError("Thiếu thư viện fpdf2 để xuất PDF")
    tmp_docx = os.path.splitext(path)[0] + "._tam_.docx"
    docx_maker(tmp_docx)
    try:
        return docx_to_pdf(tmp_docx, path)
    finally:
        try:
            os.remove(tmp_docx)
        except OSError:
            pass


if __name__ == "__main__":  # thử nhanh: python -m kiiscan.pdf_writer out.pdf
    md_to_pdf("# Thử PDF tiếng Việt\n\n| Cột | Giá trị |\n|---|---|\n| Tuần | 51 |\n\n- Mục **đậm**",
              sys.argv[1] if len(sys.argv) > 1 else "thu.pdf", "Thử")
