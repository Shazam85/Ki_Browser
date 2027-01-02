//! Tóm tắt OFFLINE (trích câu quan trọng) + từ khóa, hỗ trợ từ ghép tiếng Việt. Cùng thuật toán bản Python.
use regex::Regex;
use std::collections::{HashMap, HashSet};
use std::sync::OnceLock;

const STOP_VI: &str = "và của là có các cho được trong với những này một không đã để người khi đến từ theo \
về như thì ra cũng nhưng tại nên đó vào làm lại sẽ phải nhiều hơn bị vì đang còn rất \
chỉ mà nếu hay hoặc đây sau trên dưới thế nào gì ai bao mình chúng tôi ta họ anh chị em \
năm tháng ngày giờ việc nơi lúc điều cùng bởi qua tới vẫn đều nữa thêm mỗi số trước \
ông bà cái chiếc thứ loại nhau rồi hết luôn tuy do vậy thể ở mới cần nhằm đồng thời";
const STOP_EN: &str = "the a an and or of to in on for with by is are was were be been being this that these \
those it its as at from has have had not but if then so than which who whom what when \
where why how all any each other some such no nor only own same too very can will just \
should now into over under about after before between our your their his her we you they \
i me my he she them us do does did done also more most may might must shall would could";

fn stop() -> &'static HashSet<&'static str> {
    static S: OnceLock<HashSet<&'static str>> = OnceLock::new();
    S.get_or_init(|| STOP_VI.split_whitespace().chain(STOP_EN.split_whitespace()).collect())
}

fn word_re() -> &'static Regex {
    static R: OnceLock<Regex> = OnceLock::new();
    R.get_or_init(|| Regex::new(r"[\p{L}\p{M}]+").unwrap())
}

pub fn words(text: &str) -> Vec<String> {
    word_re().find_iter(text).map(|m| m.as_str().to_lowercase()).collect()
}

fn n_words(s: &str) -> usize {
    word_re().find_iter(s).count()
}

fn clen(s: &str) -> usize {
    s.chars().count()
}

/// Tách câu: sau . ! ? … ; + khoảng trắng, hoặc xuống dòng.
fn raw_split(text: &str) -> Vec<String> {
    let mut out = vec![];
    let mut cur = String::new();
    let mut chars = text.chars().peekable();
    while let Some(c) = chars.next() {
        if c == '\n' {
            out.push(std::mem::take(&mut cur));
            while chars.peek() == Some(&'\n') {
                chars.next();
            }
            continue;
        }
        cur.push(c);
        if matches!(c, '.' | '!' | '?' | '…' | ';') && chars.peek().map(|n| n.is_whitespace()).unwrap_or(false) {
            out.push(std::mem::take(&mut cur));
            while chars.peek().map(|n| n.is_whitespace() && *n != '\n').unwrap_or(false) {
                chars.next();
            }
            if chars.peek() == Some(&'\n') {
                while chars.peek() == Some(&'\n') {
                    chars.next();
                }
            }
        }
    }
    out.push(cur);
    out.into_iter()
        .map(|s| s.trim_matches(|c: char| " \t-•*#>|".contains(c)).to_string())
        .collect()
}

pub fn split_sentences(text: &str) -> Vec<String> {
    let raw = raw_split(text);
    let full: Vec<String> = raw.iter().filter(|s| clen(s) >= 20 && n_words(s) >= 5).cloned().collect();
    if !full.is_empty() {
        return full;
    }
    raw.into_iter().filter(|s| clen(s) >= 15 && n_words(s) >= 3).collect()
}

pub fn keywords(text: &str, n: usize) -> Vec<String> {
    let ws = words(text);
    if ws.is_empty() {
        return vec![];
    }
    let st = stop();
    let mut first: HashMap<&str, usize> = HashMap::new();
    for (i, w) in ws.iter().enumerate() {
        first.entry(w.as_str()).or_insert(i);
    }
    let mut uni: HashMap<&str, usize> = HashMap::new();
    for w in &ws {
        if !st.contains(w.as_str()) && clen(w) > 1 {
            *uni.entry(w.as_str()).or_default() += 1;
        }
    }
    let mut bi: HashMap<String, usize> = HashMap::new();
    let mut bi_first: HashMap<String, usize> = HashMap::new();
    for (i, pair) in ws.windows(2).enumerate() {
        let (a, b) = (&pair[0], &pair[1]);
        if !st.contains(a.as_str()) && !st.contains(b.as_str()) && clen(a) > 1 && clen(b) > 1 {
            let k = format!("{a} {b}");
            *bi.entry(k.clone()).or_default() += 1;
            bi_first.entry(k).or_insert(i);
        }
    }
    let mut cands: Vec<&String> = bi.iter().filter(|(_, &c)| c >= 2).map(|(k, _)| k).collect();
    cands.sort_by_key(|k| (std::cmp::Reverse(bi[*k]), bi_first[*k]));
    let mut chosen: Vec<String> = vec![];
    let mut used: HashSet<String> = HashSet::new();
    for k in cands {
        let (a, b) = k.split_once(' ').unwrap();
        if used.contains(a) || used.contains(b) {
            continue;
        }
        chosen.push(k.clone());
        used.insert(a.to_string());
        used.insert(b.to_string());
        if chosen.len() >= n {
            return chosen;
        }
    }
    let mut rest: Vec<&str> = uni.keys().copied().filter(|w| !used.contains(*w)).collect();
    rest.sort_by_key(|w| (std::cmp::Reverse(uni[w]), first[w]));
    let strong = rest.iter().filter(|w| uni[**w] >= 2).map(|w| w.to_string());
    let weak = rest.iter().filter(|w| uni[**w] < 2 && clen(w) > 3).map(|w| w.to_string());
    chosen.into_iter().chain(strong).chain(weak).take(n).collect()
}

fn ws_collapse(s: &str) -> String {
    s.split_whitespace().collect::<Vec<_>>().join(" ")
}

fn clip(s: &str, limit: usize) -> String {
    let s = ws_collapse(s);
    if clen(&s) > limit {
        let cut: String = s.chars().take(limit).collect();
        let head = match cut.rfind(' ') { Some(i) => cut[..i].to_string(), None => cut };
        return head + "…";
    }
    match s.chars().last() {
        Some(c) if ".!?…:;".contains(c) => s,
        _ => s + ".",
    }
}

pub fn summarize_offline(text: &str, max_sentences: usize) -> String {
    let sents = split_sentences(text);
    if sents.is_empty() {
        let t = ws_collapse(text);
        return if clen(&t) > 300 { t.chars().take(300).collect::<String>() + "…" } else { t };
    }
    if sents.len() <= max_sentences {
        return sents.iter().map(|s| clip(s, 350)).collect::<Vec<_>>().join(" ");
    }
    let st = stop();
    let mut freq: HashMap<String, f64> = HashMap::new();
    for w in words(text) {
        if !st.contains(w.as_str()) && clen(&w) > 1 {
            *freq.entry(w).or_default() += 1.0;
        }
    }
    if freq.is_empty() {
        return sents.iter().take(max_sentences).map(|s| clip(s, 350)).collect::<Vec<_>>().join(" ");
    }
    let top = freq.values().cloned().fold(0.0, f64::max);
    let n = sents.len();
    let scores: Vec<f64> = sents.iter().enumerate().map(|(i, s)| {
        let ws: Vec<String> = words(s).into_iter().filter(|w| !st.contains(w.as_str())).collect();
        if ws.is_empty() {
            return 0.0;
        }
        let mut sc = ws.iter().map(|w| freq.get(w).copied().unwrap_or(0.0) / top).sum::<f64>() / (ws.len() as f64).sqrt();
        if i == 0 { sc *= 1.6 } else if (i as f64) < n as f64 * 0.15 { sc *= 1.2 }
        if clen(s) > 400 { sc *= 0.7 }
        sc
    }).collect();
    let mut idx: Vec<usize> = (0..n).collect();
    idx.sort_by(|a, b| scores[*b].partial_cmp(&scores[*a]).unwrap_or(std::cmp::Ordering::Equal));
    let mut best: Vec<usize> = idx.into_iter().take(max_sentences).collect();
    best.sort();
    best.iter().map(|&i| clip(&sents[i], 350)).collect::<Vec<_>>().join(" ")
}

pub struct Summary {
    pub summary: String,
    pub keywords: String,
    pub word_count: i64,
    pub engine: String,
}

pub fn summarize(text: &str, cfg: &crate::config::Config) -> Summary {
    let wc = words(text).len() as i64;
    if text.trim().is_empty() {
        return Summary { summary: String::new(), keywords: String::new(), word_count: 0, engine: "none".into() };
    }
    Summary {
        summary: summarize_offline(text, cfg.i("summary.max_sentences", 3).max(1) as usize),
        keywords: keywords(text, cfg.i("summary.max_keywords", 8).max(1) as usize).join(", "),
        word_count: wc,
        engine: "offline".into(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn basic() {
        let t = "Dự án cầu Nhật Tân đã hoàn thành 80% khối lượng thi công phần trụ cầu trong tháng 12.\n\
                 Ban quản lý dự án đề xuất tăng ca để kịp tiến độ bàn giao vào quý 1 năm 2027.\n\
                 Dự án cầu Nhật Tân cần bổ sung kinh phí cho hạng mục chiếu sáng trên cầu.\n\
                 Thời tiết tháng 12 thuận lợi cho công tác thi công ngoài trời của dự án.";
        // kết quả phải trùng bản Python
        assert_eq!(keywords(t, 5), vec!["dự án", "cầu nhật", "thi công", "tân", "hoàn"]);
        assert_eq!(summarize_offline(t, 2), "Dự án cầu Nhật Tân đã hoàn thành 80% khối lượng thi công phần trụ cầu trong tháng 12. \
Dự án cầu Nhật Tân cần bổ sung kinh phí cho hạng mục chiếu sáng trên cầu.");
        assert_eq!(split_sentences("Câu một có đủ năm từ trở lên. Câu hai cũng đủ năm từ nhé!").len(), 2);
    }
}
