import re
from difflib import SequenceMatcher

from app.schemas import Field, OcrLine
from app.text import fold_text, fold_with_offsets, normalize_text, parse_date


KNOWN_LABELS = (
    "Số định danh cá nhân", "Số", "Họ và tên", "Họ, chữ đệm, tên cha/mẹ",
    "Họ, chữ đệm, tên", "Họ tên cha", "Họ tên mẹ", "Ngày, tháng, năm sinh",
    "Ngày, tháng, năm đăng ký", "Ngày sinh", "Ngày đăng ký", "Giới tính",
    "Quốc tịch", "Quê quán", "Nơi thường trú", "Nơi cư trú", "Nơi sinh",
    "Dân tộc", "Có giá trị đến", "Họ tên cha", "Họ tên mẹ",
)


def label_match(text: str, label: str) -> tuple[int, int, float] | None:
    raw = normalize_text(text)
    folded, offsets = fold_with_offsets(raw)
    target = fold_text(label)
    pattern = re.compile(r"(?<![a-z0-9])" + re.escape(target) + r"(?![a-z0-9])")
    exact = pattern.search(folded)
    if exact:
        if target == "so" and re.match(r"\s+dinh danh ca nhan\b", folded[exact.end():]):
            exact = None
    if exact:
        return offsets[exact.start()], offsets[exact.end() - 1] + 1, 1.0
    target_words = target.split()
    words = list(re.finditer(r"[a-z0-9]+", folded))
    best = None
    for i in range(len(words)):
        for size in range(max(1, len(target_words) - 1), len(target_words) + 2):
            if i + size > len(words):
                continue
            folded_start, folded_end = words[i].start(), words[i + size - 1].end()
            start = offsets[folded_start]
            end = offsets[folded_end - 1] + 1
            candidate = folded[folded_start:folded_end]
            if target == "ho va ten" and re.match(r"\s*(cha|me)\b", folded[folded_end:]):
                continue
            if target.endswith(" cha") and not candidate.endswith(" cha"):
                continue
            if target.endswith(" me") and not candidate.endswith(" me"):
                continue
            if target.endswith(" cha/me") and not candidate.endswith(" cha/me"):
                continue
            semantics = ("sinh", "dang ky", "thuong tru", "cu tru", "dinh danh ca nhan")
            if any(semantic in target and semantic not in candidate for semantic in semantics):
                continue
            quality = SequenceMatcher(None, target, candidate).ratio()
            if quality >= 0.78 and (best is None or quality > best[2]):
                best = (start, end, quality)
    return best


def after_label(line: OcrLine, label: str) -> tuple[str, float] | None:
    text = normalize_text(line.text)
    match = label_match(text, label)
    if not match:
        return None
    value = normalize_text(line.text[match[1]:].lstrip(" :.-\t"))
    for other in KNOWN_LABELS:
        next_match = label_match(value, other)
        if other == "Số" and not re.match(r"^Số\s*[:.]", value, re.I):
            continue
        if next_match and next_match[0] == 0:
            value = ""
            break
        if next_match:
            value = normalize_text(value[:next_match[0]])
    return (value, match[2]) if value else None


def find_value(lines: list[OcrLine], index: int, label: str, *, date_value: bool = False) -> tuple[str, list[int], float] | None:
    line = lines[index]
    same = after_label(line, label)
    candidates: list[tuple[str, list[int], float]] = []
    if same:
        candidates.append((same[0], [index], same[1]))
    label_box = line.bbox
    height = max(1.0, line.bbox.y1 - line.bbox.y0)
    right = [(i, item) for i, item in enumerate(lines) if i != index and item.page == line.page and abs(item.bbox.y0 - line.bbox.y0) <= height and item.bbox.x0 >= label_box.x1]
    if right:
        i, item = min(right, key=lambda pair: pair[1].bbox.x0)
        if normalize_text(item.text):
            candidates.append((normalize_text(item.text), [index, i], 0.9))
    for i in range(index + 1, len(lines)):
        nxt = lines[i]
        if nxt.page != line.page or nxt.bbox.y0 <= line.bbox.y0:
            break
        if any(label_match(nxt.text, other) and (":" in nxt.text or other not in ("Số", "Ngày sinh", "Ngày đăng ký")) for other in KNOWN_LABELS):
            break
        if nxt.bbox.x0 < line.bbox.x0 - height:
            break
        if normalize_text(nxt.text):
            previous = candidates[-1] if candidates and candidates[-1][1][0] == index else None
            value = f"{previous[0]} {normalize_text(nxt.text)}" if previous else normalize_text(nxt.text)
            candidates.append((value, [index, i], 0.85))
            if label not in ("Nơi thường trú", "Nơi cư trú", "Quê quán", "Nơi cư trú"):
                break
    if date_value:
        for value, idxs, quality in candidates:
            parsed = parse_date(value)
            if parsed:
                return parsed, idxs, quality
        return None
    if label in ("Nơi thường trú", "Nơi cư trú", "Quê quán") and candidates:
        return candidates[-1]
    return candidates[0] if candidates else None


def make_field(name: str, label: str | tuple[str, ...], lines: list[OcrLine], *, date_value: bool = False, validator=None) -> Field:
    labels = (label,) if isinstance(label, str) else label
    for index, line in enumerate(lines):
        for candidate in labels:
            if not label_match(line.text, candidate):
                continue
            found = find_value(lines, index, candidate, date_value=date_value)
            if not found:
                continue
            value, indexes, quality = found
            if validator and not validator(value):
                continue
            confidence = sum(max(0.0, min(1.0, lines[i].confidence)) for i in indexes) / len(indexes)
            return Field(name=name, label=labels[0], value=value, raw=value, confidence=round(confidence * quality, 3), line_indexes=indexes)
    return Field(name=name, label=labels[0])

