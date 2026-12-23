"""Trích xuất mặt trước căn cước công dân."""

import re

from app.extract.base import read_field, split_lines
from app.schemas import Field, OcrLine
from app.text import parse_date

# Tên trường, nhãn hiển thị, kiểu dữ liệu, các cách ghi nhãn trên giấy tờ.
FIELDS = (
    ("number", "Số", "id_number", ("Số", "Số định danh cá nhân")),
    ("full_name", "Họ và tên", "name", ("Họ và tên", "Họ, chữ đệm và tên khai sinh")),
    ("date_of_birth", "Ngày sinh", "date", ("Ngày sinh", "Ngày, tháng, năm sinh")),
    ("sex", "Giới tính", "text", ("Giới tính",)),
    ("nationality", "Quốc tịch", "nationality", ("Quốc tịch",)),
    ("place_of_origin", "Quê quán", "multiline", ("Quê quán",)),
    ("place_of_residence", "Nơi thường trú", "multiline", ("Nơi thường trú", "Nơi cư trú")),
    ("valid_until", "Có giá trị đến", "date", ("Có giá trị đến", "Ngày, tháng, năm hết hạn")),
)


def extract_fields(lines: list[OcrLine]) -> list[Field]:
    labels = {name: aliases for name, _, _, aliases in FIELDS}
    segments = split_lines(lines, labels)
    fields = [read_field(name, label, kind, segments, segments, lines) for name, label, kind, _ in FIELDS]
    fill_without_label(fields, lines)
    check_expiry(fields)
    return fields


def check_expiry(fields: list[Field]) -> None:
    """Thẻ hết hạn đúng ngày sinh nhật. Lệch ngày hoặc tháng thì một trong hai ngày bị đọc sai, cần người kiểm tra."""
    by_name = {field.name: field for field in fields}
    birth, expiry = by_name["date_of_birth"], by_name["valid_until"]
    if birth.value and expiry.value and birth.value[4:] != expiry.value[4:]:
        for field in (birth, expiry):
            field.confidence = min(field.confidence, 0.5)


def fill_without_label(fields: list[Field], lines: list[OcrLine]) -> None:
    """Nhãn bị đọc hỏng thì dựa vào dạng dữ liệu: thẻ chỉ có một dãy 12 số và hai ngày."""
    by_name = {field.name: field for field in fields}

    def fill(field: Field, found: list[tuple[str, int]]) -> None:
        # Có nhiều giá trị khác nhau thì để trống, không đoán.
        if field.value is None and len({value for value, _ in found}) == 1:
            value, index = found[0]
            field.value = field.raw = value
            field.confidence = round(max(0.0, min(1.0, lines[index].confidence)), 3)
            field.line_indexes = [index]

    fill(by_name["number"], [(match.group(), index) for index, line in enumerate(lines)
                             if (match := re.search(r"(?<!\d)\d{12}(?!\d)", line.text))])
    birth = by_name["date_of_birth"].value
    if birth:
        dates = [(parse_date(line.text), index) for index, line in enumerate(lines)]
        fill(by_name["valid_until"], [(value, index) for value, index in dates if value and value > birth])
