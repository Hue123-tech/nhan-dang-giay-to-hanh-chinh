"""Ghép nhãn với giá trị, dùng chung cho căn cước công dân và giấy khai sinh.

Ý tưởng: cắt mỗi dòng OCR thành các đoạn tại vị trí nhãn ("Họ và tên", "Ngày sinh"...),
sau đó tìm giá trị theo thứ tự: ngay sau nhãn, bên phải nhãn, rồi dòng bên dưới nhãn.
"""

import re
import statistics
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.schemas import Field, OcrLine
from app.text import find_label, fold_text, normalize_text, parse_date

ENGLISH_WORDS = ("no", "full", "name", "date", "of", "birth", "ofbirth", "sex", "nationality", "place",
                 "origin", "oforigin", "residence", "ofresidence", "expiry", "ofexpiry",
                 "expires", "address", "class")
ENGLISH_LABELS = ("full name", "date of birth", "sex", "nationality", "place of origin", "place of residence",
                  "address", "class", "expires", "date of expiry")
LABEL_MARKS = " :;.-"
LICENSE_CLASS = r"\b(?:A[1-4]?|B[12E]?|C1E|C[1E]?|D[12]E|D[12E]?|F[BCDE]2?)\b"


@dataclass
class Segment:
    """Một đoạn chữ: nhãn (nếu có) và phần chữ đi kèm."""

    label: str | None
    text: str
    line_index: int
    page: int
    x0: float
    y0: float
    x1: float
    y1: float


def line_height(lines: list[OcrLine]) -> float:
    """Chiều cao dòng trung vị, dùng làm đơn vị đo thay cho số pixel cố định."""
    return max(1.0, statistics.median(line.bbox.y1 - line.bbox.y0 for line in lines))


def is_watermark(line: OcrLine) -> bool:
    return fold_text(line.text).strip(" .:-") == "mau"


def is_english_label(word: str) -> bool:
    """Từ thuộc phần nhãn tiếng Anh, kể cả khi OCR đọc sai vài ký tự."""
    word = word.lower()
    # "of origin", "of birth" hay bị đọc dính và sai; tiếng Việt không có từ bắt đầu bằng "of".
    if word.startswith("of"):
        return True
    similar = max(SequenceMatcher(None, word, item).ratio() for item in ENGLISH_WORDS)
    return similar >= (1.0 if len(word) <= 4 else 0.75)


def strip_english(text: str) -> str:
    """Bỏ phần nhãn tiếng Anh như "/ Full name:" đứng trước giá trị.

    Dấu "/" in nghiêng trên thẻ thật hay bị đọc thành "I", "l", "1", "7", "|", "[" hoặc mất hẳn.
    """
    separator = re.match(r"\s*(?:[/\\\[\](]|[Il17|](?=\s))?", text)
    rest = text[separator.end():]
    found = False
    while word := re.match(r"[\s.:]*([A-Za-z]+)(?!\w)", rest):
        if not is_english_label(word.group(1)):
            break
        rest = rest[word.end():]
        found = True
    if not found and separator.group().strip():
        # Cả cụm bị đọc méo, ví dụ "[Fuái name" thay cho "/ Full name".
        words = list(re.finditer(r"\S+", rest))
        for label in ENGLISH_LABELS:
            size = len(label.split())
            if len(words) >= size:
                start = fold_text(rest[:words[size - 1].end()]).strip(LABEL_MARKS)
                if len(label) >= 7 and SequenceMatcher(None, start, label).ratio() >= 0.7:
                    return rest[words[size - 1].end():].strip(LABEL_MARKS)
    if not found and separator.group().strip() != "/":
        return text.strip(LABEL_MARKS)
    return rest.strip(LABEL_MARKS)


def split_line(line: OcrLine, index: int, labels: dict[str, tuple[str, ...]]) -> list[Segment]:
    """Cắt một dòng OCR thành các đoạn theo nhãn, nhãn dài được ưu tiên."""
    text = normalize_text(line.text)
    pairs = [(alias, key) for key, aliases in labels.items() for alias in aliases]
    found = []
    for alias, key in sorted(pairs, key=lambda pair: -len(pair[0])):
        match = find_label(text, alias)
        if match and all(match[1] <= start or match[0] >= end for start, end, _ in found):
            found.append((*match, key))
    found.sort()
    cuts = [(0, 0, None)] if not found or found[0][0] > 0 else []
    cuts += found
    scale = (line.bbox.x1 - line.bbox.x0) / max(1, len(text))
    segments = []
    for position, (start, end, key) in enumerate(cuts):
        stop = cuts[position + 1][0] if position + 1 < len(cuts) else len(text)
        value = strip_english(text[end:stop]) if key else text[start:stop].strip()
        if key or value:
            segments.append(Segment(key, value, index, line.page, line.bbox.x0 + start * scale, line.bbox.y0,
                                    line.bbox.x0 + stop * scale, line.bbox.y1))
    return segments


def split_lines(lines: list[OcrLine], labels: dict[str, tuple[str, ...]]) -> list[Segment]:
    segments = []
    for index, line in enumerate(lines):
        if not is_watermark(line):
            segments += split_line(line, index, labels)
    return sorted(segments, key=lambda item: (item.page, item.y0, item.x0))


def next_below(current: Segment, left: float, segments: list[Segment], max_gap: float, height: float,
               indent: float) -> Segment | None:
    """Đoạn gần nhất bên dưới trong cùng cột. Gặp nhãn khác thì dừng."""
    below = [item for item in segments
             if item.page == current.page and item.y0 > current.y0 + height * 0.5
             and item.y0 - current.y1 <= max_gap and abs(item.x0 - left) <= indent]
    nearest = min(below, key=lambda item: item.y0, default=None)
    return nearest if nearest and nearest.label is None else None


def next_right(current: Segment, segments: list[Segment], height: float, reach: float = 8,
               offset: float = 0, slack: float = 0.6) -> Segment | None:
    """Đoạn kế bên phải trên cùng hàng. Gặp nhãn khác thì dừng.

    offset là độ lệch dọc chung giữa chữ điền vào và nhãn in sẵn trên mẫu giấy.
    """
    middle = (current.y0 + current.y1) / 2
    right = [item for item in segments
             if item.page == current.page and item is not current and -height * 0.5 <= item.x0 - current.x1 <= height * reach
             and abs((item.y0 + item.y1) / 2 - middle - (0 if item.label else offset)) <= height * slack]
    # Chữ cao gấp đôi nhãn là con dấu hoặc chữ đóng chìm, không phải thông tin điền vào.
    right = [item for item in right if item.y1 - item.y0 <= 2 * max(height, current.y1 - current.y0)]
    nearest = min(right, key=lambda item: item.x0, default=None)
    return nearest if nearest and nearest.label is None else None


def fill_offset(segments: list[Segment], height: float) -> float:
    """Độ lệch dọc giữa chữ điền và nhãn. Chữ viết tay hoặc đánh máy thường không nằm đúng hàng in sẵn."""
    shifts = []
    for label in segments:
        if label.label is None or label.text:
            continue
        middle = (label.y0 + label.y1) / 2
        near = [(item.y0 + item.y1) / 2 - middle for item in segments
                if item.label is None and item.page == label.page and 0 <= item.x0 - label.x1 <= height * 8]
        near = [shift for shift in near if abs(shift) <= height]
        if near:
            shifts.append(min(near, key=abs))
    return statistics.median(shifts) if len(shifts) >= 4 else 0.0


def read_value(label: Segment, segments: list[Segment], height: float, kind: str, offset: float = 0) -> tuple[str, list[int]]:
    """Đọc giá trị của một nhãn, trả về chữ và các dòng OCR đã dùng."""
    multiline = kind in ("multiline", "indented")
    # Địa chỉ trên giấy phép lái xe in lùi vào so với nhãn.
    indent = height * (6 if kind == "indented" else 2)
    parts = [label.text] if convert(label.text, kind) else []
    used = [label.line_index]
    current = label
    if not parts:
        if kind == "indented":
            right = next_right(label, segments, height, reach=16, slack=1.2)
        else:
            right = next_right(label, segments, height, offset=offset)
        below = next_below(label, label.x0, segments, height * 2, height, indent)
        found = next((item for item in (right, below) if item and convert(item.text, kind)), None)
        if not found:
            return "", used
        parts.append(found.text)
        used.append(found.line_index)
        current = found
    while multiline:
        found = next_below(current, label.x0, segments, height * 1.2, height, indent)
        if not found:
            break
        parts.append(found.text)
        used.append(found.line_index)
        current = found
    return normalize_text(" ".join(parts)), used


def fix_name_case(value: str) -> str:
    """Tên in hoa nhưng OCR đọc lẫn chữ thường thì đưa về in hoa."""
    letters = [char for char in value if char.isalpha()]
    upper = sum(char.isupper() for char in letters)
    has_upper_word = any(len(word) > 1 and word.isupper() for word in value.split())
    return value.upper() if letters and has_upper_word and upper / len(letters) >= 0.4 else value


def convert(value: str, kind: str) -> str | None:
    """Kiểm tra và chuẩn hóa giá trị theo kiểu của trường."""
    if kind == "date":
        return parse_date(value)
    if kind == "id_number":
        digits = value.replace(" ", "")
        return digits if re.fullmatch(r"\d{12}", digits) else None
    if kind == "nationality" and fold_text(value) == "viet":
        return "Việt Nam"
    if kind == "indented":
        return value if " " in value.strip() else None  # Địa chỉ luôn có từ hai từ trở lên.
    if kind == "expiry":
        return "Không thời hạn" if "khong thoi han" in fold_text(value) else parse_date(value)
    if kind == "license_class":
        classes = re.findall(LICENSE_CLASS, re.sub(r"\bA[Il]\b", "A1", value))
        return ", ".join(dict.fromkeys(classes)) or None
    if kind == "name":
        return fix_name_case(value) if value and not re.search(r"\d", value) else None
    return value or None


def read_field(name: str, label: str, kind: str, segments: list[Segment], all_segments: list[Segment],
               lines: list[OcrLine], offset: float = 0) -> Field:
    """Lấy trường từ nhãn đầu tiên cho giá trị hợp lệ. Không tìm thấy thì để trống."""
    for segment in segments:
        if segment.label != name:
            continue
        raw, used = read_value(segment, all_segments, line_height(lines), kind, offset)
        value = convert(raw, kind)
        if value:
            confidence = min(max(0.0, min(1.0, lines[i].confidence)) for i in used)
            return Field(name=name, label=label, value=value, raw=value, confidence=round(confidence, 3), line_indexes=used)
    return Field(name=name, label=label)
