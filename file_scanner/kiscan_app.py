"""Điểm khởi chạy: không tham số -> mở giao diện; có tham số -> dòng lệnh.

Ví dụ:  python kiscan_app.py            (mở giao diện)
        python kiscan_app.py scan        (quét ngay)
        python kiscan_app.py report --period day
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kiscan.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
