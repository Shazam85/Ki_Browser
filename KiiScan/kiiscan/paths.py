"""Đường dẫn ứng dụng. Mặc định dữ liệu nằm cạnh chương trình (dạng portable)."""
import os
import sys


def app_root() -> str:
    if getattr(sys, "frozen", False):  # bản .exe đóng gói bằng PyInstaller
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def bundled_dir(name: str) -> str:
    """Thư mục đi kèm chương trình (templates)."""
    base = getattr(sys, "_MEIPASS", app_root())
    return os.path.join(base, name)


def data_dir() -> str:
    d = os.environ.get("KIISCAN_DATA") or os.environ.get("KISCAN_DATA") or os.path.join(app_root(), "data")
    os.makedirs(d, exist_ok=True)
    return d


def data_path(*parts: str) -> str:
    p = os.path.join(data_dir(), *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def resolve(path: str) -> str:
    """Đường dẫn tương đối trong cấu hình được tính từ thư mục dữ liệu."""
    if not path:
        return data_dir()
    path = os.path.expandvars(os.path.expanduser(path))
    if os.path.isabs(path):
        return path
    return os.path.join(data_dir(), path)
