"""Ghi file Excel (.xlsx) không cần thư viện ngoài: nhiều sheet, tiêu đề đậm, viền, xuống dòng,
cố định dòng tiêu đề, bộ lọc."""
import re
import zipfile
from xml.sax.saxutils import escape

_BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="4">
<font><sz val="11"/><name val="Calibri"/></font>
<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
<font><b/><sz val="15"/><color rgb="FF1F3864"/><name val="Calibri"/></font>
<font><b/><sz val="11"/><name val="Calibri"/></font>
</fonts>
<fills count="3">
<fill><patternFill patternType="none"/></fill>
<fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF{header}"/><bgColor indexed="64"/></patternFill></fill>
</fills>
<borders count="2">
<border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFB0B0B0"/></left><right style="thin"><color rgb="FFB0B0B0"/></right><top style="thin"><color rgb="FFB0B0B0"/></top><bottom style="thin"><color rgb="FFB0B0B0"/></bottom><diagonal/></border>
</borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="6">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="top"/></xf>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""

S_HEADER, S_CELL, S_TITLE, S_BOLD, S_NUM = 1, 2, 3, 4, 5


def col_letter(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def safe_sheet_name(name: str, used: set) -> str:
    n = re.sub(r"[\[\]:*?/\\]", "_", name)[:31] or "Sheet"
    base, k = n, 2
    while n.lower() in used:
        n = f"{base[:28]}_{k}"
        k += 1
    used.add(n.lower())
    return n


class Sheet:
    def __init__(self, name):
        self.name = name
        self.rows = []          # list[(cells, style_or_None)]
        self.widths = {}
        self.freeze_row = 0
        self.filter_range = None
        self.merges = []

    def add_row(self, values, style=None):
        self.rows.append((list(values), style))
        return len(self.rows)

    def add_table(self, header, rows, widths=None, autofilter=True, freeze=True):
        start = len(self.rows) + 1
        self.add_row(header, S_HEADER)
        for r in rows:
            self.add_row(r, S_CELL)
        if widths:
            for i, w in enumerate(widths):
                self.widths[i] = w
        if freeze and not self.freeze_row:
            self.freeze_row = start
        if autofilter and rows and not self.filter_range:
            self.filter_range = f"A{start}:{col_letter(len(header) - 1)}{start + len(rows)}"

    def _xml(self):
        out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
               'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
               '<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>']
        if self.freeze_row:
            out.append('<sheetViews><sheetView workbookViewId="0"><pane ySplit="%d" topLeftCell="A%d" '
                       'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
                       % (self.freeze_row, self.freeze_row + 1))
        if self.widths:
            out.append("<cols>" + "".join(
                f'<col min="{i + 1}" max="{i + 1}" width="{w:.1f}" customWidth="1"/>'
                for i, w in sorted(self.widths.items())) + "</cols>")
        out.append("<sheetData>")
        for r, (cells, style) in enumerate(self.rows, 1):
            out.append(f'<row r="{r}">')
            for c, v in enumerate(cells):
                ref = f"{col_letter(c)}{r}"
                st = style
                if isinstance(v, bool):
                    v = "Có" if v else ""
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    st = S_NUM if style == S_CELL else style
                    sa = f' s="{st}"' if st else ""
                    out.append(f'<c r="{ref}"{sa}><v>{v}</v></c>')
                else:
                    text = _BAD.sub("", "" if v is None else str(v))[:32000]
                    sa = f' s="{st}"' if st else ""
                    out.append(f'<c r="{ref}" t="inlineStr"{sa}><is><t xml:space="preserve">'
                               f'{escape(text)}</t></is></c>')
            out.append("</row>")
        out.append("</sheetData>")
        if self.filter_range:
            out.append(f'<autoFilter ref="{self.filter_range}"/>')
        if self.merges:
            out.append(f'<mergeCells count="{len(self.merges)}">' +
                       "".join(f'<mergeCell ref="{m}"/>' for m in self.merges) + "</mergeCells>")
        out.append('<pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>'
                   '<pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0"/></worksheet>')
        return "".join(out)


class Workbook:
    def __init__(self, header_color="1F3864"):
        self.sheets = []
        self._used = set()
        self.header_color = header_color.lstrip("#").upper()[-6:] or "1F3864"

    def add_sheet(self, name) -> Sheet:
        s = Sheet(safe_sheet_name(name, self._used))
        self.sheets.append(s)
        return s

    def save(self, path):
        if not self.sheets:
            self.add_sheet("Sheet1")
        n = len(self.sheets)
        ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
              '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
              + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                        for i in range(1, n + 1)) + "</Types>")
        rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                "</Relationships>")
        wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
              'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
              + "".join(f'<sheet name="{escape(s.name, {chr(34): "&quot;"})}" sheetId="{i}" r:id="rId{i}"/>'
                        for i, s in enumerate(self.sheets, 1)) + "</sheets>")
        names = []
        for i, s in enumerate(self.sheets):
            if s.filter_range:
                ref = s.filter_range.split(":")
                a = re.match(r"([A-Z]+)(\d+)", ref[0])
                b = re.match(r"([A-Z]+)(\d+)", ref[1])
                qn = s.name.replace("'", "''")
                names.append(f'<definedName name="_xlnm._FilterDatabase" localSheetId="{i}" hidden="1">'
                             f"'{escape(qn)}'!${a.group(1)}${a.group(2)}:${b.group(1)}${b.group(2)}</definedName>")
        if names:
            wb += "<definedNames>" + "".join(names) + "</definedNames>"
        wb += "</workbook>"
        wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                  '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                  + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
                            for i in range(1, n + 1))
                  + f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                  "</Relationships>")
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", ct)
            z.writestr("_rels/.rels", rels)
            z.writestr("xl/workbook.xml", wb)
            z.writestr("xl/_rels/workbook.xml.rels", wbrels)
            z.writestr("xl/styles.xml", STYLES.replace("{header}", self.header_color))
            for i, s in enumerate(self.sheets, 1):
                z.writestr(f"xl/worksheets/sheet{i}.xml", s._xml())
