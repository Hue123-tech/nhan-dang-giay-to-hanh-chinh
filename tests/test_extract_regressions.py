from app.classify import classify
from app.extract import extract
from app.extract.administrative import find_signer
from app.schemas import BBox, DocType, OcrLine


def line(text, x, y, *, page=0, width=210, height=18):
    return OcrLine(text=text, bbox=BBox(x0=x, y0=y, x1=x + width, y1=y + height), confidence=0.95, page=page)


def data(lines, kind=DocType.administrative):
    return {field.name: field.value for field in extract(lines, kind).fields}


def sample_admin(scale=1, dx=0, dy=0):
    records = [
        ("SỞ HƯ CẤU", 20, 20),
        ("PHÒNG GIÁO DỤC HƯ CẤU", 20, 44),
        ("Số: 12/2024/QĐ-UBND", 20, 70),
        ("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", 440, 20),
        ("Hà Nội, ngày 3 tháng 2 năm 2024", 440, 50),
        ("QUYẾT ĐỊNH", 220, 105),
        ("Về việc kiểm tra", 220, 130),
        ("Kính gửi: Các đơn vị", 220, 155),
        ("Nơi nhận:", 20, 350),
        ("- Văn phòng", 20, 374),
        ("KT. CHỦ TỊCH", 440, 380),
        ("(Đã ký)", 440, 404),
        ("Nguyễn Văn An", 440, 428),
    ]
    return [line(text, dx + x * scale, dy + y * scale, width=210 * scale, height=18 * scale) for text, x, y in records]


def test_admin_geometry_is_invariant_to_scale_and_offset():
    baseline = data(sample_admin())
    assert data(sample_admin(5, 730, 410)) == baseline
    assert baseline["issuing_body"] == "PHÒNG GIÁO DỤC HƯ CẤU"
    assert baseline["number_symbol"] == "12/2024/QĐ-UBND"


def test_signer_uses_last_signing_page_and_y_order():
    lines = [line("CHỦ TỊCH", 440, 200, page=1), line("Lê Thị Bình", 440, 250, page=1),
             line("Nơi nhận:", 20, 180, page=1), line("MẪU", 450, 280, page=1),
             line("Trang 2", 20, 400, page=1)]
    signer, title = find_signer(lines)
    assert signer == ("Lê Thị Bình", 1)
    assert title == ("CHỦ TỊCH", 0)


def test_signer_requires_person_like_line():
    lines = [line("GIÁM ĐỐC", 440, 200), line("(Đã ký)", 440, 230), line("MẪU", 440, 260)]
    assert find_signer(lines) == (None, ("GIÁM ĐỐC", 0))


def test_number_prefixes_and_wrapped_parent_agency():
    lines = [line("BỘ HƯ CẤU", 20, 20), line("SỞ TÀI CHÍNH HƯ CẤU", 20, 43),
             line("Số: 125/UBND-VP", 20, 70), line("Độc lập - Tự do", 440, 20),
             line("Thông báo", 220, 110)]
    result = data(lines)
    assert result["issuing_body"] == "SỞ TÀI CHÍNH HƯ CẤU"
    assert result["number_symbol"] == "125/UBND-VP"
    assert result["document_type"] == "thông báo"


def test_type_ignores_constitutional_motto_and_body_mentions():
    lines = [line("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", 20, 20),
             line("Thư mời tham dự cuộc họp", 20, 50),
             line("Nội dung có nhắc đến quyết định", 20, 80)]
    assert classify(lines)[0] == DocType.unknown
    assert data(lines)["document_type"] is None


def test_summary_stops_at_salutation_and_collects_wrapped_lines():
    lines = [line("QUYẾT ĐỊNH", 220, 100), line("Về việc triển khai", 220, 125),
             line("nhiệm vụ mới", 220, 148), line("Căn cứ tình hình thực tế", 220, 173)]
    assert data(lines)["summary"] == "Về việc triển khai nhiệm vụ mới"


def test_identity_labels_do_not_capture_parent_and_address_continues():
    lines = [line("Họ tên cha: Trần Văn Cha", 20, 20), line("Số định danh cá nhân: 012345678901", 20, 50),
             line("Nơi cư trú:", 20, 80), line("Số 1, Đường Chính", 20, 104),
             line("Phường Trung Tâm", 20, 128), line("Ngày sinh: 01/02/2000", 20, 155)]
    fields = data(lines, DocType.citizen_id)
    assert fields["full_name"] is None
    assert fields["number"] == "012345678901"
    assert fields["place_of_residence"] == "Số 1, Đường Chính Phường Trung Tâm"


def test_birth_certificate_long_label_variants():
    lines = [line("Họ, chữ đệm, tên: Nguyễn Minh An", 20, 20),
             line("Ngày, tháng, năm sinh: 02/03/2020", 20, 50),
             line("Họ, chữ đệm, tên cha: Nguyễn Văn B", 20, 80),
             line("Họ, chữ đệm, tên mẹ: Trần Thị C", 20, 110),
             line("Ngày, tháng, năm đăng ký: 05/03/2020", 20, 140)]
    fields = data(lines, DocType.birth_certificate)
    assert fields["full_name"] == "Nguyễn Minh An"
    assert fields["date_of_birth"] == "2020-03-02"
    assert fields["father_full_name"] == "Nguyễn Văn B"
    assert fields["mother_full_name"] == "Trần Thị C"
    assert fields["registration_date"] == "2020-03-05"
