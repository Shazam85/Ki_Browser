"""Đóng gói KiiScan thành thư mục chạy độc lập dist/KiiScan (KiiScan.exe) bằng PyInstaller — bản gọn nhẹ.

    python build_exe.py            -> dist/KiiScan/KiiScan.exe
    python build_exe.py --zip      -> thêm dist/KiiScan-Windows-x64.zip
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
# Thư viện chuẩn / gói không dùng tới -> loại khỏi bản đóng gói cho nhẹ
EXCLUDE = ["test", "idlelib", "turtledemo", "turtle", "lib2to3", "pydoc_data", "tkinter.test", "ensurepip",
           "venv", "distutils", "setuptools", "pip", "numpy", "matplotlib", "pandas", "scipy", "IPython",
           "PyQt5", "PyQt6", "PySide2", "PySide6", "PIL.ImageQt",
           # phụ thuộc tùy chọn của fontTools / pypdf, KiiScan không cần (tiết kiệm ~12 MB)
           "lxml", "cryptography", "Crypto", "brotli", "zopfli", "unicodedata2", "openpyxl", "docx", "bs4"]


def size_mb(path):
    total = 0
    for base, _dirs, files in os.walk(path):
        total += sum(os.path.getsize(os.path.join(base, f)) for f in files)
    return total / 1048576


def main():
    sep = ";" if os.name == "nt" else ":"
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "KiiScan",
           "--add-data", f"templates{sep}templates", "--noupx"]
    for m in EXCLUDE:
        cmd += ["--exclude-module", m]
    cmd.append("kiiscan_app.py")
    subprocess.check_call(cmd, cwd=ROOT)
    dist = os.path.join(ROOT, "dist", "KiiScan")
    for name in ("README.md",):
        shutil.copy(os.path.join(ROOT, name), os.path.join(dist, "HUONG_DAN.md"))
    print(f"Bản đóng gói: {dist} ({size_mb(dist):.1f} MB)")
    if "--zip" in sys.argv:
        out = shutil.make_archive(os.path.join(ROOT, "dist", "KiiScan-Windows-x64"), "zip",
                                  os.path.join(ROOT, "dist"), "KiiScan")
        print(f"File nén: {out} ({os.path.getsize(out) / 1048576:.1f} MB)")


if __name__ == "__main__":
    main()
