from app.extract import extract
from app.schemas import BBox, DocType, OcrLine


def line(text, x=20, y=20, width=220):
    return OcrLine(text=text, bbox=BBox(x0=x, y0=y, x1=x + width, y1=y + 18), confidence=.96)


def fields(lines, kind=DocType.citizen_id):
    return {field.name: field for field in extract(lines, kind).fields}


def test_identity_labels_and_address_continuation():
    data = fields([line("Họ tên cha: Trần Văn Cha"), line("Số định danh cá nhân: 012345678901", y=50),
                   line("Nơi cư trú:", y=80), line("Số 8, Đường Chính", y=104),
                   line("Phường Trung Tâm", y=128), line("Ngày sinh: 01/02/2000", y=155)])
    assert data["full_name"].value is None
    assert data["number"].value == "012345678901"
    assert data["place_of_residence"].value == "Số 8, Đường Chính Phường Trung Tâm"


def test_split_boxes_and_empty_value_before_next_label():
    lines = [line("Giới tính:", y=20), line("Nam", x=250, y=20),
             line("Quốc tịch:", y=50), line("Ngày sinh:", y=80), line("03/04/2001", y=104)]
    data = fields(lines)
    assert data["sex"].value == "Nam"
    assert data["nationality"].value is None
    assert data["date_of_birth"].value == "2001-04-03"


def test_all_caps_name_is_preserved():
    data = fields([line("CĂN CƯỚC CÔNG DÂN"), line("Họ và tên: NGUYỄN VĂN AN", y=50)])
    assert data["full_name"].value == "NGUYỄN VĂN AN"


def test_birth_certificate_parent_fields_and_dates():
    data = fields([line("Họ, chữ đệm, tên: Nguyễn Minh An"), line("Ngày, tháng, năm sinh: 02/03/2020", y=50),
                   line("Họ, chữ đệm, tên cha: Nguyễn Văn B", y=80),
                   line("Họ, chữ đệm, tên mẹ: Trần Thị C", y=110),
                   line("Ngày, tháng, năm đăng ký: 05/03/2020", y=140)], DocType.birth_certificate)
    assert data["full_name"].value == "Nguyễn Minh An"
    assert data["father_full_name"].value == "Nguyễn Văn B"
    assert data["mother_full_name"].value == "Trần Thị C"
    assert data["registration_date"].value == "2020-03-05"
