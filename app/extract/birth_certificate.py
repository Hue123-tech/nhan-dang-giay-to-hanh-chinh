"""Trích xuất giấy khai sinh."""

import re

from app.extract.base import fill_offset, line_height, read_field, split_lines
from app.schemas import Field, OcrLine
from app.text import fold_text

FIELDS = (
    ("number", "Số", "text", ("Số",)),
    ("full_name", "Họ và tên", "name", ("Họ và tên", "Họ, chữ đệm, tên")),
    ("date_of_birth", "Ngày sinh", "date", ("Ngày sinh", "Ngày, tháng, năm sinh")),
    ("sex", "Giới tính", "text", ("Giới tính",)),
    ("place_of_birth", "Nơi sinh", "multiline", ("Nơi sinh",)),
    ("ethnicity", "Dân tộc", "text", ("Dân tộc",)),
    ("nationality", "Quốc tịch", "text", ("Quốc tịch",)),
    ("father_full_name", "Họ tên cha", "name",
     ("Họ tên cha", "Họ tên người cha", "Họ và tên cha", "Họ, chữ đệm, tên cha", "Họ, chữ đệm, tên người cha")),
    ("mother_full_name", "Họ tên mẹ", "name",
     ("Họ tên mẹ", "Họ tên người mẹ", "Họ và tên mẹ", "Họ, chữ đệm, tên mẹ", "Họ, chữ đệm, tên người mẹ")),
    ("registration_date", "Ngày đăng ký", "date", ("Ngày đăng ký", "Ngày, tháng, năm đăng ký")),
)
# Nhãn không cần lấy giá trị nhưng phải biết để không đọc nhầm sang.
OTHER_LABELS = ("Quê quán", "Năm sinh", "Nơi cư trú", "Nơi đăng ký khai sinh", "Số định danh cá nhân", "Người ký")
PARENTS = ("father_full_name", "mother_full_name")
# Cha mẹ cũng có dân tộc, quốc tịch nên các trường này chỉ tìm trong phần của con.
CHILD_ONLY = ("full_name", "date_of_birth", "sex", "place_of_birth", "ethnicity", "nationality")


def extract_fields(lines: list[OcrLine]) -> list[Field]:
    labels = {name: aliases for name, _, _, aliases in FIELDS}
    labels["other"] = OTHER_LABELS
    segments = split_lines(lines, labels)
    first_parent = next((i for i, item in enumerate(segments) if item.label in PARENTS), len(segments))
    child = segments[:first_parent]
    offset = fill_offset(segments, line_height(lines)) if lines else 0
    fields = [read_field(name, label, kind, child if name in CHILD_ONLY else segments, segments, lines, offset)
              for name, label, kind, _ in FIELDS]
    if fields[0].value is None:
        fill_number(fields[0], lines)
    return fields


def fill_number(field: Field, lines: list[OcrLine]) -> None:
    """Mẫu cũ ghi số viết tay ngay trên dòng "Quyển số", chữ "Số" thường không đọc được."""
    book = next((line for line in lines if fold_text(line.text).startswith("quyen so")), None)
    if book is None:
        return
    height = book.bbox.y1 - book.bbox.y0
    for index, line in enumerate(lines):
        above = book.bbox.y0 - line.bbox.y1
        overlap = line.bbox.x0 < book.bbox.x1 and line.bbox.x1 > book.bbox.x0
        if re.fullmatch(r"\d{1,5}(?:/\d{4})?", line.text.strip()) and overlap and -height * 0.5 <= above <= height:
            field.value = field.raw = line.text.strip()
            field.confidence = round(max(0.0, min(1.0, line.confidence)), 3)
            field.line_indexes = [index]
            return
