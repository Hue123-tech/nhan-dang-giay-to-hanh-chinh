from app.schemas import Field, OcrLine
from app.extract.base import make_field


FIELDS = (
    ("number", "Số", None),
    ("full_name", ("Họ và tên", "Họ, chữ đệm, tên"), None),
    ("date_of_birth", ("Ngày sinh", "Ngày, tháng, năm sinh"), True),
    ("sex", "Giới tính", None),
    ("place_of_birth", "Nơi sinh", None),
    ("ethnicity", "Dân tộc", None),
    ("nationality", "Quốc tịch", None),
    ("father_full_name", ("Họ tên cha", "Họ, chữ đệm, tên cha", "Họ, chữ đệm, tên cha/mẹ"), None),
    ("mother_full_name", ("Họ tên mẹ", "Họ, chữ đệm, tên mẹ", "Họ, chữ đệm, tên cha/mẹ"), None),
    ("registration_date", ("Ngày đăng ký", "Ngày, tháng, năm đăng ký"), True),
)


def extract_fields(lines: list[OcrLine]) -> list[Field]:
    return [make_field(name, label, lines, date_value=(date is True)) for name, label, date in FIELDS]

