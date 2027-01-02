//! Âm lịch Việt Nam (thuật toán thiên văn Hồ Ngọc Đức, múi giờ +7) và lịch ngày làm việc
//! (trừ T7, CN, lễ theo Bộ luật Lao động 2019, Tết âm lịch 5 ngày, Giỗ Tổ, nghỉ bù).
use chrono::{Datelike, Duration, NaiveDate};
use std::collections::BTreeSet;
use std::f64::consts::PI;

const TZ: f64 = 7.0;
const DR: f64 = PI / 180.0;

fn jd_from_date(dd: i64, mm: i64, yy: i64) -> i64 {
    let a = (14 - mm) / 12;
    let y = yy + 4800 - a;
    let m = mm + 12 * a - 3;
    let mut jd = dd + (153 * m + 2) / 5 + 365 * y + y / 4 - y / 100 + y / 400 - 32045;
    if jd < 2299161 {
        jd = dd + (153 * m + 2) / 5 + 365 * y + y / 4 - 32083;
    }
    jd
}

fn jd_to_date(jd: i64) -> NaiveDate {
    let (b, c) = if jd > 2299160 {
        let a = jd + 32044;
        let b = (4 * a + 3) / 146097;
        (b, a - (b * 146097) / 4)
    } else {
        (0, jd + 32082)
    };
    let d = (4 * c + 3) / 1461;
    let e = c - (1461 * d) / 4;
    let m = (5 * e + 2) / 153;
    let day = e - (153 * m + 2) / 5 + 1;
    let month = m + 3 - 12 * (m / 10);
    let year = b * 100 + d - 4800 + m / 10;
    NaiveDate::from_ymd_opt(year as i32, month as u32, day as u32).unwrap()
}

fn new_moon(k: f64) -> f64 {
    let t = k / 1236.85;
    let (t2, t3) = (t * t, t * t * t);
    let mut jd1 = 2415020.75933 + 29.53058868 * k + 0.0001178 * t2 - 0.000000155 * t3;
    jd1 += 0.00033 * ((166.56 + 132.87 * t - 0.009173 * t2) * DR).sin();
    let m = 359.2242 + 29.10535608 * k - 0.0000333 * t2 - 0.00000347 * t3;
    let mpr = 306.0253 + 385.81691806 * k + 0.0107306 * t2 + 0.00001236 * t3;
    let f = 21.2964 + 390.67050646 * k - 0.0016528 * t2 - 0.00000239 * t3;
    let mut c1 = (0.1734 - 0.000393 * t) * (m * DR).sin() + 0.0021 * (2.0 * DR * m).sin();
    c1 = c1 - 0.4068 * (mpr * DR).sin() + 0.0161 * (DR * 2.0 * mpr).sin();
    c1 -= 0.0004 * (DR * 3.0 * mpr).sin();
    c1 = c1 + 0.0104 * (DR * 2.0 * f).sin() - 0.0051 * (DR * (m + mpr)).sin();
    c1 = c1 - 0.0074 * (DR * (m - mpr)).sin() + 0.0004 * (DR * (2.0 * f + m)).sin();
    c1 = c1 - 0.0004 * (DR * (2.0 * f - m)).sin() - 0.0006 * (DR * (2.0 * f + mpr)).sin();
    c1 = c1 + 0.0010 * (DR * (2.0 * f - mpr)).sin() + 0.0005 * (DR * (2.0 * mpr + m)).sin();
    let deltat = if t < -11.0 {
        0.001 + 0.000839 * t + 0.0002261 * t2 - 0.00000845 * t3 - 0.000000081 * t * t3
    } else {
        -0.000278 + 0.000265 * t + 0.000262 * t2
    };
    jd1 + c1 - deltat
}

fn new_moon_day(k: i64) -> i64 {
    (new_moon(k as f64) + 0.5 + TZ / 24.0).floor() as i64
}

fn sun_longitude(jdn: f64) -> f64 {
    let t = (jdn - 2451545.0) / 36525.0;
    let t2 = t * t;
    let m = 357.52910 + 35999.05030 * t - 0.0001559 * t2 - 0.00000048 * t * t2;
    let l0 = 280.46645 + 36000.76983 * t + 0.0003032 * t2;
    let mut dl = (1.914600 - 0.004817 * t - 0.000014 * t2) * (DR * m).sin();
    dl += (0.019993 - 0.000101 * t) * (DR * 2.0 * m).sin() + 0.000290 * (DR * 3.0 * m).sin();
    let l = (l0 + dl) * DR;
    l - PI * 2.0 * (l / (PI * 2.0)).floor()
}

fn sun_sector(day: i64) -> i64 {
    (sun_longitude(day as f64 - 0.5 - TZ / 24.0) / PI * 6.0).floor() as i64
}

fn lunar_month11(yy: i64) -> i64 {
    let off = jd_from_date(31, 12, yy) - 2415021;
    let k = (off as f64 / 29.530588853).floor() as i64;
    let nm = new_moon_day(k);
    if sun_sector(nm) >= 9 { new_moon_day(k - 1) } else { nm }
}

fn leap_month_offset(a11: i64) -> i64 {
    let k = ((a11 as f64 - 2415021.076998695) / 29.530588853 + 0.5).floor() as i64;
    let mut i = 1;
    let mut arc = sun_sector(new_moon_day(k + i));
    loop {
        let last = arc;
        i += 1;
        arc = sun_sector(new_moon_day(k + i));
        if !(arc != last && i < 14) {
            break;
        }
    }
    i - 1
}

/// Ngày âm -> ngày dương lịch.
pub fn lunar_to_solar(ld: i64, lm: i64, ly: i64, leap: bool) -> Option<NaiveDate> {
    let (a11, b11) = if lm < 11 { (lunar_month11(ly - 1), lunar_month11(ly)) } else { (lunar_month11(ly), lunar_month11(ly + 1)) };
    let k = (0.5 + (a11 as f64 - 2415021.076998695) / 29.530588853).floor() as i64;
    let mut off = lm - 11;
    if off < 0 {
        off += 12;
    }
    if b11 - a11 > 365 {
        let leap_off = leap_month_offset(a11);
        let mut leap_m = leap_off - 2;
        if leap_m < 0 {
            leap_m += 12;
        }
        if leap && lm != leap_m {
            return None;
        }
        if leap || off >= leap_off {
            off += 1;
        }
    } else if leap {
        return None;
    }
    Some(jd_to_date(new_moon_day(k + off) + ld - 1))
}

pub fn tet(year: i32) -> NaiveDate {
    lunar_to_solar(1, 1, year as i64, false).unwrap()
}

pub fn gio_to(year: i32) -> NaiveDate {
    lunar_to_solar(10, 3, year as i64, false).unwrap()
}

fn holidays_year(year: i32, qk_3_9: bool) -> BTreeSet<NaiveDate> {
    let t = tet(year);
    let mut days: Vec<NaiveDate> = (-1..4).map(|i| t + Duration::days(i)).collect();
    let ymd = |m, d| NaiveDate::from_ymd_opt(year, m, d).unwrap();
    days.extend([ymd(1, 1), gio_to(year), ymd(4, 30), ymd(5, 1), ymd(9, 2), if qk_3_9 { ymd(9, 3) } else { ymd(9, 1) }]);
    let mut out: BTreeSet<NaiveDate> = days.iter().copied().collect();
    days.sort();
    for d in days {
        if d.weekday().num_days_from_monday() >= 5 {
            let mut x = d + Duration::days(1);
            while x.weekday().num_days_from_monday() >= 5 || out.contains(&x) {
                x += Duration::days(1);
            }
            out.insert(x);
        }
    }
    out
}

pub struct Calendar {
    extra_off: BTreeSet<NaiveDate>,
    extra_work: BTreeSet<NaiveDate>,
    qk_3_9: bool,
    auto: bool,
    cache: std::cell::RefCell<std::collections::HashMap<i32, BTreeSet<NaiveDate>>>,
}

impl Calendar {
    pub fn new(cfg: &crate::config::Config) -> Calendar {
        let p = |k: &str| cfg.strs(k).iter().filter_map(|s| crate::timeutil::parse_date(s)).collect();
        Calendar {
            extra_off: p("ngay_nghi.them"),
            extra_work: p("ngay_nghi.lam_viec"),
            qk_3_9: cfg.s("ngay_nghi.quoc_khanh_them") == "3/9",
            auto: cfg.b_or("ngay_nghi.tu_dong_le_tet", true),
            cache: Default::default(),
        }
    }

    pub fn plain() -> Calendar {
        Calendar { extra_off: BTreeSet::new(), extra_work: BTreeSet::new(), qk_3_9: false, auto: true, cache: Default::default() }
    }

    fn auto_holiday(&self, d: NaiveDate) -> bool {
        let mut c = self.cache.borrow_mut();
        c.entry(d.year()).or_insert_with(|| holidays_year(d.year(), self.qk_3_9)).contains(&d)
    }

    pub fn is_holiday(&self, d: NaiveDate) -> bool {
        self.extra_off.contains(&d) || (self.auto && self.auto_holiday(d))
    }

    pub fn is_working(&self, d: NaiveDate) -> bool {
        self.extra_work.contains(&d) || (d.weekday().num_days_from_monday() < 5 && !self.is_holiday(d))
    }

    /// Ngày làm việc thứ n kể từ ngày sau `start`.
    pub fn add_working_days(&self, start: NaiveDate, n: i64) -> NaiveDate {
        let mut d = start;
        let mut left = n.max(0);
        while left > 0 {
            d += Duration::days(1);
            if self.is_working(d) {
                left -= 1;
            }
        }
        d
    }

    pub fn working_days_between(&self, a: NaiveDate, b: NaiveDate) -> i64 {
        if a == b {
            return 0;
        }
        let (lo, hi, sign) = if b > a { (a, b, 1) } else { (b, a, -1) };
        let mut n = 0;
        let mut d = lo;
        while d < hi {
            d += Duration::days(1);
            if self.is_working(d) {
                n += 1;
            }
        }
        sign * n
    }

    pub fn holidays_in(&self, year: i32) -> Vec<NaiveDate> {
        let mut s: BTreeSet<NaiveDate> = if self.auto { holidays_year(year, self.qk_3_9) } else { BTreeSet::new() };
        s.extend(self.extra_off.iter().filter(|d| d.year() == year));
        s.into_iter().collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn d(y: i32, m: u32, dd: u32) -> NaiveDate { NaiveDate::from_ymd_opt(y, m, dd).unwrap() }
    #[test]
    fn lunar() {
        assert_eq!(tet(2023), d(2023, 1, 22));
        assert_eq!(tet(2024), d(2024, 2, 10));
        assert_eq!(tet(2025), d(2025, 1, 29));
        assert_eq!(tet(2026), d(2026, 2, 17));
        assert_eq!(tet(2027), d(2027, 2, 6));
        assert_eq!(gio_to(2024), d(2024, 4, 18));
        assert_eq!(gio_to(2025), d(2025, 4, 7));
        assert_eq!(lunar_to_solar(15, 8, 2026, false), Some(d(2026, 9, 25)));
    }
    #[test]
    fn working_days() {
        let c = Calendar::plain();
        let h = c.holidays_in(2027);
        assert!(h.contains(&d(2027, 2, 10)) && h.contains(&d(2027, 5, 3)));
        assert_eq!(c.add_working_days(d(2026, 2, 12), 15), d(2026, 3, 12));
        assert_eq!(c.add_working_days(d(2026, 12, 25), 15), d(2027, 1, 18));
        assert_eq!(c.working_days_between(d(2026, 12, 22), d(2026, 12, 31)), 7);
        assert_eq!(c.working_days_between(d(2026, 12, 31), d(2026, 12, 22)), -7);
    }
}
