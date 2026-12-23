from app.extract import extract
from app.extract.base import convert
from app.schemas import BBox, DocType, OcrLine


def at(text, x0, y0, x1, y1):
    return OcrLine(text=text, bbox=BBox(x0=x0, y0=y0, x1=x1, y1=y1), confidence=0.9, page=0)


# Vị trí các dòng theo bố cục thẻ thật, thông tin là giả.
CARD = [
    at("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", 534, 45, 1182, 90),
    at("GIẤY PHÉP LÁI XE/DRIVER'S LICENSE", 504, 139, 1211, 178),
    at("Số/No: 000111222333", 736, 194, 1106, 240),
    at("ĐỖ THỊ MẪU", 810, 249, 1168, 285),
    at("Họ tên/Full name:", 521, 253, 726, 286),
    at("Ngày sinhDate of Birth:", 518, 300, 798, 338),
    at("04/05/2001", 941, 300, 1088, 332),
    at("VIỆT NAM", 931, 345, 1089, 382),
    at("Quốc tịch/Nationality:", 520, 348, 776, 384),
    at("Nơi cư trú/Address:", 469, 397, 749, 435),
    at("P. Minh Tâm, TP. Bình Minh", 600, 428, 1161, 468),
    at("Bình Minh, ngày/date 12 thang month 09 năm/year 2024", 649, 484, 1241, 532),
    at("GIÁM ĐỐC", 842, 517, 1105, 553),
    at("Hạng/Class: AI", 219, 584, 415, 618),
    at("Có giá trị đến Expires: Không thời hạn", 217, 644, 731, 682),
]


def test_driver_license_fields():
    result = extract(CARD)
    assert result.doc_type == DocType.driver_license
    assert {field.name: field.value for field in result.fields} == {
        "number": "000111222333", "full_name": "ĐỖ THỊ MẪU", "date_of_birth": "2001-05-04",
        "nationality": "VIỆT NAM", "place_of_residence": "P. Minh Tâm, TP. Bình Minh", "license_class": "A1",
        "issue_date": "2024-09-12", "valid_until": "Không thời hạn",
    }


def test_license_classes():
    assert convert("A1, B2", "license_class") == "A1, B2"
    assert convert("C1E", "license_class") == "C1E"
    assert convert("xyz", "license_class") is None
    assert convert("12/09/2034", "expiry") == "2034-09-12"


def test_citizen_card_values_without_readable_labels():
    lines = [at("CĂN CƯỚC CÔNG DÂN", 384, 221, 913, 267), at("000111222333", 389, 332, 880, 385),
             at("Ngày sinh / Date of birth 04/05/2001", 398, 464, 926, 513),
             at("có giá triển 04/05/2026", 75, 655, 405, 720)]
    values = {field.name: field.value for field in extract(lines, DocType.citizen_id).fields}
    assert values["number"] == "000111222333"
    assert values["valid_until"] == "2026-05-04"
    lines.append(at("000999888777", 389, 800, 880, 850))
    values = {field.name: field.value for field in extract(lines, DocType.citizen_id).fields}
    assert values["number"] is None


def test_two_line_address_starting_far_right_of_label():
    lines = [line for line in CARD if not line.text.startswith("P. Minh")]
    lines += [at("Thôn Trung", 1000, 415, 1180, 452), at("X. Bình An, H. Đông Phú", 600, 455, 1161, 483)]
    lines.sort(key=lambda line: line.bbox.y0)
    fields = {field.name: field.value for field in extract(lines, DocType.driver_license).fields}
    assert fields["place_of_residence"] == "Thôn Trung X. Bình An, H. Đông Phú"
