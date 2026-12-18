"""Mẫu (form) đơn giản kiểu mustache:
  {{ten_bien}}                  -> giá trị
  {{#danh_sach}} … {{/danh_sach}} -> lặp cho từng phần tử (hoặc hiện nếu giá trị đúng)
  {{^bien}} … {{/bien}}         -> hiện khi biến rỗng / sai
"""
import re

SECTION = re.compile(r"\{\{([#^])\s*([\w.]+)\s*\}\}(.*?)\{\{/\s*\2\s*\}\}", re.S)
VAR = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


def _lookup(ctx_stack, name):
    for ctx in reversed(ctx_stack):
        if isinstance(ctx, dict) and name in ctx:
            return ctx[name]
    return ""


def render(template: str, context: dict, escape=None) -> str:
    return _render(template, [context], escape)


def _render(tpl, stack, escape):
    def sec(m):
        kind, name, inner = m.group(1), m.group(2), m.group(3)
        val = _lookup(stack, name)
        if kind == "^":
            return _render(inner, stack, escape) if not val else ""
        if isinstance(val, list):
            return "".join(_render(inner, stack + [item], escape) for item in val)
        if val:
            return _render(inner, stack + ([val] if isinstance(val, dict) else []), escape)
        return ""

    # Một lượt thay thế (đệ quy bên trong) để nội dung file không bị hiểu nhầm thành mẫu
    parts, pos = [], 0
    for m in SECTION.finditer(tpl):
        parts.append(_vars(tpl[pos:m.start()], stack, escape))
        parts.append(sec(m))
        pos = m.end()
    parts.append(_vars(tpl[pos:], stack, escape))
    return "".join(parts)


def _vars(tpl, stack, escape):

    def var(m):
        v = _lookup(stack, m.group(1))
        v = "" if v is None else str(v)
        return escape(v) if escape else v

    return VAR.sub(var, tpl)


def safe_format(pattern: str, values: dict) -> str:
    try:
        out = pattern.format(**values)
    except (KeyError, ValueError, IndexError):
        out = re.sub(r"\{(\w+)[^}]*\}", lambda m: str(values.get(m.group(1), "")), pattern)
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", out).strip(" .") or "BaoCao"
