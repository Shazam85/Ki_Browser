"""Đọc nội dung văn bản từ file (không cần thư viện ngoài cho docx/xlsx/pptx/odt).

PDF: cần cài `pypdf` (tùy chọn). File .doc/.xls dạng cũ: trích chuỗi ký tự gần đúng.
"""
import html
import os
import re
import zipfile
import xml.etree.ElementTree as ET

TEXT_EXT = {
    ".txt", ".md", ".markdown", ".csv", ".tsv", ".log", ".json", ".xml", ".yaml", ".yml",
    ".ini", ".cfg", ".conf", ".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".cs",
    ".go", ".rs", ".php", ".rb", ".sql", ".sh", ".bat", ".ps1", ".dart", ".kt", ".swift",
    ".css", ".scss", ".tex", ".srt", ".vtt",
}
HTML_EXT = {".html", ".htm", ".xhtml"}
OFFICE_EXT = {".docx", ".docm", ".dotx", ".xlsx", ".xlsm", ".pptx", ".pptm",
              ".odt", ".ods", ".odp"}
SUPPORTED = TEXT_EXT | HTML_EXT | OFFICE_EXT | {".pdf", ".rtf", ".doc", ".xls", ".ppt", ".eml"}

FILE_TYPES = {
    ".doc": "Word", ".docx": "Word", ".docm": "Word", ".dotx": "Word", ".odt": "Văn bản ODT",
    ".xls": "Excel", ".xlsx": "Excel", ".xlsm": "Excel", ".ods": "Bảng tính ODS", ".csv": "CSV",
    ".ppt": "PowerPoint", ".pptx": "PowerPoint", ".odp": "Trình chiếu ODP",
    ".pdf": "PDF", ".txt": "Văn bản", ".md": "Markdown", ".rtf": "RTF", ".eml": "Email",
    ".jpg": "Ảnh", ".jpeg": "Ảnh", ".png": "Ảnh", ".gif": "Ảnh", ".bmp": "Ảnh", ".webp": "Ảnh",
    ".mp4": "Video", ".mov": "Video", ".avi": "Video", ".mkv": "Video",
    ".mp3": "Âm thanh", ".wav": "Âm thanh", ".zip": "Nén", ".rar": "Nén", ".7z": "Nén",
    ".dwg": "Bản vẽ CAD", ".dxf": "Bản vẽ CAD", ".exe": "Chương trình", ".msi": "Bộ cài",
    ".html": "Web", ".htm": "Web", ".py": "Mã nguồn", ".js": "Mã nguồn", ".json": "Dữ liệu",
}


def file_type_label(ext: str) -> str:
    ext = ext.lower()
    return FILE_TYPES.get(ext) or (ext[1:].upper() if ext else "Không rõ")


def can_extract(ext: str) -> bool:
    return ext.lower() in SUPPORTED


def decode_bytes(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", "replace")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    for enc in ("utf-8", "cp1258", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", "replace")


def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _xml_text(data: bytes, para_tags=("p",), odf=False) -> str:
    """Lấy chữ trong XML Office theo từng đoạn (<w:p>, <a:p>, <text:p>, <text:h>)."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return re.sub(r"<[^>]+>", " ", decode_bytes(data))
    out = []
    for el in root.iter():
        if _local(el.tag) not in para_tags:
            continue
        if odf:
            line = "".join(el.itertext())
        else:
            buf = []
            for t in el.iter():
                name = _local(t.tag)
                if name == "t" and t.text:
                    buf.append(t.text)
                elif name == "tab":
                    buf.append("\t")
                elif name in ("br", "cr"):
                    buf.append(" ")
            line = "".join(buf)
        line = line.strip()
        if line and (not out or out[-1] != line):
            out.append(line)
    return "\n".join(out)


def _read_docx(path):
    with zipfile.ZipFile(path) as z:
        parts = ["word/document.xml"] + sorted(
            n for n in z.namelist() if re.match(r"word/(header|footer|footnotes)\d*\.xml", n))
        return "\n".join(_xml_text(z.read(p)) for p in parts if p in z.namelist())


def _read_pptx(path):
    with zipfile.ZipFile(path) as z:
        slides = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                        key=lambda n: int(re.findall(r"\d+", n)[-1]))
        out = []
        for i, s in enumerate(slides, 1):
            txt = _xml_text(z.read(s))
            if txt.strip():
                out.append(f"[Trang {i}] {txt}")
        return "\n".join(out)


def _read_xlsx(path, max_cells=20000):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root:
                shared.append("".join(t.text or "" for t in si.iter() if t.tag.endswith("}t")))
        sheet_names = []
        if "xl/workbook.xml" in names:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            sheet_names = [s.get("name") for s in wb.iter() if s.tag.endswith("}sheet")]
        sheets = sorted((n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n)),
                        key=lambda n: int(re.findall(r"\d+", n)[-1]))
        out, cells = [], 0
        for idx, sh in enumerate(sheets):
            title = sheet_names[idx] if idx < len(sheet_names) else f"Sheet{idx + 1}"
            out.append(f"[Bảng {title}]")
            root = ET.fromstring(z.read(sh))
            for row in root.iter():
                if not row.tag.endswith("}row"):
                    continue
                vals = []
                for c in row:
                    if not c.tag.endswith("}c"):
                        continue
                    t = c.get("t")
                    v = next((x.text for x in c if x.tag.endswith("}v")), None)
                    if t == "s" and v is not None and v.isdigit() and int(v) < len(shared):
                        vals.append(shared[int(v)])
                    elif t == "inlineStr":
                        vals.append("".join(x.text or "" for x in c.iter() if x.tag.endswith("}t")))
                    elif v is not None:
                        vals.append(v)
                    cells += 1
                if vals:
                    out.append(" | ".join(vals))
                if cells > max_cells:
                    out.append("…")
                    return "\n".join(out)
        return "\n".join(out)


def _read_odf(path):
    with zipfile.ZipFile(path) as z:
        return _xml_text(z.read("content.xml"), para_tags=("p", "h"), odf=True)


def _read_pdf(path, max_chars):
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except ImportError:
            raise RuntimeError("Cần cài thư viện pypdf để đọc PDF: pip install pypdf")
    reader = PdfReader(path)
    out, n = [], 0
    for page in reader.pages:
        t = page.extract_text() or ""
        out.append(t)
        n += len(t)
        if n > max_chars:
            break
    return "\n".join(out)


def _read_rtf(data: str) -> str:
    data = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m.group(1)).decode("cp1252"), data)
    data = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m.group(1)) % 65536), data)
    data = re.sub(r"\\par[d]?", "\n", data)
    data = re.sub(r"\{\\\*[^{}]*\}", "", data)
    data = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", data)
    return data.replace("{", "").replace("}", "")


def _strip_html(s: str) -> str:
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h\d>|</li>|</tr>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return html.unescape(s)


def _binary_strings(data: bytes) -> str:
    """Trích chuỗi chữ từ file nhị phân cũ (.doc/.xls/.ppt) — gần đúng."""
    txt = data.decode("utf-16-le", "ignore")
    parts = re.findall(r"[\wÀ-ỹ][\w\sÀ-ỹ.,;:!?()%/\-]{20,}", txt)
    if not parts:
        parts = re.findall(rb"[\x20-\x7e]{20,}", data)
        parts = [p.decode("ascii") for p in parts]
    return "\n".join(parts)


def extract_text(path: str, max_chars: int = 200000) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in TEXT_EXT:
        with open(path, "rb") as f:
            text = decode_bytes(f.read(max_chars * 4))
    elif ext in HTML_EXT:
        with open(path, "rb") as f:
            text = _strip_html(decode_bytes(f.read(max_chars * 6)))
    elif ext in (".docx", ".docm", ".dotx"):
        text = _read_docx(path)
    elif ext in (".pptx", ".pptm"):
        text = _read_pptx(path)
    elif ext in (".xlsx", ".xlsm"):
        text = _read_xlsx(path)
    elif ext in (".odt", ".ods", ".odp"):
        text = _read_odf(path)
    elif ext == ".pdf":
        text = _read_pdf(path, max_chars)
    elif ext == ".rtf":
        with open(path, "rb") as f:
            text = _read_rtf(decode_bytes(f.read(max_chars * 4)))
    elif ext == ".eml":
        import email
        from email import policy
        with open(path, "rb") as f:
            msg = email.message_from_binary_file(f, policy=policy.default)
        body = msg.get_body(preferencelist=("plain", "html"))
        content = body.get_content() if body else ""
        if body is not None and body.get_content_type() == "text/html":
            content = _strip_html(content)
        text = f"Tiêu đề: {msg.get('subject', '')}\nTừ: {msg.get('from', '')}\n{content}"
    elif ext in (".doc", ".xls", ".ppt"):
        with open(path, "rb") as f:
            text = _binary_strings(f.read(8 * 1024 * 1024))
    else:
        return ""
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text[:max_chars]


# ---------------------------------------------------------------- siêu dữ liệu (metadata)
FILE_TYPES.update({".xlsb": "Excel", ".xltx": "Excel", ".xltm": "Excel", ".dot": "Word",
                   ".dotm": "Word", ".tif": "Ảnh", ".tiff": "Ảnh", ".heic": "Ảnh", ".heif": "Ảnh",
                   ".svg": "Ảnh", ".ico": "Ảnh", ".jfif": "Ảnh"})


def _office_props(z: zipfile.ZipFile) -> dict:
    out = {}
    names = z.namelist()
    if "docProps/core.xml" in names:
        try:
            root = ET.fromstring(z.read("docProps/core.xml"))
            for el in root:
                tag = _local(el.tag)
                if tag == "title" and (el.text or "").strip():
                    out["tieu_de_tl"] = el.text.strip()
                elif tag == "creator" and (el.text or "").strip():
                    out["tac_gia"] = el.text.strip()
        except ET.ParseError:
            pass
    if "docProps/app.xml" in names:
        try:
            root = ET.fromstring(z.read("docProps/app.xml"))
            for el in root:
                if _local(el.tag) in ("Pages", "Slides") and (el.text or "").isdigit():
                    out["so_trang"] = f"{el.text} trang"
        except ET.ParseError:
            pass
    return out


def extract_meta(path: str) -> dict:
    """Số trang / sheet, tác giả, tiêu đề; với ảnh: kích thước, ngày chụp, thiết bị."""
    ext = os.path.splitext(path)[1].lower()
    meta = {}
    try:
        if ext in (".docx", ".docm", ".dotx", ".dotm", ".pptx", ".pptm"):
            with zipfile.ZipFile(path) as z:
                meta.update(_office_props(z))
        elif ext in (".xlsx", ".xlsm", ".xltx", ".xltm"):
            with zipfile.ZipFile(path) as z:
                meta.update(_office_props(z))
                if "xl/workbook.xml" in z.namelist():
                    wb = ET.fromstring(z.read("xl/workbook.xml"))
                    n = sum(1 for s in wb.iter() if _local(s.tag) == "sheet")
                    meta["so_trang"] = f"{n} sheet"
        elif ext == ".pdf":
            try:
                from pypdf import PdfReader  # type: ignore
                r = PdfReader(path)
                meta["so_trang"] = f"{len(r.pages)} trang"
                info = r.metadata or {}
                if info.get("/Title"):
                    meta["tieu_de_tl"] = str(info.get("/Title"))
                if info.get("/Author"):
                    meta["tac_gia"] = str(info.get("/Author"))
            except ImportError:
                pass
        else:
            from .filetypes import IMAGE_EXT
            if ext in IMAGE_EXT:
                from .imageinfo import image_info
                im = image_info(path)
                if im.get("width"):
                    meta["kich_thuoc_anh"] = f"{im['width']}×{im['height']} px"
                if im.get("taken"):
                    meta["ngay_chup"] = im["taken"]
                if im.get("camera"):
                    meta["thiet_bi"] = im["camera"]
                meta["_image"] = im
    except Exception as e:  # file hỏng / đang khóa
        meta["_error"] = str(e)
    return meta
