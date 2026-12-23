"""Trích xuất mặt trước căn cước công dân."""

from app.extract.base import read_field, split_lines
from app.schemas import Field, OcrLine

# Tên trường, nhãn hiển thị, kiểu dữ liệu, các cách ghi nhãn trên giấy tờ.
FIELDS = (
    ("number", "Số", "id_number", ("Số", "Số định danh cá nhân")),
    ("full_name", "Họ và tên", "name", ("Họ và tên", "Họ, chữ đệm và tên khai sinh")),
    ("date_of_birth", "Ngày sinh", "date", ("Ngày sinh", "Ngày, tháng, năm sinh")),
    ("sex", "Giới tính", "text", ("Giới tính",)),
    ("nationality", "Quốc tịch", "text", ("Quốc tịch",)),
    ("place_of_origin", "Quê quán", "multiline", ("Quê quán",)),
    ("place_of_residence", "Nơi thường trú", "multiline", ("Nơi thường trú", "Nơi cư trú")),
    ("valid_until", "Có giá trị đến", "date", ("Có giá trị đến", "Ngày, tháng, năm hết hạn")),
)


def extract_fields(lines: list[OcrLine]) -> list[Field]:
    labels = {name: aliases for name, _, _, aliases in FIELDS}
    segments = split_lines(lines, labels)
    return [read_field(name, label, kind, segments, segments, lines) for name, label, kind, _ in FIELDS]
