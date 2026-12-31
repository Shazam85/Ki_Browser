"""Quản lý hồ sơ cấp phép / thủ tục hành chính đa lĩnh vực.

Tiếp nhận -> thẩm định -> (chờ bổ sung) -> trình ký -> cấp phép / từ chối.
Hạn xử lý tính theo NGÀY LÀM VIỆC (trừ T7, CN, lễ, Tết — xem ngaylamviec.py); thời gian chờ
doanh nghiệp bổ sung hồ sơ không tính vào hạn (tùy chọn). Mọi thay đổi được ghi nhật ký (truy vết).
"""
import json
import os
import time
from collections import OrderedDict
from datetime import date, datetime

from .hanhchinh import fold
from .ngaylamviec import Calendar

TRANG_THAI = ["Mới tiếp nhận", "Đang thẩm định", "Chờ bổ sung", "Trình ký", "Đã cấp phép", "Từ chối", "Rút hồ sơ"]
DONE = {"Đã cấp phép", "Từ chối", "Rút hồ sơ"}
KENH = ["Trực tiếp", "Trực tuyến", "Bưu chính", "Liên thông"]
UU_TIEN = ["Thường", "Khẩn", "Hỏa tốc"]

# khóa: (nhãn, độ rộng, bí danh tiêu đề cột khi nhập Excel — viết không dấu)
FIELDS = OrderedDict([
    ("ma_ho_so", ("Mã hồ sơ", 1.3, ["ma ho so", "so ho so", "ma hs", "so hs", "so bien nhan", "ma"])),
    ("doanh_nghiep", ("Tổ chức / Doanh nghiệp", 2.4, ["ten doanh nghiep", "doanh nghiep", "ten to chuc", "to chuc",
                                                     "nha dau tu", "chu ho so", "nguoi nop", "ten"])),
    ("ma_so_dn", ("Mã số DN / MST", 1.2, ["ma so doanh nghiep", "ma so thue", "ma so dn", "msdn", "mst"])),
    ("linh_vuc", ("Lĩnh vực", 1.5, ["linh vuc"])),
    ("thu_tuc", ("Thủ tục", 2.4, ["ten thu tuc", "thu tuc hanh chinh", "thu tuc", "loai thu tuc", "noi dung"])),
    ("kenh", ("Kênh nộp", 0.9, ["kenh tiep nhan", "hinh thuc nop", "kenh"])),
    ("uu_tien", ("Ưu tiên", 0.7, ["do khan", "uu tien"])),
    ("ngay_nhan", ("Ngày nhận", 1.0, ["ngay tiep nhan", "ngay nhan", "ngay nop"])),
    ("so_ngay", ("Thời hạn (ngày LV)", 0.8, ["thoi han giai quyet", "so ngay xu ly", "thoi han", "so ngay"])),
    ("han_xl", ("Hạn xử lý", 1.0, ["han giai quyet", "han xu ly", "ngay hen tra", "hen tra", "han"])),
    ("trang_thai", ("Trạng thái", 1.2, ["trang thai", "tinh trang"])),
    ("can_bo", ("Cán bộ thụ lý", 1.3, ["can bo thu ly", "can bo", "nguoi xu ly", "chuyen vien", "thu ly"])),
    ("ngay_hoan_thanh", ("Ngày hoàn thành", 1.0, ["ngay hoan thanh", "ngay tra ket qua", "ngay giai quyet", "ngay xong"])),
    ("so_giay_phep", ("Số giấy phép / GCN", 1.3, ["so giay phep", "so giay chung nhan", "so gcn", "so gp"])),
    ("ngay_cap", ("Ngày cấp", 1.0, ["ngay cap"])),
    ("han_giay_phep", ("Hiệu lực GP đến", 1.0, ["han giay phep", "hieu luc den", "ngay het han", "het han"])),
    ("thu_muc", ("Thư mục hồ sơ", 2.0, ["thu muc", "duong dan"])),
    ("ghi_chu", ("Ghi chú", 1.8, ["ghi chu"])),
])
DATE_FIELDS = {"ngay_nhan", "han_xl", "ngay_hoan_thanh", "ngay_cap", "han_giay_phep"}

# Thủ tục mẫu & thời hạn gợi ý (ngày làm việc). Là GỢI Ý — cơ quan cần đối chiếu văn bản hiện hành
# và sửa trong Cài đặt (config["hoso"]["thu_tuc"]).
THU_TUC_MAU = [
    {"ten": "Đăng ký thành lập doanh nghiệp", "linh_vuc": "Doanh nghiệp", "so_ngay": 3},
    {"ten": "Đăng ký thay đổi nội dung đăng ký doanh nghiệp", "linh_vuc": "Doanh nghiệp", "so_ngay": 3},
    {"ten": "Thông báo thay đổi nội dung đăng ký doanh nghiệp", "linh_vuc": "Doanh nghiệp", "so_ngay": 3},
    {"ten": "Đăng ký hoạt động chi nhánh / văn phòng đại diện", "linh_vuc": "Doanh nghiệp", "so_ngay": 3},
    {"ten": "Cấp Giấy chứng nhận đăng ký đầu tư", "linh_vuc": "Đầu tư", "so_ngay": 15},
    {"ten": "Điều chỉnh Giấy chứng nhận đăng ký đầu tư", "linh_vuc": "Đầu tư", "so_ngay": 10},
    {"ten": "Chấp thuận chủ trương đầu tư", "linh_vuc": "Đầu tư", "so_ngay": 35},
    {"ten": "Đăng ký góp vốn, mua cổ phần của nhà đầu tư nước ngoài", "linh_vuc": "Đầu tư", "so_ngay": 15},
    {"ten": "Đăng ký thành viên Trung tâm tài chính quốc tế", "linh_vuc": "Trung tâm tài chính quốc tế", "so_ngay": 15},
    {"ten": "Cấp phép tham gia cơ chế thử nghiệm (sandbox) tại TTTC quốc tế", "linh_vuc": "Trung tâm tài chính quốc tế", "so_ngay": 30},
    {"ten": "Cấp phép hoạt động dịch vụ tài chính tại TTTC quốc tế", "linh_vuc": "Trung tâm tài chính quốc tế", "so_ngay": 30},
    {"ten": "Cấp giấy phép xây dựng", "linh_vuc": "Xây dựng - Quy hoạch", "so_ngay": 20},
    {"ten": "Cấp giấy phép môi trường", "linh_vuc": "Môi trường", "so_ngay": 30},
    {"ten": "Cấp giấy phép lao động cho người nước ngoài", "linh_vuc": "Lao động - Việc làm", "so_ngay": 5},
    {"ten": "Cấp giấy phép kinh doanh (hoạt động mua bán hàng hóa)", "linh_vuc": "Thương mại - Công thương", "so_ngay": 10},
    {"ten": "Thủ tục khác", "linh_vuc": "", "so_ngay": 10},
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS hoso (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_ho_so TEXT UNIQUE, doanh_nghiep TEXT, ma_so_dn TEXT, linh_vuc TEXT, thu_tuc TEXT,
    kenh TEXT, uu_tien TEXT, ngay_nhan TEXT, so_ngay INTEGER, han_xl TEXT, trang_thai TEXT,
    can_bo TEXT, ngay_hoan_thanh TEXT, so_giay_phep TEXT, ngay_cap TEXT, han_giay_phep TEXT,
    thu_muc TEXT, ghi_chu TEXT, tam_dung_tu TEXT, tao_luc REAL, sua_luc REAL
);
CREATE INDEX IF NOT EXISTS idx_hoso_nhan ON hoso(ngay_nhan);
CREATE TABLE IF NOT EXISTS hoso_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, hoso_id INTEGER, ma_ho_so TEXT,
    thoi_gian REAL, nguoi TEXT, hanh_dong TEXT, noi_dung TEXT
);
"""


def to_iso(v) -> str:
    """Nhận dd/mm/yyyy, yyyy-mm-dd, date -> 'yyyy-mm-dd' (rỗng nếu không hợp lệ)."""
    if not v:
        return ""
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip().split(" ")[0]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def d(iso):
    return date.fromisoformat(iso) if iso else None


def vn(iso) -> str:
    return d(iso).strftime("%d/%m/%Y") if iso else ""


class HoSoStore:
    def __init__(self, db, cfg: dict):
        self.db, self.cfg = db, cfg
        with db.lock:
            db.conn.executescript(SCHEMA)
            db.conn.commit()
        self.cal = Calendar(cfg)

    # ---------- tiện ích ----------
    @property
    def hcfg(self):
        return self.cfg.get("hoso", {})

    def thu_tuc_list(self):
        return self.hcfg.get("thu_tuc") or THU_TUC_MAU

    def so_ngay_mac_dinh(self, thu_tuc: str) -> int | None:
        for t in self.thu_tuc_list():
            if t.get("ten") == thu_tuc:
                return int(t.get("so_ngay") or 0)
        return None

    def tinh_han(self, ngay_nhan_iso: str, so_ngay) -> str:
        if not ngay_nhan_iso or so_ngay in (None, ""):
            return ""
        return self.cal.add_working_days(d(ngay_nhan_iso), int(so_ngay)).isoformat()

    def new_code(self, ngay_iso: str | None = None) -> str:
        day = (ngay_iso or date.today().isoformat()).replace("-", "")
        prefix = self.hcfg.get("tien_to_ma", "HS")
        rows = self.db.query("SELECT ma_ho_so FROM hoso WHERE ma_ho_so LIKE ?", (f"{prefix}-{day}-%",))
        n = 1 + max([int(r["ma_ho_so"].rsplit("-", 1)[-1]) for r in rows
                     if r["ma_ho_so"].rsplit("-", 1)[-1].isdigit()] or [0])
        return f"{prefix}-{day}-{n:03d}"

    def _log(self, hid, ma, action, content):
        self.db.execute("INSERT INTO hoso_log(hoso_id, ma_ho_so, thoi_gian, nguoi, hanh_dong, noi_dung) "
                        "VALUES (?,?,?,?,?,?)", (hid, ma, time.time(),
                                                 self.cfg.get("report", {}).get("author") or os.environ.get("USERNAME", ""),
                                                 action, content))

    def _clean(self, data: dict) -> dict:
        out = {}
        for k in FIELDS:
            if k not in data:
                continue
            v = data[k]
            if k in DATE_FIELDS:
                v = to_iso(v)
            elif k == "so_ngay":
                try:
                    v = int(float(str(v).strip())) if str(v).strip() else None
                except ValueError:
                    v = None
            else:
                v = str(v if v is not None else "").strip()
            out[k] = v
        return out

    # ---------- CRUD ----------
    def get(self, hid):
        r = self.db.query("SELECT * FROM hoso WHERE id=?", (hid,))
        return r[0] if r else None

    def get_by_code(self, ma):
        r = self.db.query("SELECT * FROM hoso WHERE ma_ho_so=?", (ma,))
        return r[0] if r else None

    def save(self, data: dict, hid=None, action=None) -> int:
        data = self._clean(data)
        old = self.get(hid) if hid else (self.get_by_code(data["ma_ho_so"]) if data.get("ma_ho_so") else None)
        merged = {**(old or {}), **data}
        if not merged.get("ngay_nhan"):
            merged["ngay_nhan"] = date.today().isoformat()
        if not merged.get("ma_ho_so"):
            merged["ma_ho_so"] = self.new_code(merged["ngay_nhan"])
        if not merged.get("trang_thai"):
            merged["trang_thai"] = TRANG_THAI[0]
        if merged.get("so_ngay") in (None, "") and merged.get("thu_tuc"):
            merged["so_ngay"] = self.so_ngay_mac_dinh(merged["thu_tuc"])
        if not merged.get("linh_vuc") and merged.get("thu_tuc"):
            for t in self.thu_tuc_list():
                if t.get("ten") == merged["thu_tuc"]:
                    merged["linh_vuc"] = t.get("linh_vuc", "")
        recalc = not merged.get("han_xl") or (old and ("ngay_nhan" in data or "so_ngay" in data)
                                              and "han_xl" not in data
                                              and (data.get("ngay_nhan") != old.get("ngay_nhan")
                                                   or data.get("so_ngay") != old.get("so_ngay")))
        if recalc:
            merged["han_xl"] = self.tinh_han(merged["ngay_nhan"], merged.get("so_ngay"))
        self._status_side_effects(old, merged)
        cols = list(FIELDS) + ["tam_dung_tu"]
        now = time.time()
        with self.db.lock:
            if old:
                self.db.execute("UPDATE hoso SET " + ", ".join(f"{c}=?" for c in cols) + ", sua_luc=? WHERE id=?",
                                [merged.get(c) for c in cols] + [now, old["id"]])
                hid = old["id"]
                changes = [f"{FIELDS[k][0]}: {old.get(k) or '—'} → {merged.get(k) or '—'}"
                           for k in FIELDS if str(old.get(k) or "") != str(merged.get(k) or "")]
                if changes:
                    self._log(hid, merged["ma_ho_so"], action or "Cập nhật", "; ".join(changes))
            else:
                cur = self.db.execute("INSERT INTO hoso(" + ", ".join(cols) + ", tao_luc, sua_luc) VALUES ("
                                      + ",".join("?" * (len(cols) + 2)) + ")",
                                      [merged.get(c) for c in cols] + [now, now])
                hid = cur.lastrowid
                self._log(hid, merged["ma_ho_so"], action or "Tiếp nhận",
                          f"{merged.get('thu_tuc') or ''} — {merged.get('doanh_nghiep') or ''}; hạn {vn(merged.get('han_xl'))}")
            self.db.commit()
        return hid

    def _status_side_effects(self, old, m):
        new_st, old_st = m.get("trang_thai"), (old or {}).get("trang_thai")
        today = date.today()
        if new_st == "Chờ bổ sung" and old_st != "Chờ bổ sung":
            m["tam_dung_tu"] = today.isoformat()
        if old_st == "Chờ bổ sung" and new_st != "Chờ bổ sung" and m.get("tam_dung_tu"):
            if self.hcfg.get("dung_dong_ho_khi_bo_sung", True) and m.get("han_xl"):
                paused = self.cal.working_days_between(d(m["tam_dung_tu"]), today)
                if paused > 0:
                    m["han_xl"] = self.cal.add_working_days(d(m["han_xl"]), paused).isoformat()
                    m["ghi_chu"] = ((m.get("ghi_chu") or "") + f" [Gia hạn {paused} ngày LV do chờ bổ sung]").strip()
            m["tam_dung_tu"] = ""
        if new_st in DONE and not m.get("ngay_hoan_thanh"):
            m["ngay_hoan_thanh"] = today.isoformat()
        if new_st == "Đã cấp phép" and not m.get("ngay_cap"):
            m["ngay_cap"] = m.get("ngay_hoan_thanh") or today.isoformat()
        if new_st not in DONE and old_st in DONE:
            m["ngay_hoan_thanh"] = ""

    def delete(self, hid):
        r = self.get(hid)
        if r:
            self._log(hid, r["ma_ho_so"], "Xóa", json.dumps({k: r.get(k) for k in FIELDS}, ensure_ascii=False))
            self.db.execute("DELETE FROM hoso WHERE id=?", (hid,))
            self.db.commit()

    def history(self, hid=None, limit=500):
        if hid:
            return self.db.query("SELECT * FROM hoso_log WHERE hoso_id=? ORDER BY id DESC LIMIT ?", (hid, limit))
        return self.db.query("SELECT * FROM hoso_log ORDER BY id DESC LIMIT ?", (limit,))

    def all(self):
        return self.db.query("SELECT * FROM hoso ORDER BY ngay_nhan DESC, id DESC")

    # ---------- tình trạng hạn ----------
    def tinh_trang(self, r, ref: date | None = None) -> tuple:
        """(mã, nhãn): qua_han, het_han_hom_nay, sap_han, trong_han, tam_dung, truoc_han, dung_han, tre_han."""
        ref = ref or date.today()
        han = d(r.get("han_xl"))
        warn = int(self.hcfg.get("canh_bao_truoc_ngay", 2))
        done_d = d(r.get("ngay_hoan_thanh"))
        if r.get("trang_thai") in DONE and done_d and done_d <= ref:
            if not han:
                return "dung_han", "Hoàn thành"
            if done_d < han:
                return "truoc_han", "Trước hạn"
            if done_d == han:
                return "dung_han", "Đúng hạn"
            return "tre_han", f"Quá hạn {self.cal.working_days_between(han, done_d)} ngày LV"
        if r.get("trang_thai") == "Chờ bổ sung":
            return "tam_dung", "Tạm dừng — chờ bổ sung"
        if not han:
            return "trong_han", "Chưa có hạn"
        left = self.cal.working_days_between(ref, han)
        if han < ref:
            return "qua_han", f"Quá hạn {max(1, -left)} ngày LV"
        if han == ref:
            return "het_han_hom_nay", "Đến hạn hôm nay"
        if left <= warn:
            return "sap_han", f"Sắp đến hạn (còn {left} ngày LV)"
        return "trong_han", f"Trong hạn (còn {left} ngày LV)"

    def gp_sap_het_han(self, ref: date | None = None, days: int | None = None):
        ref = ref or date.today()
        days = int(days if days is not None else self.hcfg.get("canh_bao_gp_truoc_ngay", 60))
        out = []
        for r in self.db.query("SELECT * FROM hoso WHERE han_giay_phep IS NOT NULL AND han_giay_phep<>''"):
            h = d(r["han_giay_phep"])
            delta = (h - ref).days
            if delta <= days:
                r["_con"] = delta
                out.append(r)
        return sorted(out, key=lambda r: r["han_giay_phep"])

    def canh_bao(self, ref: date | None = None) -> dict:
        ref = ref or date.today()
        qua, sap, homnay, tam = [], [], [], []
        for r in self.db.query("SELECT * FROM hoso WHERE trang_thai NOT IN (%s)" % ",".join("?" * len(DONE)),
                               tuple(DONE)):
            code, label = self.tinh_trang(r, ref)
            r["_tinh_trang"] = label
            {"qua_han": qua, "sap_han": sap, "het_han_hom_nay": homnay, "tam_dung": tam}.get(code, []).append(r)
        return {"qua_han": qua, "den_han_hom_nay": homnay, "sap_han": sap, "cho_bo_sung": tam,
                "gp_sap_het_han": self.gp_sap_het_han(ref)}

    # ---------- nhập / xuất ----------
    def import_rows(self, rows: list) -> dict:
        """rows: danh sách dòng (dòng tiêu đề nằm trong 10 dòng đầu). Trả về thống kê."""
        header_i, mapping = None, {}
        for i, row in enumerate(rows[:10]):
            m = _map_header(row)
            if len(m) >= 2:
                header_i, mapping = i, m
                break
        if header_i is None:
            raise ValueError("Không tìm thấy dòng tiêu đề (cần có ít nhất 2 cột như: Mã hồ sơ, Tên doanh nghiệp, "
                             "Thủ tục, Ngày nhận, Hạn xử lý, Trạng thái…)")
        added = updated = skipped = 0
        errors = []
        for n, row in enumerate(rows[header_i + 1:], header_i + 2):
            data = {k: row[i] for i, k in mapping.items() if i < len(row)}
            if not any(str(v).strip() for v in data.values()):
                continue
            if not (data.get("doanh_nghiep") or data.get("ma_ho_so") or data.get("thu_tuc")):
                skipped += 1
                continue
            if data.get("trang_thai"):
                data["trang_thai"] = _match_status(data["trang_thai"])
            existed = bool(data.get("ma_ho_so") and self.get_by_code(str(data["ma_ho_so"]).strip()))
            try:
                self.save(data, action="Nhập từ Excel")
                updated += existed
                added += not existed
            except Exception as e:  # dòng lỗi không làm hỏng cả lượt nhập
                errors.append(f"dòng {n}: {e}")
        return {"them": added, "cap_nhat": updated, "bo_qua": skipped, "loi": errors,
                "cot": [FIELDS[k][0] for k in mapping.values()]}

    def export_rows(self, rows=None, ref=None):
        rows = rows if rows is not None else self.all()
        header = ["STT"] + [FIELDS[k][0] for k in FIELDS if k != "thu_muc"] + ["Tình trạng hạn"]
        out = []
        for i, r in enumerate(rows, 1):
            line = [i]
            for k in FIELDS:
                if k == "thu_muc":
                    continue
                v = r.get(k)
                line.append(vn(v) if k in DATE_FIELDS else ("" if v is None else v))
            line.append(self.tinh_trang(r, ref)[1])
            out.append(line)
        return header, out


def _map_header(row) -> dict:
    mapping, used = {}, set()
    aliases = sorted(((a, k) for k, (_, _, al) in FIELDS.items() for a in al), key=lambda x: -len(x[0]))
    for i, cell in enumerate(row):
        f = fold(str(cell))
        if not f:
            continue
        for a, k in aliases:
            if k in used:
                continue
            if f == a or (len(a) > 3 and a in f) or (len(f) > 3 and f in a and len(f) >= len(a) - 2):
                mapping[i] = k
                used.add(k)
                break
    return mapping


def _match_status(s: str) -> str:
    f = fold(s)
    table = [("bo sung", "Chờ bổ sung"), ("tham dinh", "Đang thẩm định"), ("dang xu ly", "Đang thẩm định"),
             ("dang giai quyet", "Đang thẩm định"), ("trinh", "Trình ký"), ("tu choi", "Từ chối"),
             ("khong chap", "Từ chối"), ("rut", "Rút hồ sơ"), ("da cap", "Đã cấp phép"), ("hoan thanh", "Đã cấp phép"),
             ("da tra", "Đã cấp phép"), ("da giai quyet", "Đã cấp phép"), ("moi", "Mới tiếp nhận"),
             ("tiep nhan", "Mới tiếp nhận")]
    for key, st in table:
        if key in f:
            return st
    return s.strip() or TRANG_THAI[0]
