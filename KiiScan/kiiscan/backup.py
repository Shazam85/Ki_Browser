"""Sao lưu / khôi phục dữ liệu KiiScan (cấu hình, CSDL hồ sơ & lịch sử quét, mẫu, kế hoạch) thành 1 file .zip."""
import logging
import os
import sqlite3
import tempfile
import zipfile
from datetime import datetime

from .paths import data_dir, resolve

log = logging.getLogger("kiiscan")
SKIP_DIRS = {"backup", "reports", "__pycache__"}


def make_backup(cfg: dict, dest_dir: str | None = None) -> str:
    bcfg = cfg.get("backup", {})
    dest_dir = dest_dir or resolve(bcfg.get("dir", "backup"))
    os.makedirs(dest_dir, exist_ok=True)
    root = data_dir()
    out = os.path.join(dest_dir, "KiiScan_SaoLuu_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".zip")
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS and os.path.join(base, x) != dest_dir]
            for f in files:
                p = os.path.join(base, f)
                rel = os.path.relpath(p, root)
                if f.endswith((".db-wal", ".db-shm", ".tmp", ".log")):
                    continue
                if f.endswith(".db"):  # chép nhất quán kể cả khi CSDL đang mở
                    snap = os.path.join(tmp, f)
                    src = sqlite3.connect(p)
                    dst = sqlite3.connect(snap)
                    with dst:
                        src.backup(dst)
                    src.close()
                    dst.close()
                    z.write(snap, rel)
                else:
                    z.write(p, rel)
    keep = int(bcfg.get("keep", 30))
    olds = sorted(f for f in os.listdir(dest_dir) if f.startswith("KiiScan_SaoLuu_") and f.endswith(".zip"))
    for f in olds[:-keep] if keep > 0 else []:
        try:
            os.remove(os.path.join(dest_dir, f))
        except OSError:
            pass
    log.info("Đã sao lưu dữ liệu: %s", out)
    return out


def restore_backup(zip_path: str) -> list:
    """Giải nén bản sao lưu đè lên thư mục dữ liệu (nên đóng các cửa sổ KiiScan khác trước)."""
    root = data_dir()
    names = []
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            target = os.path.normpath(os.path.join(root, n))
            if not target.startswith(os.path.normpath(root) + os.sep):
                continue  # chặn đường dẫn ra ngoài thư mục dữ liệu
            names.append(n)
        for n in names:
            z.extract(n, root)
    for suffix in ("-wal", "-shm"):
        for f in os.listdir(root):
            if f.endswith(".db" + suffix):
                try:
                    os.remove(os.path.join(root, f))
                except OSError:
                    pass
    log.info("Đã khôi phục %d file từ %s", len(names), zip_path)
    return names
