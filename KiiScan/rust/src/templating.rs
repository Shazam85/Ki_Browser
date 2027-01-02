//! Mẫu kiểu mustache: {{bien}}, {{#ds}}…{{/ds}} (lặp / hiện khi đúng), {{^bien}}…{{/bien}} (hiện khi rỗng).
//! Một lượt thay thế để nội dung file không bị hiểu nhầm thành mẫu.
use serde_json::Value;

fn truthy(v: &Value) -> bool {
    match v {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64().map(|f| f != 0.0).unwrap_or(false),
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => !o.is_empty(),
    }
}

fn lookup<'a>(stack: &[&'a Value], name: &str) -> Option<&'a Value> {
    for ctx in stack.iter().rev() {
        if let Some(v) = ctx.get(name) {
            return Some(v);
        }
    }
    None
}

pub fn to_text(v: &Value) -> String {
    match v {
        Value::Null => String::new(),
        Value::String(s) => s.clone(),
        Value::Bool(b) => if *b { "True".into() } else { String::new() },
        Value::Number(n) => n.to_string(),
        other => other.to_string(),
    }
}

pub fn render(tpl: &str, ctx: &Value) -> String {
    render_stack(tpl, &[ctx])
}

fn is_name(s: &str) -> bool {
    !s.is_empty() && s.chars().all(|c| c.is_alphanumeric() || c == '_' || c == '.')
}

/// Tìm thẻ `{{kind name}}` mở tại vị trí i; trả về (kind, name, độ dài thẻ).
fn open_tag(s: &str) -> Option<(char, String, usize)> {
    let end = s.find("}}")?;
    let inner = s[2..end].trim();
    let kind = inner.chars().next()?;
    if kind != '#' && kind != '^' {
        return None;
    }
    let name = inner[kind.len_utf8()..].trim();
    if !is_name(name) {
        return None;
    }
    Some((kind, name.to_string(), end + 2))
}

fn find_close(s: &str, name: &str) -> Option<(usize, usize)> {
    // thẻ đóng {{/name}} đầu tiên (giống regex không tham của bản Python)
    let mut pos = 0;
    while let Some(i) = s[pos..].find("{{/") {
        let st = pos + i;
        if let Some(e) = s[st..].find("}}") {
            if s[st + 3..st + e].trim() == name {
                return Some((st, st + e + 2));
            }
            pos = st + 3;
        } else {
            break;
        }
    }
    None
}

fn render_stack(tpl: &str, stack: &[&Value]) -> String {
    let mut out = String::with_capacity(tpl.len());
    let mut rest = tpl;
    loop {
        // tìm thẻ mở section kế tiếp
        let mut found = None;
        let mut search = 0;
        while let Some(i) = rest[search..].find("{{") {
            let at = search + i;
            if let Some((kind, name, len)) = open_tag(&rest[at..]) {
                if let Some((cs, ce)) = find_close(&rest[at + len..], &name) {
                    found = Some((at, kind, name, len, cs, ce));
                    break;
                }
            }
            search = at + 2;
        }
        match found {
            None => {
                out.push_str(&vars(rest, stack));
                return out;
            }
            Some((at, kind, name, len, cs, ce)) => {
                out.push_str(&vars(&rest[..at], stack));
                let body_start = at + len;
                let inner = &rest[body_start..body_start + cs];
                let val = lookup(stack, &name);
                let t = val.map(truthy).unwrap_or(false);
                if kind == '^' {
                    if !t {
                        out.push_str(&render_stack(inner, stack));
                    }
                } else if let Some(Value::Array(items)) = val {
                    for it in items {
                        let mut st: Vec<&Value> = stack.to_vec();
                        st.push(it);
                        out.push_str(&render_stack(inner, &st));
                    }
                } else if t {
                    let mut st: Vec<&Value> = stack.to_vec();
                    if let Some(v @ Value::Object(_)) = val {
                        st.push(v);
                    }
                    out.push_str(&render_stack(inner, &st));
                }
                rest = &rest[body_start + ce..];
            }
        }
    }
}

fn vars(s: &str, stack: &[&Value]) -> String {
    let mut out = String::with_capacity(s.len());
    let mut rest = s;
    while let Some(i) = rest.find("{{") {
        out.push_str(&rest[..i]);
        let after = &rest[i + 2..];
        match after.find("}}") {
            Some(e) if is_name(after[..e].trim()) => {
                out.push_str(&lookup(stack, after[..e].trim()).map(to_text).unwrap_or_default());
                rest = &after[e + 2..];
            }
            _ => {
                out.push_str("{{");
                rest = after;
            }
        }
    }
    out.push_str(rest);
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[test]
    fn mustache() {
        let c = json!({"a": "X", "ds": [{"n": 1}, {"n": 2}], "rong": [], "f": false, "o": {"k": "v"}});
        assert_eq!(render("{{a}}-{{#ds}}[{{n}}{{a}}]{{/ds}}", &c), "X-[1X][2X]");
        assert_eq!(render("{{^rong}}trống{{/rong}}{{#f}}no{{/f}}{{#o}}{{k}}{{/o}}", &c), "trốngv");
        assert_eq!(render("{{ khong }}|{{#x}}", &c), "|{{#x}}");
        // nội dung biến không bị hiểu thành mẫu
        let c2 = json!({"t": "{{a}}", "a": "Y"});
        assert_eq!(render("{{t}}", &c2), "{{a}}");
    }
}
