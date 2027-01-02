//! Ngày tháng, số tuần ISO 8601, nhãn kỳ báo cáo (tiếng Việt).
use chrono::{Datelike, Duration, Local, NaiveDate, NaiveDateTime, TimeZone};

pub const VN_DAYS: [&str; 7] = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"];
pub const DAY_KEYS: [&str; 7] = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
pub const DAY_SHORT: [&str; 7] = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
pub const PERIODS: [(&str, &str); 7] = [("day", "Hôm nay"), ("yesterday", "Hôm qua"), ("week", "Tuần này"),
    ("last_week", "Tuần trước"), ("month", "Tháng này"), ("last_month", "Tháng trước"), ("range", "Tùy chọn")];

pub fn today() -> NaiveDate {
    Local::now().date_naive()
}

pub fn now_ts() -> f64 {
    let n = Local::now();
    n.timestamp() as f64 + n.timestamp_subsec_micros() as f64 / 1e6
}

pub fn fmt_date(d: NaiveDate) -> String {
    d.format("%d/%m/%Y").to_string()
}

pub fn ts_to_local(ts: f64) -> Option<NaiveDateTime> {
    Local.timestamp_opt(ts.floor() as i64, 0).single().map(|d| d.naive_local())
}

pub fn fmt_dt(ts: f64) -> String {
    ts_to_local(ts).map(|d| d.format("%d/%m/%Y %H:%M").to_string()).unwrap_or_default()
}

pub fn fmt_dt_opt(ts: Option<f64>) -> String {
    ts.map(fmt_dt).unwrap_or_default()
}

pub fn weekday_idx(d: NaiveDate) -> usize {
    d.weekday().num_days_from_monday() as usize
}

pub fn weekday_name(d: NaiveDate) -> &'static str {
    VN_DAYS[weekday_idx(d)]
}

#[derive(Clone, Copy, Debug)]
pub struct WeekInfo {
    pub year: i32,
    pub week: u32,
    pub monday: NaiveDate,
    pub sunday: NaiveDate,
    pub weeks_in_year: u32,
}

pub fn week_info(d: NaiveDate) -> WeekInfo {
    let iw = d.iso_week();
    let monday = d - Duration::days(weekday_idx(d) as i64);
    let wiy = NaiveDate::from_ymd_opt(iw.year(), 12, 28).unwrap().iso_week().week();
    WeekInfo { year: iw.year(), week: iw.week(), monday, sunday: monday + Duration::days(6), weeks_in_year: wiy }
}

pub fn monday_of_iso_week(year: i32, week: u32) -> NaiveDate {
    NaiveDate::from_isoywd_opt(year, week, chrono::Weekday::Mon).unwrap_or_else(today)
}

pub fn vn_full(d: NaiveDate) -> String {
    let w = week_info(d);
    format!("{}, ngày {:02} tháng {:02} năm {} (Tuần {:02}/{})", weekday_name(d), d.day(), d.month(), d.year(), w.week, w.year)
}

pub fn parse_date(s: &str) -> Option<NaiveDate> {
    let s = s.trim();
    let s = s.split_whitespace().next().unwrap_or("");
    for f in ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y"] {
        if let Ok(d) = NaiveDate::parse_from_str(s, f) {
            if d.year() > 1900 {
                return Some(d);
            }
        }
    }
    None
}

pub fn iso(d: NaiveDate) -> String {
    d.format("%Y-%m-%d").to_string()
}

pub fn from_iso(s: &str) -> Option<NaiveDate> {
    NaiveDate::parse_from_str(s.trim(), "%Y-%m-%d").ok()
}

/// (bắt đầu, kết thúc) — kết thúc tính cả ngày đó.
pub fn period_range(kind: &str, reference: Option<NaiveDate>, start: Option<NaiveDate>, end: Option<NaiveDate>) -> (NaiveDate, NaiveDate) {
    let r = reference.unwrap_or_else(today);
    match kind {
        "yesterday" => { let y = r - Duration::days(1); (y, y) }
        "week" => { let w = week_info(r); (w.monday, w.sunday) }
        "last_week" => { let w = week_info(r - Duration::days(7)); (w.monday, w.sunday) }
        "month" => {
            let first = r.with_day(1).unwrap();
            (first, last_of_month(first))
        }
        "last_month" => {
            let last = r.with_day(1).unwrap() - Duration::days(1);
            (last.with_day(1).unwrap(), last)
        }
        "year" => (NaiveDate::from_ymd_opt(r.year(), 1, 1).unwrap(), r),
        "range" => {
            let s = start.unwrap_or(r);
            let e = end.unwrap_or(s);
            if e < s { (e, s) } else { (s, e) }
        }
        _ => (r, r),
    }
}

pub fn last_of_month(d: NaiveDate) -> NaiveDate {
    let (y, m) = if d.month() == 12 { (d.year() + 1, 1) } else { (d.year(), d.month() + 1) };
    NaiveDate::from_ymd_opt(y, m, 1).unwrap() - Duration::days(1)
}

pub fn to_ts(d: NaiveDate) -> f64 {
    Local.from_local_datetime(&d.and_hms_opt(0, 0, 0).unwrap()).earliest()
        .map(|x| x.timestamp() as f64).unwrap_or(0.0)
}

pub fn to_ts_range(start: NaiveDate, end: NaiveDate) -> (f64, f64) {
    (to_ts(start), to_ts(end + Duration::days(1)))
}

pub fn period_label(start: NaiveDate, end: NaiveDate) -> String {
    if start == end {
        format!("{}, ngày {}", weekday_name(start), fmt_date(start))
    } else {
        format!("từ {} {} đến {} {}", weekday_name(start), fmt_date(start), weekday_name(end), fmt_date(end))
    }
}

/// Biến cho mẫu tên file: {kieu} {nam} {tuan:02d} {thang} {ngay} {tu} {den} {gio} {lap_luc}
pub fn name_vars(start: NaiveDate, end: NaiveDate, kieu: &str) -> Vec<(&'static str, String, i64)> {
    let w = week_info(start);
    let now = Local::now();
    vec![
        ("kieu", kieu.to_string(), -1),
        ("nam", w.year.to_string(), w.year as i64),
        ("tuan", w.week.to_string(), w.week as i64),
        ("thang", start.month().to_string(), start.month() as i64),
        ("ngay", start.day().to_string(), start.day() as i64),
        ("tu", start.format("%Y%m%d").to_string(), -1),
        ("den", end.format("%Y%m%d").to_string(), -1),
        ("gio", now.format("%H%M").to_string(), -1),
        ("lap_luc", now.format("%Y%m%d_%H%M").to_string(), -1),
    ]
}

/// Điền mẫu kiểu Python `{ten}` / `{ten:02d}`; ký tự cấm trong tên file được thay bằng "_".
pub fn safe_format(pattern: &str, vars: &[(&str, String, i64)]) -> String {
    let re = regex::Regex::new(r"\{(\w+)(?::0?(\d+)d)?\}").unwrap();
    let out = re.replace_all(pattern, |c: &regex::Captures| {
        let key = &c[1];
        match vars.iter().find(|v| v.0 == key) {
            Some((_, s, n)) => match (c.get(2), *n >= 0) {
                (Some(w), true) => format!("{:0width$}", n, width = w.as_str().parse().unwrap_or(0)),
                _ => s.clone(),
            },
            None => String::new(),
        }
    });
    let bad = regex::Regex::new(r#"[<>:"/\\|?*\x00-\x1f]"#).unwrap();
    let s = bad.replace_all(&out, "_").trim_matches(|c| c == ' ' || c == '.').to_string();
    if s.is_empty() { "BaoCao".into() } else { s }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn weeks() {
        let d = NaiveDate::from_ymd_opt(2026, 12, 31).unwrap();
        let w = week_info(d);
        assert_eq!((w.year, w.week, w.weeks_in_year), (2026, 53, 53));
        assert_eq!(week_info(NaiveDate::from_ymd_opt(2027, 1, 4).unwrap()).week, 1);
        assert_eq!(vn_full(d), "Thứ Năm, ngày 31 tháng 12 năm 2026 (Tuần 53/2026)");
        let v = name_vars(d, d, "Ngay");
        assert_eq!(safe_format("BC_{kieu}_{nam}-W{tuan:02d}_{tu}", &v), "BC_Ngay_2026-W53_20261231");
        assert_eq!(safe_format("a/b:{x}", &v), "a_b_");
    }
}
