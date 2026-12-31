"""Tóm tắt văn bản OFFLINE (trích câu quan trọng) + trích từ khóa, hỗ trợ tiếng Việt.

Nếu cấu hình engine = "claude" và có API key + mạng, dùng Claude; lỗi thì tự quay về offline.
"""
import logging
import math
import re
from collections import Counter

log = logging.getLogger("kiiscan")

STOP_VI = set("""
và của là có các cho được trong với những này một không đã để người khi đến từ theo
về như thì ra cũng nhưng tại nên đó vào làm lại sẽ phải nhiều hơn bị vì đang còn rất
chỉ mà nếu hay hoặc đây sau trên dưới thế nào gì ai bao mình chúng tôi ta họ anh chị em
năm tháng ngày giờ việc nơi lúc điều cùng bởi qua tới vẫn đều nữa thêm mỗi số trước
ông bà cái chiếc thứ loại nhau rồi hết luôn tuy do vậy thể ở mới cần nhằm đồng thời
""".split())
STOP_EN = set("""
the a an and or of to in on for with by is are was were be been being this that these
those it its as at from has have had not but if then so than which who whom what when
where why how all any each other some such no nor only own same too very can will just
should now into over under about after before between our your their his her we you they
i me my he she them us do does did done also more most may might must shall would could
""".split())
STOP = STOP_VI | STOP_EN

WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
SENT_RE = re.compile(r"(?<=[.!?…;])\s+|\n+")


def split_sentences(text: str) -> list:
    """Tách câu; ưu tiên câu văn đầy đủ (>= 5 từ), bỏ ô bảng / tiêu đề ngắn."""
    raw = [s.strip(" \t-•*#>|") for s in SENT_RE.split(text)]
    full = [s for s in raw if len(s) >= 20 and len(WORD_RE.findall(s)) >= 5]
    return full or [s for s in raw if len(s) >= 15 and len(WORD_RE.findall(s)) >= 3]


def words(text: str) -> list:
    return [w.lower() for w in WORD_RE.findall(text)]


def keywords(text: str, n: int = 8) -> list:
    ws = words(text)
    if not ws:
        return []
    first = {}
    for i, w in enumerate(ws):
        first.setdefault(w, i)
    uni = Counter(w for w in ws if w not in STOP and len(w) > 1)
    # tiếng Việt: từ ghép 2 âm tiết (vd: "báo cáo", "kế hoạch") mang nghĩa rõ hơn
    bi, bi_first = Counter(), {}
    for i, (a, b) in enumerate(zip(ws, ws[1:])):
        if a not in STOP and b not in STOP and len(a) > 1 and len(b) > 1:
            k = f"{a} {b}"
            bi[k] += 1
            bi_first.setdefault(k, i)
    chosen, used = [], set()
    for k in sorted((k for k, c in bi.items() if c >= 2), key=lambda k: (-bi[k], bi_first[k])):
        a, b = k.split()
        if a in used or b in used:  # bỏ cặp chồng lấn kiểu "án cầu" khi đã có "dự án"
            continue
        chosen.append(k)
        used |= {a, b}
        if len(chosen) >= n:
            return chosen
    rest = sorted((w for w in uni if w not in used), key=lambda w: (-uni[w], first[w]))
    strong = [w for w in rest if uni[w] >= 2]
    weak = [w for w in rest if uni[w] < 2 and len(w) > 3]
    return (chosen + strong + weak)[:n]


def summarize_offline(text: str, max_sentences: int = 3) -> str:
    sents = split_sentences(text)
    if not sents:
        t = re.sub(r"\s+", " ", text).strip()
        return (t[:300] + "…") if len(t) > 300 else t
    if len(sents) <= max_sentences:
        return " ".join(_clip(s) for s in sents)
    freq = Counter(w for w in words(text) if w not in STOP and len(w) > 1)
    if not freq:
        return " ".join(_clip(s) for s in sents[:max_sentences])
    top = freq.most_common(1)[0][1]
    scores = []
    n = len(sents)
    for i, s in enumerate(sents):
        ws = [w for w in words(s) if w not in STOP]
        if not ws:
            scores.append(0)
            continue
        score = sum(freq[w] / top for w in ws) / math.sqrt(len(ws))
        if i == 0:
            score *= 1.6           # câu đầu thường là tiêu đề / mục đích
        elif i < n * 0.15:
            score *= 1.2
        if len(s) > 400:
            score *= 0.7
        scores.append(score)
    best = sorted(range(n), key=lambda i: scores[i], reverse=True)[:max_sentences]
    return " ".join(_clip(sents[i]) for i in sorted(best))


def _clip(s: str, limit: int = 350) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > limit:
        return s[:limit].rsplit(" ", 1)[0] + "…"
    return s if s[-1:] in ".!?…:;" else s + "."


def summarize(text: str, cfg: dict, file_name: str = "") -> dict:
    """Trả về {'summary','keywords','word_count','engine'}."""
    scfg = cfg.get("summary", {})
    text = text or ""
    wc = len(words(text))
    if not text.strip():
        return {"summary": "", "keywords": "", "word_count": 0, "engine": "none"}
    if scfg.get("engine") == "claude":
        try:
            from .ai_claude import claude_summarize
            r = claude_summarize(text, cfg, file_name)
            if r:
                r["word_count"] = wc
                return r
        except Exception as e:  # mất mạng, thiếu khóa, thiếu thư viện… -> dùng offline
            log.warning("Claude không dùng được (%s) — chuyển sang tóm tắt offline", e)
    return {
        "summary": summarize_offline(text, int(scfg.get("max_sentences", 3))),
        "keywords": ", ".join(keywords(text, int(scfg.get("max_keywords", 8)))),
        "word_count": wc,
        "engine": "offline",
    }
