"""Thông tin ảnh: kích thước, ngày chụp, thiết bị (EXIF). Dùng Pillow nếu có, nếu không tự đọc tiêu đề file."""
import struct
from datetime import datetime


def _header_size(path):
    with open(path, "rb") as f:
        head = f.read(32)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", head[16:24])
            return "PNG", w, h
        if head[:6] in (b"GIF87a", b"GIF89a"):
            w, h = struct.unpack("<HH", head[6:10])
            return "GIF", w, h
        if head[:2] == b"BM":
            w, h = struct.unpack("<ii", head[18:26])
            return "BMP", w, abs(h)
        if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            f.seek(0)
            data = f.read(64)
            if data[12:16] == b"VP8X":
                w = int.from_bytes(data[24:27], "little") + 1
                h = int.from_bytes(data[27:30], "little") + 1
                return "WEBP", w, h
            if data[12:16] == b"VP8 ":
                w, h = struct.unpack("<HH", data[26:30])
                return "WEBP", w & 0x3FFF, h & 0x3FFF
            if data[12:16] == b"VP8L":
                b = data[21:25]
                w = 1 + (((b[1] & 0x3F) << 8) | b[0])
                h = 1 + (((b[3] & 0xF) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
                return "WEBP", w, h
        if head[:2] == b"\xff\xd8":
            f.seek(2)
            while True:
                marker = f.read(2)
                if len(marker) < 2 or marker[0] != 0xFF:
                    break
                if marker[1] in (0xD8, 0x01) or 0xD0 <= marker[1] <= 0xD7:
                    continue
                ln = struct.unpack(">H", f.read(2))[0]
                if marker[1] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    f.read(1)
                    h, w = struct.unpack(">HH", f.read(4))
                    return "JPEG", w, h
                f.seek(ln - 2, 1)
            return "JPEG", 0, 0
    return "", 0, 0


def image_info(path: str) -> dict:
    info = {"format": "", "width": 0, "height": 0, "taken": "", "camera": ""}
    try:
        from PIL import Image  # type: ignore
        with Image.open(path) as im:
            info.update(format=im.format or "", width=im.width, height=im.height)
            exif = im.getexif()
            if exif:
                sub = {}
                try:
                    sub = exif.get_ifd(0x8769)
                except Exception:
                    pass
                taken = sub.get(36867) or exif.get(306)
                if taken:
                    try:
                        info["taken"] = datetime.strptime(str(taken)[:19], "%Y:%m:%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
                    except ValueError:
                        info["taken"] = str(taken)
                make, model = str(exif.get(271, "")).strip(), str(exif.get(272, "")).strip()
                info["camera"] = model if make and model.startswith(make) else f"{make} {model}".strip()
        return info
    except ImportError:
        pass
    except Exception:
        pass
    try:
        fmt, w, h = _header_size(path)
        info.update(format=fmt, width=w, height=h)
    except (OSError, struct.error):
        pass
    if path.lower().endswith(".svg"):
        info["format"] = "SVG"
    return info


def describe(info: dict, ext: str) -> str:
    fmt = info.get("format") or ext.lstrip(".").upper()
    parts = [f"Ảnh {fmt}"]
    if info.get("width"):
        mp = info["width"] * info["height"] / 1e6
        parts.append(f"{info['width']}×{info['height']} px" + (f" ({mp:.1f} MP)" if mp >= 0.5 else ""))
    if info.get("taken"):
        parts.append(f"chụp lúc {info['taken']}")
    if info.get("camera"):
        parts.append(f"thiết bị: {info['camera']}")
    return ", ".join(parts) + "."
