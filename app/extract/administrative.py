import re
import statistics

from app.extract.base import after_label
from app.schemas import Field, OcrLine
from app.text import fold_text, normalize_text, parse_date


FIELDS = (
    ("issuing_body", "Cơ quan ban hành"),
    ("number_symbol", "Số/ký hiệu"),
    ("place", "Địa danh"),
    ("issue_date", "Ngày ban hành"),
    ("document_type", "Loại văn bản"),
    ("summary", "Trích yếu"),
    ("recipients", "Nơi nhận"),
    ("signer", "Người ký"),
    ("signer_title", "Chức vụ"),
)
NUMBER_PATTERN = re.compile(r"\b\d+\s*/\s*\d{4}\s*/\s*[A-ZĐ0-9][A-ZĐ0-9./-]*|\b\d+\s*/\s*[A-ZĐ0-9][A-ZĐ0-9./-]*", re.I)
TITLE_PATTERN = re.compile(r"^(?:(?:KT\.|TM\.|TL\.|Q\.)\s*)?(?:CHỦ TỊCH|PHÓ CHỦ TỊCH|GIÁM ĐỐC|PHÓ GIÁM ĐỐC|HIỆU TRƯỞNG|TRƯỞNG PHÒNG|TRƯỞNG BAN|CHÁNH VĂN PHÒNG|TỔNG GIÁM ĐỐC)$", re.I)


def empty_field(name: str, label: str) -> Field:
    return Field(name=name, label=label)


def value_field(name: str, label: str, value: str, indexes: list[int], lines: list[OcrLine], quality: float = 1.0) -> Field:
    confidence = min((lines[index].confidence for index in indexes), default=0.0) * quality
    return Field(name=name, label=label, value=value, raw=value, confidence=round(confidence, 3), line_indexes=indexes)


def line_order(index: int, lines: list[OcrLine]) -> tuple[int, float, float]:
    line = lines[index]
    return line.page, line.bbox.y0, line.bbox.x0


def page_metrics(lines: list[OcrLine], page: int) -> tuple[float, float, float, float, float]:
    page_lines = [line for line in lines if line.page == page]
    x0 = min(line.bbox.x0 for line in page_lines)
    x1 = max(line.bbox.x1 for line in page_lines)
    y0 = min(line.bbox.y0 for line in page_lines)
    y1 = max(line.bbox.y1 for line in page_lines)
    height = statistics.median(line.bbox.y1 - line.bbox.y0 for line in page_lines)
    return x0, x1, y0, y1, max(height, 1.0)


def split_header(lines: list[OcrLine]) -> tuple[list[int], list[int], list[int]]:
    if not lines:
        return [], [], []
    page = min(line.page for line in lines)
    page_indexes = [i for i, line in enumerate(lines) if line.page == page]
    x0, x1, y0, y1, height = page_metrics(lines, page)
    split = (x0 + x1) / 2
    header_end = y0 + max((y1 - y0) * 0.34, height * 8)
    header = [i for i in page_indexes if lines[i].bbox.y0 <= header_end]
    left = [i for i in header if (lines[i].bbox.x0 + lines[i].bbox.x1) / 2 <= split]
    right = [i for i in header if (lines[i].bbox.x0 + lines[i].bbox.x1) / 2 > split]
    return left, right, page_indexes


def find_number(left: list[int], lines: list[OcrLine]) -> tuple[str, int] | None:
    candidates = sorted(left, key=lambda i: line_order(i, lines))
    for index in candidates:
        text = normalize_text(lines[index].text)
        match = NUMBER_PATTERN.search(text)
        if match:
            return normalize_text(match.group()), index
    for index in range(len(lines)):
        match = NUMBER_PATTERN.search(normalize_text(lines[index].text))
        if candidates and match and lines[index].page == lines[candidates[0]].page:
            return normalize_text(match.group()), index
    return None


def find_issuing_body(left: list[int], number: tuple[str, int] | None, lines: list[OcrLine]) -> tuple[str, int] | None:
    if not number:
        return None
    number_index = number[1]
    before = [i for i in left if lines[i].page == lines[number_index].page and line_order(i, lines) < line_order(number_index, lines)]
    excluded = ("cộng hòa", "độc lập", "số", "ngày")
    agency = [i for i in before if not any(token in fold_text(lines[i].text) for token in excluded)]
    if not agency:
        return None
    chosen = agency[-1]
    name = normalize_text(lines[chosen].text)
    page_indexes = [i for i, line in enumerate(lines) if line.page == lines[chosen].page]
    split = (min(lines[i].bbox.x0 for i in page_indexes) + max(lines[i].bbox.x1 for i in page_indexes)) / 2
    height = max(lines[chosen].bbox.y1 - lines[chosen].bbox.y0, 1.0)
    previous = next((i for i in reversed(agency[:-1]) if line_order(i, lines) < line_order(chosen, lines)), None)
    if previous is not None:
        gap = lines[chosen].bbox.y0 - lines[previous].bbox.y1
        if gap <= height * 1.8 and lines[previous].bbox.x1 >= split - height:
            name = normalize_text(lines[previous].text) + " " + name
    return name, chosen


def find_place_and_date(right: list[int], lines: list[OcrLine]) -> tuple[tuple[str, int] | None, tuple[str, int] | None]:
    place = None
    issued = None
    for index in sorted(right, key=lambda i: line_order(i, lines)):
        text = normalize_text(lines[index].text)
        parsed = parse_date(text)
        if parsed:
            issued = parsed, index
            if "," in text:
                place = text.split(",", 1)[0].strip(), index
        elif not place and any(char.isalpha() for char in text) and "," in text:
            place = text.split(",", 1)[0].strip(), index
    return place, issued


def find_document_type(lines: list[OcrLine], number: tuple[str, int] | None) -> str | None:
    number_text = fold_text(number[0]) if number else ""
    if "qd" in number_text or "quyet dinh" in number_text:
        return "quyết định"
    if "tb" in number_text or "thong bao" in number_text:
        return "thông báo"
    if "cv" in number_text or "cong van" in number_text:
        return "công văn"
    for line in sorted(lines, key=lambda item: (item.page, item.bbox.y0)):
        text = fold_text(line.text)
        if "quyet dinh" in text and len(text.split()) <= 5:
            return "quyết định"
        if "thong bao" in text and len(text.split()) <= 6:
            return "thông báo"
        if "cong van" in text and len(text.split()) <= 5:
            return "công văn"
    return None


def find_summary(lines: list[OcrLine]) -> tuple[str, list[int]] | None:
    ordered = sorted(range(len(lines)), key=lambda i: line_order(i, lines))
    for index in ordered:
        line = lines[index]
        found = after_label(line, "V/v")
        if found and found[0]:
            return found[0], [index]
    title = next((i for i in ordered if fold_text(lines[i].text).strip(" :") in ("quyet dinh", "thong bao", "cong van")), None)
    if title is None:
        return None
    values = []
    indexes = []
    for index in ordered[ordered.index(title) + 1:]:
        text = normalize_text(lines[index].text)
        folded = fold_text(text)
        if any(folded.startswith(stop) for stop in ("kinh gui", "can cu", "quyet dinh:", "noi nhan")):
            break
        if lines[index].page != lines[title].page or not text:
            if indexes:
                break
            continue
        if TITLE_PATTERN.match(text):
            break
        values.append(text)
        indexes.append(index)
    if not values:
        return None
    return " ".join(values), indexes


def find_recipients(lines: list[OcrLine]) -> tuple[str, list[int]] | None:
    ordered = sorted(range(len(lines)), key=lambda i: line_order(i, lines))
    indexes = [i for i in ordered if "noi nhan" in fold_text(lines[i].text)]
    if not indexes:
        return None
    start = max(indexes, key=lambda i: line_order(i, lines))
    values = []
    used = []
    for index in ordered[ordered.index(start):]:
        line = lines[index]
        if line.page != lines[start].page:
            break
        if index > start and TITLE_PATTERN.match(normalize_text(line.text)):
            break
        text = normalize_text(line.text)
        if index == start:
            text = text.split(":", 1)[-1]
        if text:
            values.append(text)
            used.append(index)
    return ("; ".join(values), used) if values else None


def person_like(text: str) -> bool:
    words = normalize_text(text).split()
    ignored = ("MẪU", "(Đã ký)")
    is_page_number = re.fullmatch(r"(?:trang\s*)?\d+", normalize_text(text), re.I)
    return 2 <= len(words) <= 6 and text.strip() not in ignored and not is_page_number and all(word[:1].isupper() for word in words)


def find_signer(lines: list[OcrLine]) -> tuple[tuple[str, int] | None, tuple[str, int] | None]:
    pages = sorted({line.page for line in lines})
    for page in reversed(pages):
        page_indexes = sorted((i for i, line in enumerate(lines) if line.page == page), key=lambda i: line_order(i, lines))
        titles = [i for i in page_indexes if TITLE_PATTERN.match(normalize_text(lines[i].text))]
        if not titles and not any("noi nhan" in fold_text(lines[i].text) for i in page_indexes):
            continue
        for title_index in reversed(titles):
            _, x1, _, _, _ = page_metrics(lines, page)
            midpoint = (min(lines[i].bbox.x0 for i in page_indexes) + x1) / 2
            below = [i for i in page_indexes if line_order(i, lines) > line_order(title_index, lines)
                     and (lines[i].bbox.x0 + lines[i].bbox.x1) / 2 > midpoint
                     and person_like(lines[i].text) and "mẫu" not in fold_text(lines[i].text)
                     and "da ky" not in fold_text(lines[i].text)]
            if below:
                person = below[-1]
                return (normalize_text(lines[person].text), person), (normalize_text(lines[title_index].text), title_index)
        if titles:
            title_index = titles[-1]
            return None, (normalize_text(lines[title_index].text), title_index)
    return None, None


def extract_fields(lines: list[OcrLine]) -> list[Field]:
    out = {name: empty_field(name, label) for name, label in FIELDS}
    left, right, _ = split_header(lines)
    number = find_number(left, lines)
    issuing = find_issuing_body(left, number, lines)
    if issuing:
        out["issuing_body"] = value_field("issuing_body", "Cơ quan ban hành", issuing[0], [issuing[1]], lines)
    if number:
        out["number_symbol"] = value_field("number_symbol", "Số/ký hiệu", number[0], [number[1]], lines)
    place, issued = find_place_and_date(right, lines)
    if place:
        out["place"] = value_field("place", "Địa danh", place[0], [place[1]], lines)
    if issued:
        out["issue_date"] = value_field("issue_date", "Ngày ban hành", issued[0], [issued[1]], lines)
    kind = find_document_type(lines, number)
    if kind:
        out["document_type"] = value_field("document_type", "Loại văn bản", kind, [], lines)
    summary = find_summary(lines)
    if summary:
        out["summary"] = value_field("summary", "Trích yếu", summary[0], summary[1], lines, 0.8)
    recipients = find_recipients(lines)
    if recipients:
        out["recipients"] = value_field("recipients", "Nơi nhận", recipients[0], recipients[1], lines, 0.85)
    signer, title = find_signer(lines)
    if signer:
        out["signer"] = value_field("signer", "Người ký", signer[0], [signer[1]], lines, 0.75)
    if title:
        out["signer_title"] = value_field("signer_title", "Chức vụ", title[0], [title[1]], lines, 0.75)
    return [out[name] for name, _ in FIELDS]
