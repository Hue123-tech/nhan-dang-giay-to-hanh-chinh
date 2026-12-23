from difflib import SequenceMatcher
import re

from app.schemas import DocType, OcrLine
from app.text import fold_text


KEYWORDS = {
    DocType.administrative: (("quyet dinh", 3), ("cong van", 3), ("thong bao", 3), ("noi nhan", 2), ("so ky hieu", 2), ("uy ban nhan dan", 2)),
    DocType.citizen_id: (("can cuoc cong dan", 4), ("can cuoc", 3), ("so dinh danh ca nhan", 3), ("noi cu tru", 2), ("que quan", 1), ("noi thuong tru", 2)),
    DocType.birth_certificate: (("giay khai sinh", 4), ("trich luc khai sinh", 4), ("ho ten cha", 2), ("ho ten me", 2), ("ngay dang ky", 2)),
    DocType.driver_license: (("giay phep lai xe", 5), ("driver's license", 3), ("hang/class", 2)),
}

# Tên loại đứng riêng một dòng ở đầu văn bản hành chính.
ADMIN_TITLES = {"quyet dinh", "thong bao", "cong van", "nghi dinh", "nghi quyet", "thong tu", "chi thi", "to trinh",
                "bao cao", "ke hoach", "giay moi", "bien ban"}
# Tên giấy tờ chỉ được tính ở dòng ngắn, vì văn bản khác có thể nhắc đến chúng trong câu dài.
CARD_TITLES = {"can cuoc cong dan", "can cuoc", "giay khai sinh", "trich luc khai sinh", "giay phep lai xe",
               "driver's license"}


def _match(text: str, keyword: str) -> float:
    if keyword in text:
        return 1.0
    # Từ khóa ngắn phải khớp chính xác: "căn cứ" rất giống "căn cước", "cơ quan" giống "quê quán".
    if len(keyword) < 10:
        return 0.0
    words = text.split()
    parts = keyword.split()
    if len(parts) == 1:
        return max((SequenceMatcher(None, parts[0], word).ratio() for word in words), default=0)
    return max((SequenceMatcher(None, keyword, " ".join(words[i:i + len(parts)])).ratio() for i in range(max(1, len(words) - len(parts) + 1))), default=0)


def classify(lines: list[OcrLine]) -> tuple[DocType, float]:
    if not lines:
        return DocType.unknown, 0.0
    folded = [fold_text(line.text) for line in lines]
    motto = {"cong hoa xa hoi chu nghia viet nam", "doc lap tu do hanh phuc"}
    usable = [text for text in folded if text not in motto]
    if not usable:
        return DocType.unknown, 0.0
    has_number = any(re.search(r"\b\d+\s*/\s*(?:\d{4}\s*/\s*)?[a-z][a-z0-9./-]*", text) for text in usable)
    has_letter_marker = any(text.startswith(("v/v", "kinh gui")) for text in usable)
    has_title = any(text.strip(" :.") in ADMIN_TITLES for text in usable)
    if has_number and has_letter_marker and not has_title:
        return DocType.administrative, 0.9
    if has_number and has_title:
        return DocType.administrative, 0.95
    scores = {kind: 0.0 for kind in KEYWORDS}
    for line, text in zip(lines, folded):
        if text in motto:
            continue
        for kind, keywords in KEYWORDS.items():
            for keyword, weight in keywords:
                if kind == DocType.administrative and keyword in ("quyet dinh", "cong van", "thong bao") and len(text.split()) > 4:
                    continue
                if keyword in CARD_TITLES and len(text.split()) > 7:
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

