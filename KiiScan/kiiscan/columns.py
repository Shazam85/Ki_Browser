"""Danh mục cột cho bảng chi tiết báo cáo. Người dùng chọn cột, thứ tự và đặt lại tên cột."""
from collections import OrderedDict

# khóa: (tên cột mặc định, độ rộng tương đối, kiểu)
COLUMNS = OrderedDict([
    ("stt", ("STT", 0.5, "num")),
    ("trang_thai", ("Trạng thái", 1.0, "text")),
    ("ten_file", ("Tên file", 2.2, "text")),
    ("loai_file", ("Loại", 0.9, "text")),
    ("phan_mo_rong", ("Đuôi", 0.6, "text")),
    ("kich_thuoc", ("Dung lượng", 0.9, "text")),
    ("thoi_gian", ("Thời gian", 1.4, "text")),
    ("thu", ("Thứ", 0.8, "text")),
    ("tuan", ("Tuần", 0.5, "num")),
    ("ngay_tao", ("Ngày tạo", 1.4, "text")),
    ("ngay_sua", ("Sửa lần cuối", 1.4, "text")),
    ("thu_muc", ("Thư mục", 2.4, "text")),
    ("duong_dan", ("Đường dẫn", 3.0, "text")),
    ("tom_tat", ("Tóm tắt nội dung", 4.0, "text")),
    ("tu_khoa", ("Từ khóa", 2.0, "text")),
    ("so_tu", ("Số từ", 0.6, "num")),
    ("so_trang", ("Số trang / sheet", 0.9, "text")),
    ("kich_thuoc_anh", ("Kích thước ảnh", 1.1, "text")),
    ("ngay_chup", ("Ngày chụp", 1.3, "text")),
    ("thiet_bi", ("Thiết bị chụp", 1.3, "text")),
    ("tac_gia", ("Tác giả", 1.2, "text")),
    ("tieu_de_tl", ("Tiêu đề tài liệu", 2.0, "text")),
    ("so_lan_sua", ("Số lần sửa", 0.6, "num")),
    # --- văn bản hành chính (tự nhận diện từ nội dung) ---
    ("so_ky_hieu", ("Số / ký hiệu", 1.3, "text")),
    ("ngay_ban_hanh", ("Ngày ban hành", 1.0, "text")),
    ("loai_van_ban", ("Loại văn bản", 1.1, "text")),
    ("co_quan", ("Cơ quan ban hành", 1.8, "text")),
    ("trich_yeu", ("Trích yếu", 3.0, "text")),
    ("do_mat", ("Độ mật", 0.7, "text")),
    ("do_khan", ("Độ khẩn", 0.7, "text")),
    ("linh_vuc", ("Lĩnh vực", 1.6, "text")),
    ("ma_so_dn", ("Mã số DN / MST", 1.1, "text")),
    ("han_trong_vb", ("Hạn nêu trong VB", 1.0, "text")),
    ("so_tien", ("Số tiền / vốn", 1.2, "text")),
    ("ghi_chu", ("Ghi chú", 1.5, "text")),
])

DEFAULT_COLUMNS = ["stt", "trang_thai", "ten_file", "loai_file", "kich_thuoc", "thoi_gian",
                   "thu_muc", "tom_tat"]

SECTIONS = OrderedDict([
    ("tong_quan", "Tổng quan (số liệu)"),
    ("theo_ngay", "Hoạt động theo ngày"),
    ("theo_loai", "Thống kê theo loại file"),
    ("theo_thu_muc", "Thống kê theo thư mục"),
    ("theo_linh_vuc", "Thống kê theo lĩnh vực"),
    ("bang_chi_tiet", "Bảng chi tiết file (các cột đã chọn)"),
    ("so_van_ban", "Sổ văn bản (số, ký hiệu, trích yếu… tự nhận diện)"),
    ("vb_mat_khan", "Văn bản MẬT / KHẨN cần lưu ý"),
    ("phieu_tom_tat", "Phiếu tóm tắt từng file (theo mẫu)"),
    ("ds_xoa", "Danh sách file đã xóa"),
    ("nhan_xet", "Mục Nhận xét / Kế hoạch tiếp theo"),
])
DEFAULT_SECTIONS = {k: k != "phieu_tom_tat" for k in SECTIONS}

SORT_KEYS = OrderedDict([("thoi_gian", "Thời gian"), ("ten_file", "Tên file"),
                         ("loai_file", "Loại file"), ("thu_muc", "Thư mục"),
                         ("trang_thai", "Trạng thái"), ("linh_vuc", "Lĩnh vực"),
                         ("ngay_ban_hanh", "Ngày ban hành"), ("so_ky_hieu", "Số / ký hiệu")])


def active_columns(rcfg: dict) -> list:
    cols = [c for c in rcfg.get("columns") or DEFAULT_COLUMNS if c in COLUMNS]
    return cols or list(DEFAULT_COLUMNS)


def column_label(rcfg: dict, key: str) -> str:
    return (rcfg.get("column_labels") or {}).get(key) or COLUMNS[key][0]


def sections(rcfg: dict) -> dict:
    out = dict(DEFAULT_SECTIONS)
    out.update({k: bool(v) for k, v in (rcfg.get("sections") or {}).items() if k in SECTIONS})
    return out
