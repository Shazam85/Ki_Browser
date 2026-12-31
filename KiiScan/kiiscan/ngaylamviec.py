"""Lịch ngày làm việc Việt Nam: trừ Thứ Bảy, Chủ Nhật, ngày lễ, Tết (tự tính theo âm lịch) và nghỉ bù.

Ngày lễ theo Bộ luật Lao động 2019 (Điều 112): Tết Dương lịch 1/1, Tết Âm lịch 5 ngày,
Giỗ Tổ 10/3 âm lịch, 30/4, 1/5, Quốc khánh 2/9 + 1 ngày liền kề (mặc định 1/9).
Lễ trùng ngày nghỉ hằng tuần thì được nghỉ bù vào ngày làm việc kế tiếp.
Cơ quan có thể thêm / bỏ ngày theo thông báo hằng năm trong Cài đặt (mục "ngay_nghi").
"""
from datetime import date, timedelta
from functools import lru_cache

from .amlich import gio_to, tet


def _parse(s):
    from .timeutil import parse_date
    try:
        return parse_date(s)
    except Exception:
        return None


@lru_cache(maxsize=64)
def _holidays_year(year: int, quoc_khanh_them: str) -> frozenset:
    days = []
    t = tet(year)
    days += [t + timedelta(days=i) for i in range(-1, 4)]          # 30 Tết -> mùng 4
    days += [date(year, 1, 1), gio_to(year), date(year, 4, 30), date(year, 5, 1), date(year, 9, 2)]
    days.append(date(year, 9, 3) if quoc_khanh_them == "3/9" else date(year, 9, 1))
    out = set(days)
    for d in sorted(days):  # nghỉ bù
        if d.weekday() >= 5:
            x = d + timedelta(days=1)
            while x.weekday() >= 5 or x in out:
                x += timedelta(days=1)
            out.add(x)
    return frozenset(out)


class Calendar:
    def __init__(self, cfg: dict | None = None):
        nn = (cfg or {}).get("ngay_nghi", {}) if cfg else {}
        self.extra_off = {d for d in map(_parse, nn.get("them", [])) if d}
        self.extra_work = {d for d in map(_parse, nn.get("lam_viec", [])) if d}
        self.qk = nn.get("quoc_khanh_them", "1/9")
        self.auto = nn.get("tu_dong_le_tet", True)

    def is_holiday(self, d: date) -> bool:
        return d in self.extra_off or (self.auto and d in _holidays_year(d.year, self.qk))

    def is_working(self, d: date) -> bool:
        if d in self.extra_work:
            return True
        return d.weekday() < 5 and not self.is_holiday(d)

    def add_working_days(self, start: date, n: int) -> date:
        """Hạn = ngày làm việc thứ n kể từ ngày tiếp theo ngày `start` (ngày nhận hồ sơ không tính)."""
        d, left = start, max(0, int(n))
        if left == 0:
            return start
        while left:
            d += timedelta(days=1)
            if self.is_working(d):
                left -= 1
        return d

    def working_days_between(self, a: date, b: date) -> int:
        """Số ngày làm việc sau `a` đến hết `b` (âm nếu b < a)."""
        if b == a:
            return 0
        sign = 1 if b > a else -1
        lo, hi = (a, b) if b > a else (b, a)
        n, d = 0, lo
        while d < hi:
            d += timedelta(days=1)
            if self.is_working(d):
                n += 1
        return sign * n

    def holidays_in(self, year: int) -> list:
        days = set(_holidays_year(year, self.qk)) if self.auto else set()
        days |= {d for d in self.extra_off if d.year == year}
        return sorted(days)
