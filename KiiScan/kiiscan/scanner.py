"""Quét thư mục / ổ đĩa, nhận diện file mới, file đã thay đổi, file đã xóa."""
import hashlib
import logging
import os
import stat as stat_mod
import time
from dataclasses import dataclass, field

from .db import Database, _root_prefix
from .filetypes import allowed_extensions

log = logging.getLogger("kiiscan")


@dataclass
class ScanResult:
    scan_id: int = 0
    total: int = 0
    new: list = field(default_factory=list)
    modified: list = field(default_factory=list)
    deleted: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    baseline_roots: list = field(default_factory=list)
    seconds: float = 0.0
    cancelled: bool = False

    def summary_text(self) -> str:
        s = (f"Đã quét {self.total} file trong {self.seconds:.1f} giây: "
             f"{len(self.new)} mới, {len(self.modified)} thay đổi, {len(self.deleted)} đã xóa")
        if self.errors:
            s += f", {len(self.errors)} lỗi truy cập"
        if self.baseline_roots:
            s += (f". Lần quét đầu (lập mốc) cho: {', '.join(self.baseline_roots)} — "
                  "các lần quét sau sẽ phát hiện thay đổi")
        if self.cancelled:
            s += " (ĐÃ DỪNG GIỮA CHỪNG)"
        return s


def file_birth_time(st) -> float:
    """Thời điểm tạo file: Windows = st_ctime; macOS = st_birthtime; Linux = gần đúng."""
    bt = getattr(st, "st_birthtime", None)
    if bt:
        return bt
    if os.name == "nt":
        return st.st_ctime
    return min(st.st_ctime, st.st_mtime)


def file_hash(path, max_mb) -> str | None:
    try:
        if os.path.getsize(path) > max_mb * 1024 * 1024:
            return None
        h = hashlib.sha1()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _is_hidden(entry_path, st) -> bool:
    name = os.path.basename(entry_path)
    if name.startswith("."):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & getattr(stat_mod, "FILE_ATTRIBUTE_HIDDEN", 0) or
                attrs & getattr(stat_mod, "FILE_ATTRIBUTE_SYSTEM", 0))


class Scanner:
    def __init__(self, cfg: dict, db: Database):
        self.cfg = cfg
        self.db = db
        self.exclude_dirs = {d.lower() for d in cfg.get("exclude_dirs", [])}
        self.include_ext = allowed_extensions(cfg)  # Word, Excel, PDF, ảnh (+ đuôi bổ sung)
        self.exclude_ext = {e.lower() for e in cfg.get("exclude_ext", []) if e}
        self.exclude_prefix = tuple(cfg.get("exclude_prefix", []))
        self.skip_hidden = cfg.get("skip_hidden", True)
        self.use_hash = cfg.get("use_hash", False)
        self.hash_max_mb = cfg.get("hash_max_mb", 50)
        self.error_dirs = set()   # thư mục không đọc được: không coi file bên trong là đã xóa

    def accept_file(self, name: str) -> bool:
        if self.exclude_prefix and name.startswith(self.exclude_prefix):
            return False
        ext = os.path.splitext(name)[1].lower()
        if ext in self.exclude_ext:
            return False
        if self.include_ext and ext not in self.include_ext:
            return False
        return True

    def in_scope(self, path: str, root: str) -> bool:
        if not self.accept_file(os.path.basename(path)):
            return False
        rel = os.path.relpath(os.path.dirname(path), root)
        parts = [] if rel == "." else rel.split(os.sep)
        return not any(p.lower() in self.exclude_dirs or (self.skip_hidden and p.startswith("."))
                       for p in parts)

    def iter_files(self, root, errors, stop_event=None):
        stack = [root]
        while stack:
            if stop_event is not None and stop_event.is_set():
                return
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    entries = list(it)
            except OSError as e:
                errors.append(f"{d}: {e}")
                self.error_dirs.add(_root_prefix(d))
                continue
            for e in entries:
                try:
                    if e.is_symlink():
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if e.name.lower() in self.exclude_dirs:
                            continue
                        if self.skip_hidden and _is_hidden(e.path, e.stat(follow_symlinks=False)):
                            continue
                        stack.append(e.path)
                    elif e.is_file(follow_symlinks=False):
                        if not self.accept_file(e.name):
                            continue
                        st = e.stat(follow_symlinks=False)
                        if self.skip_hidden and _is_hidden(e.path, st):
                            continue
                        yield e.path, st
                except OSError as ex:
                    errors.append(f"{e.path}: {ex}")

    def scan(self, folders=None, progress=None, stop_event=None, trigger="manual") -> ScanResult:
        folders = [os.path.normpath(f) for f in (folders or self.cfg.get("folders", [])) if f]
        res = ScanResult()
        t0 = time.time()
        cur = self.db.execute("INSERT INTO scans(started, folders, trigger) VALUES(?,?,?)",
                              (t0, "|".join(folders), trigger))
        scan_id = res.scan_id = cur.lastrowid
        self.db.commit()

        for root in folders:
            if not os.path.isdir(root):
                res.errors.append(f"Không tìm thấy thư mục/ổ đĩa: {root}")
                continue
            baseline = not self.db.root_known(root)
            if baseline:
                res.baseline_roots.append(root)
            n = 0
            for path, st in self.iter_files(root, res.errors, stop_event):
                n += 1
                res.total += 1
                self._process(root, path, st, scan_id, baseline, res, t0)
                if n % 500 == 0:
                    self.db.commit()
                if progress and res.total % 200 == 0:
                    progress(f"Đang quét {root} … {res.total} file", res.total)
            if stop_event is not None and stop_event.is_set():
                res.cancelled = True
                break
            # file đã bị xóa: có trong CSDL nhưng không thấy trong lần quét này
            prefix = _root_prefix(root)
            gone = self.db.query("SELECT path, size, mtime FROM files WHERE substr(path,1,?)=? "
                                 "AND deleted=0 AND last_scan<>?", (len(prefix), prefix, scan_id))
            for g in gone:
                if any(g["path"].startswith(d) for d in self.error_dirs):
                    continue  # tạm thời không truy cập được, giữ nguyên
                self.db.execute("UPDATE files SET deleted=1, last_change=? WHERE path=?",
                                (t0, g["path"]))
                if not self.in_scope(g["path"], root):
                    continue  # không còn thuộc bộ lọc (đổi loại file / thư mục bỏ qua): không báo "đã xóa"
                self.db.execute("INSERT INTO events(scan_id,path,kind,time,size,mtime) "
                                "VALUES(?,?,?,?,?,?)",
                                (scan_id, g["path"], "deleted", t0, g["size"], g["mtime"]))
                res.deleted.append(g["path"])
            self.db.touch_root(root)
            self.db.commit()

        res.seconds = time.time() - t0
        self.db.execute("UPDATE scans SET finished=?, n_total=?, n_new=?, n_modified=?, "
                        "n_deleted=?, n_errors=?, baseline=? WHERE id=?",
                        (time.time(), res.total, len(res.new), len(res.modified),
                         len(res.deleted), len(res.errors), int(bool(res.baseline_roots)), scan_id))
        self.db.commit()
        log.info(res.summary_text())
        for e in res.errors[:50]:
            log.warning(e)
        return res

    def _process(self, root, path, st, scan_id, baseline, res, now):
        old = self.db.get_file(path)
        name = os.path.basename(path)
        ext = os.path.splitext(name)[1].lower()
        ctime = file_birth_time(st)
        size, mtime = st.st_size, st.st_mtime
        if old is None or old["deleted"]:
            h = file_hash(path, self.hash_max_mb) if self.use_hash else None
            self.db.execute(
                "INSERT OR REPLACE INTO files(path, root, name, ext, size, mtime, ctime, hash, "
                "first_seen, last_seen, last_scan, last_change, change_count, deleted) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0,0)",
                (path, root, name, ext, size, mtime, ctime, h, now, now, scan_id, now))
            if not baseline:
                self._event(scan_id, path, "new", now, size, mtime)
                res.new.append(path)
            return
        changed = old["size"] != size or abs((old["mtime"] or 0) - mtime) > 0.001
        h = old["hash"]
        if changed and self.use_hash:
            h = file_hash(path, self.hash_max_mb)
            if h and old["hash"] and h == old["hash"]:
                changed = False  # chỉ đổi giờ, nội dung giữ nguyên
        if changed:
            self.db.execute("UPDATE files SET size=?, mtime=?, ctime=?, hash=?, last_seen=?, "
                            "last_scan=?, last_change=?, change_count=change_count+1, root=? "
                            "WHERE path=?", (size, mtime, ctime, h, now, scan_id, now, root, path))
            self._event(scan_id, path, "modified", now, size, mtime)
            res.modified.append(path)
        else:
            self.db.execute("UPDATE files SET last_seen=?, last_scan=?, mtime=?, root=? WHERE path=?",
                            (now, scan_id, mtime, root, path))

    def _event(self, scan_id, path, kind, t, size, mtime):
        self.db.execute("INSERT INTO events(scan_id,path,kind,time,size,mtime) VALUES(?,?,?,?,?,?)",
                        (scan_id, path, kind, t, size, mtime))


def list_drives() -> list:
    """Danh sách ổ đĩa (Windows: C:\\, D:\\ …; Linux/macOS: điểm gắn kết thường gặp)."""
    if os.name == "nt":
        import string
        return [f"{c}:\\" for c in string.ascii_uppercase if os.path.exists(f"{c}:\\")]
    cands = ["/", os.path.expanduser("~")]
    for base in ("/media", "/mnt", "/Volumes"):
        if os.path.isdir(base):
            cands += [os.path.join(base, d) for d in sorted(os.listdir(base))]
    return [c for c in cands if os.path.isdir(c)]
