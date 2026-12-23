import re
import unicodedata
from datetime import date
from difflib import SequenceMatcher


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "")
    return re.sub(r"\s+", " ", text).strip()


def fold_text(text: str) -> str:
    text = normalize_text(text).casefold().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def fold_with_offsets(text: str) -> tuple[str, list[int]]:
    folded = []
    offsets = []
    for index, character in enumerate(normalize_text(text)):
        value = unicodedata.normalize("NFD", character.casefold().replace("đ", "d"))
        for part in value:
            if unicodedata.category(part) != "Mn":
                folded.append(part)
                offsets.append(index)
    return "".join(folded), offsets


def find_label(text: str, alias: str) -> tuple[int, int] | None:
    """Tìm vị trí nhãn, bỏ qua dấu và khoảng trắng."""
    folded, offsets = fold_with_offsets(text)
    letters = [i for i, char in enumerate(folded) if char.isalnum()]
    target = [char for char in fold_text(alias) if char.isalnum()]
    size = len(target)
    allowed_errors = 1 if size >= 8 else 0
    for start in range(len(letters) - size + 1):
        first = letters[start]
        last = letters[start + size - 1]
        if first > 0 and folded[first - 1].isalnum():
            continue
        rest = folded[last + 1:]
        # Nhãn tiếng Anh có thể dính liền: "Ngày sinhDate of Birth".
        if rest[:1].isalpha() and not re.match(r"date|expires|full|address|class|nationality|place|sex", rest):
            continue
        if size <= 2 and (start > 0 or not re.match(r"\s*([:./]|[il17|]?\s*no\b|\d{12}|$)", rest)):
            continue
        errors = sum(folded[letters[start + i]] != target[i] for i in range(size))
        if errors <= allowed_errors:
            return offsets[first], offsets[last] + 1
    # Nhãn dài ở đầu dòng bị thừa hoặc thiếu ký tự, ví dụ "Nơi thường trúi".
    words = list(re.finditer(r"\w+", folded))[:len(fold_text(alias).split())]
    if size >= 11 and words and words[0].start() == 0:
        start, stop = words[0].start(), words[-1].end()
        found = "".join(char for char in folded[start:stop] if char.isalnum())
        if SequenceMatcher(None, found, "".join(target)).ratio() >= 0.92:
            return offsets[start], offsets[stop - 1] + 1
    return None


def parse_date(text: str) -> str | None:
    text = normalize_text(text)
    patterns = (
        r"(?<!\d)(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{4})(?!\d)",
        r"(?<!\d)(\d{1,2})\s*-\s*(\d{1,2})\s*-\s*(\d{4})(?!\d)",
        r"(?<!\d)(\d{1,2})\s*\.\s*(\d{1,2})\s*\.\s*(\d{4})(?!\d)",
        r"(?:ngay\s+)?(\d{1,2})\s+thang\s+(\d{1,2})\s+nam\s+(\d{4})",
    )
    folded = fold_text(text)
    for pattern in patterns:
        match = re.search(pattern, folded)
        if match:
            day, month, year = map(int, match.groups())
            try:
                return date(year, month, day).isoformat()
            except ValueError:
                return None
    return None

