"""Ngày, tháng, năm, số tuần (chuẩn ISO 8601: tuần bắt đầu Thứ Hai)."""
from datetime import date, datetime, timedelta

VN_DAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_SHORT = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

PERIODS = {
    "day": "Hôm nay", "yesterday": "Hôm qua", "week": "Tuần này",
    "last_week": "Tuần trước", "month": "Tháng này", "last_month": "Tháng trước",
    "range": "Tùy chọn",
}


def as_date(d) -> date:
    return d.date() if isinstance(d, datetime) else d


def fmt_date(d) -> str:
    return as_date(d).strftime("%d/%m/%Y")


def fmt_dt(ts) -> str:
    if ts is None:
        return ""
    if not isinstance(ts, datetime):
        ts = datetime.fromtimestamp(ts)
    return ts.strftime("%d/%m/%Y %H:%M")


def weekday_name(d) -> str:
    return VN_DAYS[as_date(d).weekday()]


def week_info(d) -> dict:
    d = as_date(d)
    iso_year, week, wd = d.isocalendar()
    monday = d - timedelta(days=wd - 1)
    sunday = monday + timedelta(days=6)
    weeks_in_year = date(iso_year, 12, 28).isocalendar()[1]
    return {"year": iso_year, "week": week, "weekday": wd, "monday": monday,
            "sunday": sunday, "weeks_in_year": weeks_in_year}


def monday_of_iso_week(year: int, week: int) -> date:
    return date.fromisocalendar(year, week, 1)


def vn_full(d) -> str:
    d = as_date(d)
    w = week_info(d)
    return (f"{weekday_name(d)}, ngày {d.day:02d} tháng {d.month:02d} năm {d.year} "
            f"(Tuần {w['week']:02d}/{w['year']})")


def parse_date(s: str) -> date:
    s = (s or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Ngày không hợp lệ: '{s}' (dùng dd/mm/yyyy)")


def period_range(kind: str, ref=None, start=None, end=None):
    """Trả về (bắt_đầu, kết_thúc) dạng date, kết thúc tính cả ngày đó."""
    ref = as_date(ref or date.today())
    if kind == "day":
        return ref, ref
    if kind == "yesterday":
        y = ref - timedelta(days=1)
        return y, y
    if kind == "week":
        w = week_info(ref)
        return w["monday"], w["sunday"]
    if kind == "last_week":
        w = week_info(ref - timedelta(days=7))
        return w["monday"], w["sunday"]
    if kind == "month":
        first = ref.replace(day=1)
        nxt = (first + timedelta(days=32)).replace(day=1)
        return first, nxt - timedelta(days=1)
    if kind == "last_month":
        last = ref.replace(day=1) - timedelta(days=1)
        return last.replace(day=1), last
    if kind == "range":
        s = as_date(start) if start else ref
        e = as_date(end) if end else s
        if e < s:
            s, e = e, s
        return s, e
    raise ValueError(f"Kỳ báo cáo không hợp lệ: {kind}")


def to_ts_range(start: date, end: date):
    s = datetime.combine(start, datetime.min.time()).timestamp()
    e = datetime.combine(end + timedelta(days=1), datetime.min.time()).timestamp()
    return s, e


def period_label(kind: str, start: date, end: date) -> str:
    if start == end:
        return f"{weekday_name(start)}, ngày {fmt_date(start)}"
    return f"từ {weekday_name(start)} {fmt_date(start)} đến {weekday_name(end)} {fmt_date(end)}"


def date_vars(start: date, end: date, kind_label: str = "") -> dict:
    w = week_info(start)
    now = datetime.now()
    return {
        "kieu": kind_label, "nam": w["year"], "tuan": w["week"],
        "thang": start.month, "ngay": start.day,
        "tu": start.strftime("%Y%m%d"), "den": end.strftime("%Y%m%d"),
        "gio": now.strftime("%H%M"), "lap_luc": now.strftime("%Y%m%d_%H%M"),
    }
