"""Tóm tắt bằng Claude (tùy chọn, cần mạng + API key). Cài: pip install anthropic

Khóa API: điền trong Cài đặt, hoặc đặt biến môi trường ANTHROPIC_API_KEY.
"""
import os
import re

PROMPT = """Bạn là trợ lý tóm tắt tài liệu công việc. Hãy đọc tài liệu "{name}" dưới đây và trả lời
bằng {lang}, ĐÚNG định dạng 2 dòng sau, không thêm gì khác:
TÓM TẮT: <tóm tắt tối đa {n} câu, nêu mục đích, nội dung chính, số liệu/kết luận quan trọng>
TỪ KHÓA: <tối đa {k} từ khóa, cách nhau bằng dấu phẩy>
{note}
<tai_lieu>
{text}
</tai_lieu>"""


def claude_summarize(text: str, cfg: dict, file_name: str = "") -> dict | None:
    import anthropic  # ImportError -> quay về offline

    ccfg = cfg.get("claude", {})
    scfg = cfg.get("summary", {})
    key = (ccfg.get("api_key") or "").strip()
    client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
    max_chars = int(scfg.get("max_chars", 200000))
    note = ""
    if len(text) >= max_chars:
        note = f"(Lưu ý: chỉ có {max_chars} ký tự đầu của tài liệu.)"
    prompt = PROMPT.format(name=file_name, lang=ccfg.get("language", "tiếng Việt"),
                           n=scfg.get("max_sentences", 3), k=scfg.get("max_keywords", 8),
                           note=note, text=text)
    params = dict(
        model=ccfg.get("model") or "claude-opus-5-5",
        max_tokens=2000,
        output_config={"effort": ccfg.get("effort", "low")},
        messages=[{"role": "user", "content": prompt}],
    )
    try:
        # Dự phòng phía máy chủ khi bị từ chối (refusal) -> tự chạy lại trên model khác
        resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"],
                                           fallbacks="default", **params)
    except TypeError:  # thư viện anthropic cũ chưa có tham số fallbacks
        resp = client.messages.create(**params)
    if resp.stop_reason == "refusal":
        return None
    out = "".join(b.text for b in resp.content if b.type == "text").strip()
    if not out:
        return None
    m_sum = re.search(r"TÓM TẮT\s*:\s*(.+?)(?:\n\s*TỪ KHÓA|$)", out, re.S | re.I)
    m_kw = re.search(r"TỪ KHÓA\s*:\s*(.+)", out, re.I)
    return {
        "summary": (m_sum.group(1) if m_sum else out).strip(),
        "keywords": m_kw.group(1).strip() if m_kw else "",
        "engine": "claude",
    }


def claude_available(cfg: dict) -> str:
    """Kiểm tra nhanh cấu hình; trả về chuỗi mô tả trạng thái."""
    try:
        import anthropic  # noqa: F401  (chỉ kiểm tra đã cài)
    except ImportError:
        return "Chưa cài thư viện: pip install anthropic"
    if not (cfg.get("claude", {}).get("api_key") or os.environ.get("ANTHROPIC_API_KEY")
            or os.environ.get("ANTHROPIC_AUTH_TOKEN") or os.environ.get("ANTHROPIC_PROFILE")):
        return ("Chưa thấy API key. Nếu đã đăng nhập bằng lệnh `ant auth login` thì vẫn dùng được; "
                "nếu chưa: chạy `ant auth login` hoặc điền API key trong Cài đặt / biến ANTHROPIC_API_KEY")
    return "Sẵn sàng (cần kết nối Internet khi tóm tắt)"


IMAGE_PROMPT = """Mô tả ngắn gọn bằng {lang} nội dung bức ảnh "{name}" (tối đa {n} câu): đây là gì,
có chữ/số liệu/văn bản nào quan trọng không (nếu là ảnh chụp tài liệu, hãy tóm tắt nội dung chữ).
Trả lời ĐÚNG định dạng 2 dòng:
TÓM TẮT: <mô tả>
TỪ KHÓA: <tối đa {k} từ khóa, cách nhau bằng dấu phẩy>"""

_MEDIA = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".jfif": "image/jpeg", ".png": "image/png",
          ".gif": "image/gif", ".webp": "image/webp"}


def _image_payload(path):
    """(media_type, bytes) — tự thu nhỏ ảnh lớn/định dạng lạ nếu có Pillow."""
    ext = os.path.splitext(path)[1].lower()
    size = os.path.getsize(path)
    if ext in _MEDIA and size <= 4_500_000:
        with open(path, "rb") as f:
            return _MEDIA[ext], f.read()
    try:
        import io
        from PIL import Image  # type: ignore
    except ImportError:
        return None
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((1568, 1568))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        return "image/jpeg", buf.getvalue()


def claude_describe_image(path: str, cfg: dict) -> dict | None:
    import base64

    import anthropic

    payload = _image_payload(path)
    if not payload:
        return None
    media, data = payload
    ccfg, scfg = cfg.get("claude", {}), cfg.get("summary", {})
    key = (ccfg.get("api_key") or "").strip()
    client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": media,
                                     "data": base64.standard_b64encode(data).decode()}},
        {"type": "text", "text": IMAGE_PROMPT.format(lang=ccfg.get("language", "tiếng Việt"),
                                                     name=os.path.basename(path),
                                                     n=scfg.get("max_sentences", 3),
                                                     k=scfg.get("max_keywords", 8))},
    ]
    params = dict(model=ccfg.get("model") or "claude-opus-5-5", max_tokens=2000,
                  output_config={"effort": ccfg.get("effort", "low")},
                  messages=[{"role": "user", "content": content}])
    try:
        resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"],
                                           fallbacks="default", **params)
    except TypeError:
        resp = client.messages.create(**params)
    if resp.stop_reason == "refusal":
        return None
    out = "".join(b.text for b in resp.content if b.type == "text").strip()
    m_sum = re.search(r"TÓM TẮT\s*:\s*(.+?)(?:\n\s*TỪ KHÓA|$)", out, re.S | re.I)
    m_kw = re.search(r"TỪ KHÓA\s*:\s*(.+)", out, re.I)
    return {"summary": (m_sum.group(1) if m_sum else out).strip(),
            "keywords": m_kw.group(1).strip() if m_kw else "", "engine": "claude"}
