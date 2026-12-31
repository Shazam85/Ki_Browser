"""Đọc bảng từ file Excel .xlsx (thư viện chuẩn) hoặc .csv — dùng để nhập danh sách hồ sơ."""
import csv
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, timedelta

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _col_index(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _date_styles(z) -> set:
    """Chỉ số style (s=) có định dạng ngày, để đổi số seri Excel -> dd/mm/yyyy."""
    try:
        root = ET.fromstring(z.read("xl/styles.xml"))
    except KeyError:
        return set()
    custom = {}
    nf = root.find(_NS + "numFmts")
    if nf is not None:
        for f in nf:
            custom[int(f.get("numFmtId"))] = f.get("formatCode", "").lower()
    out = set()
    xfs = root.find(_NS + "cellXfs")
    for i, xf in enumerate(xfs if xfs is not None else []):
        fid = int(xf.get("numFmtId", 0))
        code = custom.get(fid, "")
        if 14 <= fid <= 22 or 45 <= fid <= 47 or (code and re.search(r"[dy]", code) and "h" not in code[:2]):
            out.add(i)
    return out


def read_xlsx(path: str, sheet: int = 0) -> list:
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(_NS + "si"):
                shared.append("".join(t.text or "" for t in si.iter(_NS + "t")))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        sheets = list(wb.iter(_NS + "sheet"))
        rid = sheets[min(sheet, len(sheets) - 1)].get(_RNS + "id")
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels if r.get("Id") == rid)
        target = target.lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        dstyles = _date_styles(z)
        root = ET.fromstring(z.read(target))
    rows = []
    for row in root.iter(_NS + "row"):
        vals = {}
        for c in row.iter(_NS + "c"):
            ref, t, s = c.get("r", "A1"), c.get("t"), c.get("s")
            v = c.find(_NS + "v")
            if t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(_NS + "t"))
            elif v is None:
                continue
            elif t == "s":
                val = shared[int(v.text)]
            elif t in ("str", "b", "e"):
                val = v.text or ""
            else:
                val = v.text or ""
                if s is not None and int(s) in dstyles:
                    try:
                        val = (date(1899, 12, 30) + timedelta(days=int(float(val)))).strftime("%d/%m/%Y")
                    except ValueError:
                        pass
                elif re.fullmatch(r"-?\d+\.0", val):
                    val = val[:-2]
            vals[_col_index(ref)] = val.strip()
        if vals:
            rows.append([vals.get(i, "") for i in range(max(vals) + 1)])
    return rows


def read_table(path: str) -> list:
    if path.lower().endswith(".csv"):
        with open(path, encoding="utf-8-sig", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            return [[c.strip() for c in r] for r in csv.reader(f, dialect) if any(c.strip() for c in r)]
    return read_xlsx(path)
