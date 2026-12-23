from app.classify import classify
from app.schemas import BBox, DocType, OcrLine
from app.text import find_label, fold_text, normalize_text, parse_date


def line(text):
    return OcrLine(text=text, bbox=BBox(x0=0, y0=0, x1=200, y1=20), confidence=.9)


def test_text_normalization_and_dates():
    assert normalize_text("  e\u0301   te\u0302n  ") == "é tên"
    assert fold_text("ĐẶNG") == "dang"
    assert parse_date("ngày 3 tháng 2 năm 2020") == "2020-02-03"
    assert parse_date("31/02/2020") is None
    assert parse_date("29-02-2020") == "2020-02-29"
    assert parse_date("1.3.2020") == "2020-03-01"


def test_label_matching_ignores_numeric_address_prefix():
    assert find_label("Nơi cư trú:", "Nơi cư trú") == (0, 10)
    assert find_label("Số 8, Đường Mới", "Số") is None
    assert find_label("Số: 012345678901", "Số") is not None


def test_classification_weights_threshold_and_ties():
    assert classify([]) == (DocType.unknown, 0.0)
    assert classify([line("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM")])[0] == DocType.unknown
    assert classify([line("Căn cước công dân"), line("Số định danh cá nhân")])[0] == DocType.citizen_id
    assert classify([line("Giấy khai sinh"), line("Họ tên cha"), line("Họ tên mẹ")])[0] == DocType.birth_certificate
