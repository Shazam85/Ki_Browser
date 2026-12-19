"""Đo độ rộng dòng chữ (đơn vị point) để vẽ đường kẻ ngang đúng độ dài.

Ưu tiên phông Times New Roman của máy (Windows/macOS); trên Linux dùng
Liberation Serif – phông có số đo ký tự giống hệt Times New Roman.
Không có phông nào thì ước lượng.
"""

from __future__ import annotations

import os
from functools import lru_cache

_THU_MUC = [
    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
    "/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
    os.path.expanduser("~/Library/Fonts"),
    "/usr/share/fonts/truetype/msttcorefonts",
    "/usr/share/fonts/truetype/liberation",
    "/usr/share/fonts/liberation",
    "/usr/share/fonts/truetype/liberation2",
]

_TEN_TEP = {
    (False, False): ["times.ttf", "Times New Roman.ttf", "Times_New_Roman.ttf", "LiberationSerif-Regular.ttf"],
    (True, False): ["timesbd.ttf", "Times New Roman Bold.ttf", "Times_New_Roman_Bold.ttf", "LiberationSerif-Bold.ttf"],
    (False, True): ["timesi.ttf", "Times New Roman Italic.ttf", "Times_New_Roman_Italic.ttf", "LiberationSerif-Italic.ttf"],
    (True, True): ["timesbi.ttf", "Times New Roman Bold Italic.ttf", "Times_New_Roman_Bold_Italic.ttf", "LiberationSerif-BoldItalic.ttf"],
}


@lru_cache(maxsize=None)
def _tim_phong(dam: bool, nghieng: bool):
    try:
        from PIL import ImageFont
    except ImportError:  # pragma: no cover
        return None
    for thu_muc in _THU_MUC:
        for ten in _TEN_TEP[(dam, nghieng)]:
            duong_dan = os.path.join(thu_muc, ten)
            if os.path.isfile(duong_dan):
                try:
                    return ImageFont.truetype(duong_dan, 1000)
                except OSError:
                    continue
    return None


def do_rong_pt(chu: str, co_chu: float, dam: bool = False, nghieng: bool = False) -> float:
    """Độ rộng của ``chu`` khi in bằng Times New Roman cỡ ``co_chu`` (pt)."""
    phong = _tim_phong(dam, nghieng)
    if phong is not None:
        return phong.getlength(chu) * co_chu / 1000.0
    # Ước lượng: chữ hoa ~0,70 em, chữ thường ~0,47 em, khoảng trắng 0,25 em
    tong = 0.0
    for c in chu:
        if c == " ":
            tong += 0.25
        elif c.isupper():
            tong += 0.72 if dam else 0.68
        else:
            tong += 0.50 if dam else 0.47
    return tong * co_chu
