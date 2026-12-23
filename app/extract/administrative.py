"""Trích xuất văn bản hành chính theo thể thức: đầu trang hai cột, cuối trang hai cột.

Mọi khoảng cách tính theo chiều cao dòng nên không phụ thuộc độ phân giải ảnh.
"""

import re

from app.extract.base import is_watermark, line_height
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
TITLES = ("quyết định", "thông báo", "tờ trình", "báo cáo", "kế hoạch", "công văn", "giấy mời", "biên bản",
          "nghị định", "nghị quyết", "thông tư", "chỉ thị")
SYMBOLS = {"QĐ": "quyết định", "TB": "thông báo", "TTr": "tờ trình", "BC": "báo cáo", "KH": "kế hoạch", "GM": "giấy mời", "BB": "biên bản",
           "NĐ": "nghị định", "NQ": "nghị quyết", "TT": "thông tư", "CT": "chỉ thị"}
AGENCY_WORDS = ("chinh phu", "quoc hoi", "thu tuong", "uy ban", "ubnd", "hoi dong", "bo", "so", "tong cuc", "cuc", "chi cuc", "truong", "dai hoc", "hoc vien",
                "phong", "ban", "van phong", "trung tam", "vien", "benh vien", "cong an", "cong ty", "tap doan", "tong cong ty")
BODY_STARTS = ("kinh gui", "can cu", "xet de nghi", "theo de nghi", "dieu 1", "noi nhan")
NUMBER = re.compile(r"\d+\s*/\s*(?:\d{4}\s*/\s*)?[A-ZĐ][\wĐđ&./-]*")
SUMMARY_MARK = re.compile(r"^v\s*/\s*v\s*[:.]?\s*", re.I)

Found = tuple[str, list[OcrLine]]


def center(line: OcrLine) -> float:
    return (line.bbox.x0 + line.bbox.x1) / 2


def gap(upper: OcrLine, lower: OcrLine) -> float:
    return lower.bbox.y0 - upper.bbox.y1


def is_upper(text: str) -> bool:
    letters = [char for char in text if char.isalpha()]
    return len(letters) >= 3 and sum(char.isupper() for char in letters) / len(letters) >= 0.8


def join(lines: list[OcrLine]) -> str:
    return normalize_text(" ".join(line.text for line in lines))


def split_header(lines: list[OcrLine], height: float) -> tuple[list[OcrLine], list[OcrLine]]:
    """Tách đầu trang: cột trái là cơ quan và số, cột phải bắt đầu từ quốc hiệu."""
    first_page = [line for line in lines if line.page == lines[0].page]
    motto = next((line for line in first_page if "cong hoa xa hoi" in fold_text(line.text)), None)
    motto = motto or next((line for line in first_page if "tu do" in fold_text(line.text)), None)
    if motto is None:
        middle = (min(line.bbox.x0 for line in first_page) + max(line.bbox.x1 for line in first_page)) / 2
        top = first_page[0].bbox.y0
    else:
        middle = motto.bbox.x0
        top = motto.bbox.y0
    left = []
    for line in first_page:
        if line.bbox.x1 > middle + height or fold_text(line.text).startswith(BODY_STARTS):
            continue
        if left and gap(left[-1], line) > height * 3:
            break
        left.append(line)
    right = [line for line in first_page if center(line) > middle and line.bbox.y0 <= top + height * 10]
    return left, right


def find_number(left: list[OcrLine]) -> Found | None:
    for line in left:
        match = NUMBER.search(normalize_text(line.text))
        if match:
            return re.sub(r"\s", "", match.group()).rstrip(".-/"), [line]
    return None


def find_issuing_body(left: list[OcrLine], number: Found | None) -> Found | None:
    """Tên cơ quan cuối cùng phía trên số. Dòng không mở đầu bằng từ chỉ cơ quan là phần xuống dòng."""
    if number is None:
        return None
    above = left[:left.index(number[1][0])]
    names: list[list[OcrLine]] = []
    for line in above:
        starts_name = re.match(rf"(?:{'|'.join(AGENCY_WORDS)})\b", fold_text(line.text))
        if starts_name or not names:
            names.append([line])
        else:
            names[-1].append(line)
    return (join(names[-1]), names[-1]) if names else None


def find_place_and_date(right: list[OcrLine]) -> tuple[Found | None, Found | None]:
    for line in right:
        text = normalize_text(line.text)
        issued = parse_date(text)
        if issued:
            place = re.split(r",?\s*ngày", text, maxsplit=1, flags=re.I)[0].strip(" ,")
            return ((place, [line]) if place and not place[0].isdigit() else None), (issued, [line])
    return None, None


def find_title(lines: list[OcrLine]) -> Found | None:
    """Dòng chỉ chứa tên loại văn bản, ví dụ QUYẾT ĐỊNH."""
    names = {fold_text(title): title for title in TITLES}
    for line in lines:
        name = names.get(fold_text(line.text).strip(" .:"))
        if name:
            return name, [line]
    return None


def find_document_type(lines: list[OcrLine], title: Found | None, number: Found | None) -> Found | None:
    if title:
        return title
    if number:
        for part in re.split(r"[/-]", number[0])[1:]:
            if part in SYMBOLS:
                return SYMBOLS[part], number[1]
    # Công văn không ghi tên loại, nhận ra nhờ "V/v" hoặc "Kính gửi".
    for line in lines:
        if SUMMARY_MARK.match(line.text.strip()) or fold_text(line.text).startswith("kinh gui"):
            return "công văn", [line]
    return None


def find_summary(lines: list[OcrLine], left: list[OcrLine], title: Found | None, height: float) -> Found | None:
    # Có tên loại văn bản thì "V/v" (nếu có) chỉ được tính ở cột trái.
    for source in ((left,) if title else (left, lines)):
        for index, line in enumerate(source):
            if SUMMARY_MARK.match(line.text.strip()):
                used = [line]
                for following in source[index + 1:]:
                    if source is lines or gap(used[-1], following) > height:
                        break
                    used.append(following)
                return SUMMARY_MARK.sub("", join(used)), used
    if title is None:
        return None
    # Quyết định, thông báo: trích yếu là các dòng căn giữa ngay dưới tên loại.
    used = []
    previous = title[1][0]
    for line in lines[lines.index(previous) + 1:]:
        if fold_text(line.text).startswith(BODY_STARTS) or is_upper(line.text) or gap(previous, line) > height * 1.5:
            break
        if abs(center(line) - center(title[1][0])) > height * 3:
            break
        used.append(line)
        previous = line
    return (join(used), used) if used else None


def find_footer(lines: list[OcrLine], height: float) -> tuple[OcrLine | None, list[OcrLine]]:
    """Trả về dòng "Nơi nhận" và các dòng thuộc khối chữ ký bên phải."""
    page = max(line.page for line in lines)
    marker = next((line for line in reversed(lines)
                   if line.page == page and fold_text(line.text).startswith("noi nhan")), None)
    recipient_marker = next((line for line in reversed(lines)
                             if fold_text(line.text).startswith("noi nhan")), None)
    on_page = [line for line in lines if line.page == page]
    top = min(line.bbox.y0 for line in on_page)
    bottom = max(line.bbox.y1 for line in on_page)
    middle = (min(line.bbox.x0 for line in on_page) + max(line.bbox.x1 for line in on_page)) / 2
    if marker:
        start = marker.bbox.y0 - height * 2
    else:
        # Trang đầu không có "Nơi nhận" thì nửa trên là quốc hiệu và tên loại, không phải chữ ký.
        start = top + (bottom - top) * 0.5 if page == lines[0].page else top
    signature = [line for line in on_page if line.bbox.y0 >= start and center(line) >= middle]
    return recipient_marker, signature


def find_recipients(lines: list[OcrLine], marker: OcrLine | None, signature: list[OcrLine], height: float) -> Found | None:
    if marker is None:
        return None
    first = re.sub(r"^.*?nhận\s*:?", "", normalize_text(marker.text), flags=re.I).strip(" -;.")
    values = [first] if first else []
    used = [marker]
    for line in lines:
        if line.page != marker.page or line.bbox.y0 <= marker.bbox.y0 or line in signature:
            continue
        if gap(used[-1], line) > height * 2:
            break
        values.append(normalize_text(line.text).strip(" -;."))
        used.append(line)
    return ("; ".join(values), used) if values else None


def is_person(text: str) -> bool:
    words = text.split()
    return 2 <= len(words) <= 6 and all(word.isalpha() and word[0].isupper() for word in words)


def find_signer(signature: list[OcrLine], height: float) -> tuple[Found | None, Found | None]:
    """Chức vụ là khối chữ in hoa, người ký là dòng tên riêng bên dưới."""
    start = next((i for i, line in enumerate(signature) if is_upper(line.text)), None)
    if start is None:
        return None, None
    title = [signature[start]]
    for line in signature[start + 1:]:
        if not is_upper(line.text) or gap(title[-1], line) > height * 1.2:
            break
        title.append(line)
    below = signature[start + len(title):]
    person = next((line for line in below if is_person(normalize_text(line.text))), None)
    return ((normalize_text(person.text), [person]) if person else None), (join(title), title)


def extract_fields(lines: list[OcrLine]) -> list[Field]:
    ordered = sorted((line for line in lines if not is_watermark(line)),
                     key=lambda line: (line.page, line.bbox.y0, line.bbox.x0))
    found: dict[str, Found | None] = {}
    if ordered:
        height = line_height(ordered)
        left, right = split_header(ordered, height)
        title = find_title(ordered)
        marker, signature = find_footer(ordered, height)
        number = find_number(left)
        found["number_symbol"] = number
        found["issuing_body"] = find_issuing_body(left, number)
        found["place"], found["issue_date"] = find_place_and_date(right)
        found["document_type"] = find_document_type(ordered, title, number)
        found["summary"] = find_summary(ordered, left, title, height)
        found["recipients"] = find_recipients(ordered, marker, signature, height)
        found["signer"], found["signer_title"] = find_signer(signature, height)
    fields = []
    for name, label in FIELDS:
        if not found.get(name):
            fields.append(Field(name=name, label=label))
            continue
        value, used = found[name]
        indexes = [i for i, line in enumerate(lines) if any(line is item for item in used)]
        confidence = min(max(0.0, min(1.0, line.confidence)) for line in used)
        fields.append(Field(name=name, label=label, value=value, raw=value, confidence=round(confidence, 3), line_indexes=indexes))
    return fields
