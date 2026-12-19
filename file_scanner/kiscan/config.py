"""Cấu hình người dùng (data/config.json). Tự bổ sung khóa mới khi nâng cấp."""
import copy
import json
import os
import shutil

from .paths import bundled_dir, data_path

CONFIG_VERSION = 2

DEFAULT_CONFIG = {
    "config_version": CONFIG_VERSION,
    "folders": [],
    "exclude_dirs": [
        ".git", ".svn", "node_modules", "__pycache__", ".venv", "venv",
        "$RECYCLE.BIN", "System Volume Information", "Windows", "Program Files",
        "Program Files (x86)", "ProgramData", "AppData",
    ],
    "skip_hidden": True,
    # Nhóm định dạng được quét: word, excel, pdf, image (xem filetypes.py)
    "scan_groups": ["word", "excel", "pdf", "image"],
    "extra_ext": [],             # đuôi bổ sung ngoài 4 nhóm trên, vd [".pptx"]
    "scan_all_types": False,     # True = quét mọi loại file
    "include_ext": [],           # (cũ, giữ để tương thích)
    "exclude_ext": [".tmp", ".lnk", ".ini", ".db", ".lock", ".~tmp", ".crdownload", ".part"],
    "exclude_prefix": ["~$", "~WRL"],
    "use_hash": False,           # so sánh nội dung (chậm hơn, chính xác hơn)
    "hash_max_mb": 50,
    "summary": {
        "enabled": True,
        "engine": "offline",     # "offline" hoặc "claude"
        "max_sentences": 3,
        "max_keywords": 8,
        "max_file_mb": 30,
        "max_chars": 200000,     # số ký tự tối đa đọc từ mỗi file
        "max_files_per_report": 300,
    },
    "claude": {
        "api_key": "",           # để trống -> dùng biến môi trường ANTHROPIC_API_KEY
        "model": "claude-opus-5-5",
        "effort": "low",
        "language": "tiếng Việt",
    },
    "report": {
        "output_dir": "reports",
        "formats": ["xlsx", "docx", "pdf"],   # xlsx, docx, pdf, html, md, csv, txt
        "name_pattern": "BaoCao_{kieu}_{nam}-W{tuan:02d}_{tu}_den_{den}",
        "overwrite": True,
        "title": "BÁO CÁO CÔNG VIỆC",
        "author": "",
        "department": "",
        "template": "mau_bao_cao.md",
        "form_template": "mau_tom_tat.txt",
        "include_deleted": True,
        "scan_before_report": True,
        # Cột của bảng chi tiết (thứ tự = thứ tự hiển thị); xem columns.py
        "columns": ["stt", "trang_thai", "ten_file", "loai_file", "kich_thuoc", "thoi_gian",
                    "thu_muc", "tom_tat"],
        "column_labels": {},       # đổi tên cột, vd {"tom_tat": "Nội dung chính"}
        "sections": {},            # bật/tắt mục báo cáo, vd {"theo_thu_muc": false}
        "sort_by": "thoi_gian",
        "sort_desc": False,
        "accent_color": "#1F3864", # màu tiêu đề bảng trong Excel/PDF
        "pdf_orientation": "auto", # auto | portrait | landscape
        "pdf_font": "",            # đường dẫn .ttf (trống = tự tìm Arial/Times)
        "pdf_font_size": 10,
    },
    "plan": {
        "output_dir": "plans",
        "formats": ["xlsx", "docx", "pdf"],
        "name_pattern": "KeHoach_{nam}-W{tuan:02d}_{tu}_den_{den}",
        "carry_over_unfinished": True,
        "repeat_all_tasks": False,
        "include_week_review": True,
        # Việc lặp lại: "mon".."sun" theo thứ, "*" = mọi ngày làm việc (T2-T6), "week" = cả tuần
        "recurring": {
            "mon": ["Họp giao ban đầu tuần"],
            "fri": ["Tổng hợp báo cáo tuần", "Lập kế hoạch tuần sau"],
            "*": [],
            "week": [],
        },
    },
    "ui": {
        "theme": "Sáng",
        "colors": {},              # màu tự chọn ghi đè giao diện: bg, fg, accent, ...
        "font_size": 10,
    },
    "schedule": {
        "enabled": False,
        "catch_up": True,        # chạy bù nếu máy tắt đúng giờ hẹn (trong cùng ngày)
        "jobs": [
            {"name": "BaoCaoNgay", "action": "scan_report", "period": "day",
             "time": "17:30", "days": ["mon", "tue", "wed", "thu", "fri"], "enabled": True},
            {"name": "KeHoachTuanSau", "action": "weekly_plan", "period": "week",
             "time": "16:30", "days": ["fri"], "enabled": True},
            {"name": "QuetDinhKy", "action": "scan", "every_minutes": 60, "enabled": False},
        ],
    },
}


def _merge(defaults, current):
    out = copy.deepcopy(defaults)
    for k, v in (current or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k != "recurring":
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def config_file() -> str:
    return data_path("config.json")


def load_config() -> dict:
    path = config_file()
    current = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            try:
                current = json.load(f)
            except json.JSONDecodeError:
                shutil.copy(path, path + ".loi")
    cfg = _merge(DEFAULT_CONFIG, current)
    ensure_templates()
    if current and current.get("config_version", 1) < CONFIG_VERSION:
        _migrate_v2(cfg, current)
        save_config(cfg)
    if not os.path.exists(path):
        save_config(cfg)
    return cfg


def _migrate_v2(cfg: dict, old: dict) -> None:
    """1.0 -> 2.0: chỉ quét Word/Excel/PDF/ảnh, xuất Excel/Word/PDF, mẫu báo cáo mới có cột tùy chọn."""
    cfg["config_version"] = CONFIG_VERSION
    cfg["include_ext"] = []
    cfg["scan_groups"] = list(DEFAULT_CONFIG["scan_groups"])
    old_fmt = old.get("report", {}).get("formats")
    if not old_fmt or old_fmt == ["md", "html", "docx"]:
        cfg["report"]["formats"] = list(DEFAULT_CONFIG["report"]["formats"])
    if old.get("plan", {}).get("formats") in (None, ["md", "html", "docx"]):
        cfg["plan"]["formats"] = list(DEFAULT_CONFIG["plan"]["formats"])
    tpl = data_path("templates", "mau_bao_cao.md")
    src = os.path.join(bundled_dir("templates"), "mau_bao_cao.md")
    if os.path.exists(tpl) and os.path.exists(src):
        with open(tpl, encoding="utf-8") as f:
            cur = f.read()
        if "bang_chi_tiet" not in cur:
            shutil.copy(tpl, data_path("templates", "mau_bao_cao.v1.md"))  # giữ bản cũ
            shutil.copy(src, tpl)


def save_config(cfg: dict) -> None:
    path = config_file()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def ensure_templates() -> None:
    """Chép mẫu mặc định ra data/templates để người dùng sửa thoải mái."""
    src = bundled_dir("templates")
    if not os.path.isdir(src):
        return
    for name in os.listdir(src):
        dst = data_path("templates", name)
        if not os.path.exists(dst):
            shutil.copy(os.path.join(src, name), dst)


def template_path(name: str) -> str:
    if os.path.isabs(name):
        return name
    p = data_path("templates", name)
    if os.path.exists(p):
        return p
    return os.path.join(bundled_dir("templates"), name)
