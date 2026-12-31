"""Nhóm định dạng file được quét: Word, Excel, PDF, Hình ảnh (+ đuôi bổ sung tùy chọn)."""

FILE_GROUPS = {
    "word": ("Word", [".doc", ".docx", ".docm", ".dot", ".dotx", ".dotm"]),
    "excel": ("Excel", [".xls", ".xlsx", ".xlsm", ".xlsb", ".xltx", ".xltm", ".csv"]),
    "pdf": ("PDF", [".pdf"]),
    "image": ("Hình ảnh", [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp",
                           ".heic", ".heif", ".svg", ".ico", ".jfif"]),
}
DEFAULT_GROUPS = list(FILE_GROUPS)
IMAGE_EXT = set(FILE_GROUPS["image"][1])


def group_of(ext: str) -> str:
    ext = (ext or "").lower()
    for key, (_, exts) in FILE_GROUPS.items():
        if ext in exts:
            return key
    return ""


def allowed_extensions(cfg: dict) -> set:
    """Tập đuôi file được quét. Rỗng nghĩa là quét mọi loại file."""
    exts = set()
    for g in cfg.get("scan_groups", DEFAULT_GROUPS):
        exts |= set(FILE_GROUPS.get(g, ("", []))[1])
    for e in cfg.get("extra_ext", []) + cfg.get("include_ext", []):
        e = e.strip().lower()
        if e:
            exts.add(e if e.startswith(".") else "." + e)
    if cfg.get("scan_all_types"):
        return set()
    return exts
