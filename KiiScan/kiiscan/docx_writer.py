"""Ghi file Word (.docx) tối giản, không cần thư viện ngoài."""
import zipfile
from xml.sax.saxutils import escape

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


class Docx:
    def __init__(self, font="Times New Roman", size_pt=13):
        self.body = []
        self.font = font
        self.size = size_pt * 2

    def _run(self, text, bold=False, italic=False, size=None, color=None):
        props = [f'<w:rFonts w:ascii="{self.font}" w:hAnsi="{self.font}" w:cs="{self.font}"/>']
        if bold:
            props.append("<w:b/>")
        if italic:
            props.append("<w:i/>")
        if color:
            props.append(f'<w:color w:val="{color}"/>')
        props.append(f'<w:sz w:val="{size or self.size}"/>')
        parts = str(text).split("\n")
        xml = []
        for i, p in enumerate(parts):
            if i:
                xml.append("<w:br/>")
            xml.append(f'<w:t xml:space="preserve">{escape(p)}</w:t>')
        return f"<w:r><w:rPr>{''.join(props)}</w:rPr>{''.join(xml)}</w:r>"

    def paragraph(self, text="", bold=False, italic=False, size=None, align=None,
                  space_after=120, runs=None, color=None):
        ppr = f'<w:spacing w:after="{space_after}"/>'
        if align:
            ppr += f'<w:jc w:val="{align}"/>'
        content = "".join(self._run(t, **kw) for t, kw in runs) if runs else \
            self._run(text, bold, italic, size, color)
        self.body.append(f"<w:p><w:pPr>{ppr}</w:pPr>{content}</w:p>")

    def heading(self, text, level=1):
        size = {0: 32, 1: 28, 2: 26, 3: 24}.get(level, 24)
        self.paragraph(text, bold=True, size=size, align="center" if level == 0 else None,
                       space_after=160, color="1F3864" if level else None)

    def bullet(self, text, checked=None):
        mark = "☐ " if checked is False else "☑ " if checked else "• "
        self.paragraph(mark + text, space_after=60)

    def table(self, rows, header=True, widths=None):
        if not rows:
            return
        cols = len(rows[0])
        grid = "".join(f'<w:gridCol w:w="{(widths or [9000 // cols] * cols)[i]}"/>' for i in range(cols))
        border = ('<w:tblBorders>' + "".join(
            f'<w:{b} w:val="single" w:sz="4" w:space="0" w:color="999999"/>'
            for b in ("top", "left", "bottom", "right", "insideH", "insideV")) + "</w:tblBorders>")
        xml = [f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/>{border}</w:tblPr><w:tblGrid>{grid}</w:tblGrid>']
        for r, row in enumerate(rows):
            xml.append("<w:tr>")
            for c, val in enumerate(row):
                shade = '<w:shd w:val="clear" w:color="auto" w:fill="D9E2F3"/>' if header and r == 0 else ""
                w = (widths or [9000 // cols] * cols)[c]
                xml.append(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shade}</w:tcPr>'
                           f'<w:p>{self._run(val, bold=header and r == 0, size=22)}</w:p></w:tc>')
            xml.append("</w:tr>")
        xml.append("</w:tbl>")
        self.body.append("".join(xml))
        self.paragraph("", space_after=60)

    def save(self, path):
        doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>'
               + "".join(self.body)
               + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                 '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1701" '
                 'w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>')
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", CONTENT_TYPES)
            z.writestr("_rels/.rels", RELS)
            z.writestr("word/document.xml", doc)
