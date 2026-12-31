"""Điểm khởi chạy: không tham số -> mở giao diện; có tham số -> dòng lệnh.

Ví dụ:  python kiiscan_app.py            (mở giao diện)
        python kiiscan_app.py scan        (quét ngay)
        python kiiscan_app.py report --period day
"""
import os
import sys

# Bản .exe dạng cửa sổ (PyInstaller --windowed) không có console: sys.stdout/stderr là None.
for _name in ("stdout", "stderr"):
    if getattr(sys, _name) is None:
        setattr(sys, _name, open(os.devnull, "w", encoding="utf-8"))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kiiscan.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
