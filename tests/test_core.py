from app.classify import classify
from app.extract import extract
from app.schemas import BBox, DocType, OcrLine
from app.text import fold_text, normalize_text, parse_date


def line(text, x=20, y=20, confidence=.96):
    return OcrLine(text=text, bbox=BBox(x0=x, y0=y, x1=x + 220, y1=y + 18), confidence=confidence)


def fields(result):
    return {field.name: field for field in result.fields}


def test_text_normalization_and_dates():
    assert normalize_text("  e\u0301   te\u0302n  ") == "é tên"
    assert fold_text("ĐẶNG") == "dang"
    assert parse_date("ngày 3 tháng 2 năm 2020") == "2020-02-03"
    assert parse_date("31/02/2020") is None
    assert parse_date("29-02-2020") == "2020-02-29"
    assert parse_date("1.3.2020") == "2020-03-01"


def test_citizen_id_bilingual_missing_accents_noisy_label_and_validation():
    lines = [line("CĂN CƯỚC CÔNG DÂN"), line("So / No.: 012345678901", y=60),
             line("Ho va ten / Full name: Nguyễn An Bình", y=90),
             line("Ngay sinh / Date of birth:", y=120), line("03/04/2001", y=145),
             line("Gioi tinh / Sex: Nam", y=180), line("Quoc tich / Nationality: Việt Nam", y=210),
             line("Que quan / Place of origin: Đà Nẵng", y=240),
             line("Noi thuong tru / Place of residence: Hà Nội", y=270),
             line("Co gia tri den / Date of expiry: 31/02/2030", y=300)]
    result = extract(lines)
    data = fields(result)
    assert result.doc_type == DocType.citizen_id
    assert data["number"].value == "012345678901"
    assert data["full_name"].value == "Nguyễn An Bình"
    assert data["date_of_birth"].value == "2001-04-03"
    assert data["valid_until"].value is None
    assert all(0 <= item.confidence <= 1 for item in data.values())
    invalid = extract([line("Căn cước công dân"), line("Số: 12345678901", y=60)])
    assert fields(invalid)["number"].value is None


def test_birth_certificate_fields_and_following_line():
    lines = [line("GIẤY KHAI SINH"), line("Số: KS-004", y=50), line("Họ và tên:", y=80),
             line("Trần Minh Khoa", y=105), line("Ngày sinh: 7-8-2019", y=135),
             line("Giới tính: Nam", y=165), line("Nơi sinh: Hải Phòng", y=195),
             line("Dân tộc: Kinh", y=225), line("Quốc tịch: Việt Nam", y=255),
             line("Họ tên cha: Trần Hư Cấu", y=285), line("Họ tên mẹ: Lê Hư Cấu", y=315),
             line("Ngày đăng ký: 10.8.2019", y=345)]
    data = fields(extract(lines))
    assert data["full_name"].value == "Trần Minh Khoa"
    assert data["date_of_birth"].value == "2019-08-07"
    assert data["father_full_name"].value == "Trần Hư Cấu"
    assert data["registration_date"].value == "2019-08-10"


def admin_lines(decision=False, swap=False):
    left_x, right_x = (420, 20) if swap else (20, 420)
    content = [line("ỦY BAN NHÂN DÂN HƯ CẤU", x=left_x, y=20),
               line("Số: 12/UBND", x=left_x, y=50),
               line("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", x=right_x, y=20),
               line("Hà Nội, ngày 3 tháng 2 năm 2024", x=right_x, y=50)]
    content += [line("QUYẾT ĐỊNH", y=100), line("Về việc hư cấu thử nghiệm", y=125)] if decision else [line("V/v: Hư cấu thử nghiệm", y=100)]
    content += [line("Nơi nhận:", x=20, y=350), line("- Phòng thử nghiệm", x=20, y=375),
                line("- Lưu: VT", x=20, y=400), line("CHỦ TỊCH", x=420, y=380),
                line("Nguyễn Hư Cấu", x=420, y=410)]
    return content


def test_administrative_official_letter_layout():
    result = extract(admin_lines(), DocType.administrative)
    data = fields(result)
    assert data["issuing_body"].value == "ỦY BAN NHÂN DÂN HƯ CẤU"
    assert data["number_symbol"].value == "12/UBND"
    assert data["place"].value == "Hà Nội"
    assert data["issue_date"].value == "2024-02-03"
    assert data["summary"].value == "Hư cấu thử nghiệm"
    assert "Phòng thử nghiệm" in data["recipients"].value
    assert data["signer"].value == "Nguyễn Hư Cấu"
    assert data["signer_title"].value == "CHỦ TỊCH"


def test_administrative_decision_two_column_header():
    data = fields(extract(admin_lines(decision=True), DocType.administrative))
    assert data["issuing_body"].value == "ỦY BAN NHÂN DÂN HƯ CẤU"
    assert data["place"].value == "Hà Nội"
    assert data["document_type"].value == "quyết định"
    assert data["summary"].value == "Về việc hư cấu thử nghiệm"


def test_missing_fields_and_noisy_labels():
    result = extract([line("Căn cước công dân"), line("Ho va te n: Phạm Hư Cấu", y=50)], DocType.citizen_id)
    data = fields(result)
    assert data["full_name"].value == "Phạm Hư Cấu"
    assert data["full_name"].confidence > 0
    assert data["number"].value is None and data["number"].confidence == 0


def test_unknown_and_empty():
    assert classify([]) == (DocType.unknown, 0.0)
    assert extract([]).doc_type == DocType.unknown
    assert extract([line("Một ghi chú bình thường")]).doc_type == DocType.unknown

