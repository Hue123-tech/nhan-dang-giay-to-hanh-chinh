from app.schemas import Field, OcrLine
from app.extract.base import make_field


FIELDS = (
    ("number", ("Số / No.", "Số định danh cá nhân"), None, lambda value: len(value) == 12 and value.isdigit()),
    ("full_name", ("Họ và tên / Full name", "Họ và tên"), None, None),
    ("date_of_birth", ("Ngày sinh / Date of birth", "Ngày, tháng, năm sinh"), True, None),
    ("sex", "Giới tính / Sex", None, None),
    ("nationality", "Quốc tịch / Nationality", None, None),
    ("place_of_origin", "Quê quán / Place of origin", None, None),
    ("place_of_residence", ("Nơi thường trú / Place of residence", "Nơi cư trú"), None, None),
    ("valid_until", "Có giá trị đến / Date of expiry", True, None),
)


def extract_fields(lines: list[OcrLine]) -> list[Field]:
    result = []
    for name, label, date, validator in FIELDS:
        field = make_field(name, label, lines, date_value=(date is True), validator=validator)
        if name == "full_name" and field.value is None:
            field = make_field(name, "Ho va te n", lines)
        result.append(field)
    return result

