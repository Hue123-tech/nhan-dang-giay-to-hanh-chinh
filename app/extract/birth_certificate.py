"""Trích xuất giấy khai sinh."""

from app.extract.base import read_field, split_lines
from app.schemas import Field, OcrLine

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
    return [read_field(name, label, kind, child if name in CHILD_ONLY else segments, segments, lines)
            for name, label, kind, _ in FIELDS]
