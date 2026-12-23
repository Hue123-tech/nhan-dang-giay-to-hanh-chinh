"""Ghép nhãn với giá trị, dùng chung cho căn cước công dân và giấy khai sinh.

Ý tưởng: cắt mỗi dòng OCR thành các đoạn tại vị trí nhãn ("Họ và tên", "Ngày sinh"...),
sau đó tìm giá trị theo thứ tự: ngay sau nhãn, bên phải nhãn, rồi dòng bên dưới nhãn.
"""

import re
import statistics
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.schemas import Field, OcrLine
from app.text import fold_text, fold_with_offsets, normalize_text, parse_date

ENGLISH_WORDS = ("no", "full", "name", "date", "of", "birth", "ofbirth", "sex", "nationality", "place",
                 "origin", "oforigin", "residence", "ofresidence", "expiry", "ofexpiry")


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


def find_label(text: str, alias: str) -> tuple[int, int] | None:
    """Tìm nhãn trong dòng, bỏ qua dấu, khoảng trắng và cho phép sai một ký tự ở nhãn dài."""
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
        if rest[:1].isalpha():
            continue
        if size <= 2 and (start > 0 or not re.match(r"\s*([:./]|\d{12}|$)", rest)):
            continue
        errors = sum(folded[letters[start + i]] != target[i] for i in range(size))
        if errors <= allowed_errors:
            return offsets[first], offsets[last] + 1
    return None


def strip_english(text: str) -> str:
    """Bỏ phần nhãn tiếng Anh như "/ Full name:" đứng trước giá trị."""
    rest = text.lstrip()
    if not rest.startswith("/"):
        return rest.strip(" :.-")
    rest = rest[1:]
    while True:
        word = re.match(r"[\s.:]*([A-Za-z]+)", rest)
        if not word:
            break
        name = word.group(1).lower()
        similar = max(SequenceMatcher(None, name, item).ratio() for item in ENGLISH_WORDS)
        if similar < (1.0 if len(name) <= 4 else 0.75):
            break
        rest = rest[word.end():]
    return rest.strip(" :.-")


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


def next_below(current: Segment, left: float, segments: list[Segment], max_gap: float, height: float) -> Segment | None:
    """Đoạn gần nhất bên dưới trong cùng cột. Gặp nhãn khác thì dừng."""
    below = [item for item in segments
             if item.page == current.page and item.y0 > current.y0 + height * 0.5
             and item.y0 - current.y1 <= max_gap and abs(item.x0 - left) <= height * 2]
    nearest = min(below, key=lambda item: item.y0, default=None)
    return nearest if nearest and nearest.label is None else None


def next_right(current: Segment, segments: list[Segment], height: float) -> Segment | None:
    """Đoạn kế bên phải trên cùng hàng. Gặp nhãn khác thì dừng."""
    middle = (current.y0 + current.y1) / 2
    right = [item for item in segments
             if item.page == current.page and item is not current and -height * 0.5 <= item.x0 - current.x1 <= height * 8
             and abs((item.y0 + item.y1) / 2 - middle) <= height * 0.6]
    nearest = min(right, key=lambda item: item.x0, default=None)
    return nearest if nearest and nearest.label is None else None


def read_value(label: Segment, segments: list[Segment], height: float, kind: str) -> tuple[str, list[int]]:
    """Đọc giá trị của một nhãn, trả về chữ và các dòng OCR đã dùng."""
    multiline = kind == "multiline"
    parts = [label.text] if convert(label.text, kind) else []
    used = [label.line_index]
    current = label
    if not parts:
        right = next_right(label, segments, height)
        below = next_below(label, label.x0, segments, height * 2, height)
        found = next((item for item in (right, below) if item and convert(item.text, kind)), None)
        if not found:
            return "", used
        parts.append(found.text)
        used.append(found.line_index)
        current = found
    while multiline:
        found = next_below(current, label.x0, segments, height * 1.2, height)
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
    if kind == "name":
        return fix_name_case(value) if value and not re.search(r"\d", value) else None
    return value or None


def read_field(name: str, label: str, kind: str, segments: list[Segment], all_segments: list[Segment],
               lines: list[OcrLine]) -> Field:
    """Lấy trường từ nhãn đầu tiên cho giá trị hợp lệ. Không tìm thấy thì để trống."""
    for segment in segments:
        if segment.label != name:
            continue
        raw, used = read_value(segment, all_segments, line_height(lines), kind)
        value = convert(raw, kind)
        if value:
            confidence = min(max(0.0, min(1.0, lines[i].confidence)) for i in used)
            return Field(name=name, label=label, value=value, raw=value, confidence=round(confidence, 3), line_indexes=used)
    return Field(name=name, label=label)
