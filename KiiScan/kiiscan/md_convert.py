"""Chuyển Markdown đơn giản (do mẫu sinh ra) sang HTML / Word / văn bản thuần."""
import html
import re

from .docx_writer import Docx

CSS = """body{font-family:'Segoe UI',Arial,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;
color:#222;line-height:1.5}h1{text-align:center;color:#1F3864;text-transform:uppercase}
h2{color:#1F3864;border-bottom:2px solid #D9E2F3;padding-bottom:4px;margin-top:28px}
h3{color:#2F5496}table{border-collapse:collapse;margin:8px 0 16px;min-width:50%}
th,td{border:1px solid #bbb;padding:5px 10px;text-align:left;vertical-align:top}
th{background:#D9E2F3}tr:nth-child(even) td{background:#f7f9fc}
ul{margin:4px 0 12px}li{margin:2px 0}.done{color:#888;text-decoration:line-through}
@media print{body{margin:0}}"""


def _inline_html(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", s)
    return s


def _cells(line):
    parts = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return [c.strip().replace("\\|", "|") for c in parts]


def _is_sep(line):
    return bool(re.match(r"^\|?\s*:?-{2,}", line.strip())) and set(line.strip()) <= set("|-: ")


def to_html(md: str, title: str = "") -> str:
    out, in_ul, table = [], False, None

    def close():
        nonlocal in_ul, table
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if table is not None:
            out.append(_table_html(table))
            table = None

    for line in md.splitlines():
        st = line.strip()
        if st.startswith("|"):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if table is None:
                table = []
            if not _is_sep(st):
                table.append(_cells(st))
            continue
        if table is not None:
            out.append(_table_html(table))
            table = None
        m = re.match(r"^(#{1,4})\s+(.*)", st)
        if m:
            close()
            lv = len(m.group(1))
            out.append(f"<h{lv}>{_inline_html(m.group(2))}</h{lv}>")
        elif re.match(r"^[-*•]\s+", st):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            item = re.sub(r"^[-*•]\s+", "", st)
            cls = ""
            if item.startswith(("[ ]", "[x]", "[X]")):
                done = item[1] in "xX"
                cls = ' class="done"' if done else ""
                item = ("☑ " if done else "☐ ") + item[3:].strip()
            out.append(f"<li{cls}>{_inline_html(item)}</li>")
        elif not st:
            close()
        else:
            close()
            out.append(f"<p>{_inline_html(st)}</p>")
    close()
    return (f'<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">'
            f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body>"
            + "\n".join(out) + "</body></html>")


def _table_html(rows):
    if not rows:
        return ""
    h = "<table><tr>" + "".join(f"<th>{_inline_html(c)}</th>" for c in rows[0]) + "</tr>"
    for r in rows[1:]:
        h += "<tr>" + "".join(f"<td>{_inline_html(c)}</td>" for c in r) + "</tr>"
    return h + "</table>"


def _plain(s: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*|\*(.+?)\*", lambda m: m.group(1) or m.group(2), s)


def to_docx(md: str, path: str) -> None:
    doc = Docx()
    table = None
    for line in md.splitlines() + [""]:
        st = line.strip()
        if st.startswith("|"):
            if table is None:
                table = []
            if not _is_sep(st):
                table.append([_plain(c) for c in _cells(st)])
            continue
        if table is not None:
            cols = max(len(r) for r in table)
            table = [r + [""] * (cols - len(r)) for r in table]
            doc.table(table)
            table = None
        m = re.match(r"^(#{1,4})\s+(.*)", st)
        if m:
            lv = len(m.group(1))
            doc.heading(_plain(m.group(2)), 0 if lv == 1 else lv - 1)
        elif re.match(r"^[-*•]\s+", st):
            item = re.sub(r"^[-*•]\s+", "", st)
            if item.startswith(("[ ]", "[x]", "[X]")):
                doc.bullet(_plain(item[3:].strip()), checked=item[1] in "xX")
            else:
                doc.bullet(_plain(item))
        elif st:
            bold = st.startswith("**") and st.endswith("**")
            if not bold and "**" in st:
                runs = []
                for i, part in enumerate(re.split(r"\*\*", st)):
                    if part:
                        runs.append((part, {"bold": i % 2 == 1}))
                doc.paragraph(runs=runs, space_after=60)
            else:
                doc.paragraph(_plain(st), bold=bold, space_after=60)
    doc.save(path)


def to_text(md: str) -> str:
    lines = []
    for line in md.splitlines():
        if _is_sep(line.strip()) and line.strip().startswith("|"):
            continue
        line = re.sub(r"^#{1,4}\s+", "", line)
        lines.append(_plain(line))
    return "\n".join(lines)
