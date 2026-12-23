from difflib import SequenceMatcher

from app.schemas import DocType, OcrLine
from app.text import fold_text


KEYWORDS = {
    DocType.administrative: (("quyet dinh", 3), ("cong van", 3), ("thong bao", 3), ("noi nhan", 2), ("so ky hieu", 2), ("uy ban nhan dan", 2)),
    DocType.citizen_id: (("can cuoc cong dan", 4), ("can cuoc", 3), ("so dinh danh ca nhan", 3), ("noi cu tru", 2), ("que quan", 1), ("noi thuong tru", 2)),
    DocType.birth_certificate: (("giay khai sinh", 4), ("trich luc khai sinh", 4), ("ho ten cha", 2), ("ho ten me", 2), ("ngay dang ky", 2)),
}


def _match(text: str, keyword: str) -> float:
    if keyword in text:
        return 1.0
    words = text.split()
    parts = keyword.split()
    if len(parts) == 1:
        return max((SequenceMatcher(None, parts[0], word).ratio() for word in words), default=0)
    return max((SequenceMatcher(None, keyword, " ".join(words[i:i + len(parts)])).ratio() for i in range(max(1, len(words) - len(parts) + 1))), default=0)


def classify(lines: list[OcrLine]) -> tuple[DocType, float]:
    if not lines:
        return DocType.unknown, 0.0
    scores = {kind: 0.0 for kind in KEYWORDS}
    for line in lines:
        text = fold_text(line.text)
        for kind, keywords in KEYWORDS.items():
            for keyword, weight in keywords:
                if kind == DocType.administrative and keyword in ("quyet dinh", "cong van", "thong bao") and len(text.split()) > 4:
                    continue
                quality = _match(text, keyword)
                if quality >= 0.78:
                    scores[kind] += weight * quality * max(0.25, min(1.0, line.confidence))
    kind = max(scores, key=scores.get)
    total = sum(scores.values())
    score = scores[kind]
    if score < 2.5 or score / max(total, 1e-9) < 0.58:
        return DocType.unknown, 0.0 if score < 2.5 else round(score / total, 3)
    confidence = min(0.99, 0.55 + 0.1 * score + 0.15 * score / total)
    return kind, round(confidence, 3)

