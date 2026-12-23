"""Trích xuất mặt trước giấy phép lái xe."""

import re

from app.card import below_address
from app.extract.base import read_field, split_lines
from app.schemas import Field, OcrLine
from app.text import fold_text, parse_date

FIELDS = (
    ("number", "Số", "id_number", ("Số",)),
    ("full_name", "Họ và tên", "name", ("Họ tên", "Họ và tên")),
    ("date_of_birth", "Ngày sinh", "date", ("Ngày sinh",)),
    ("nationality", "Quốc tịch", "nationality", ("Quốc tịch",)),
    ("place_of_residence", "Nơi cư trú", "indented", ("Nơi cư trú",)),
    ("license_class", "Hạng", "license_class", ("Hạng",)),
    ("valid_until", "Có giá trị đến", "expiry", ("Có giá trị đến",)),
)
# "Hà Nội, ngày/date 12 tháng/month 09 năm/year 2024"
ISSUE_DATE = re.compile(r"ngay\D*(\d{1,2})\D+(\d{1,2})\D+(\d{4})")


def find_issue_date(lines: list[OcrLine]) -> tuple[Field, int | None]:
    for index, line in enumerate(lines):
        text = fold_text(line.text)
        match = ISSUE_DATE.search(text)
        if not match or "sinh" in text or not re.search("thang|month|nam|year", text):
            continue
        value = parse_date("/".join(match.groups()))
        if value:
            return Field(name="issue_date", label="Ngày cấp", value=value, raw=value,
                         confidence=round(max(0.0, min(1.0, line.confidence)), 3), line_indexes=[index]), index
    return Field(name="issue_date", label="Ngày cấp"), None


def extract_fields(lines: list[OcrLine]) -> list[Field]:
    issue_date, issue_line = find_issue_date(lines)
    labels = {name: aliases for name, _, _, aliases in FIELDS}
    # Dòng ngày cấp nằm ngay dưới địa chỉ nên phải bỏ ra trước.
    skipped = below_address(lines) | {issue_line}
    segments = [item for item in split_lines(lines, labels) if item.line_index not in skipped]
    fields = [read_field(name, label, kind, segments, segments, lines) for name, label, kind, _ in FIELDS]
    return [*fields[:-1], issue_date, fields[-1]]
