from app.classify import classify
from app.extract import extract
from app.schemas import BBox, DocType, OcrLine


def line(text, x=20, y=20, *, page=0, width=210, height=18):
    return OcrLine(text=text, bbox=BBox(x0=x, y0=y, x1=x + width, y1=y + height), confidence=.95, page=page)


def values(lines):
    return {field.name: field.value for field in extract(lines, DocType.administrative).fields}


def admin_lines(motto=True, page=0):
    result = [line("SỞ HƯ CẤU", 20, 20, page=page), line("PHÒNG GIÁO DỤC HƯ CẤU", 20, 44, page=page),
              line("Số: 12/2024/QĐ-UBND", 20, 70, page=page)]
    if motto:
        result.append(line("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", 440, 20, page=page))
    result += [line("Hà Nội, ngày 3 tháng 2 năm 2024", 440, 50, page=page),
               line("QUYẾT ĐỊNH", 220, 105, page=page), line("Về việc kiểm tra", 220, 130, page=page),
               line("Nơi nhận:", 20, 350, page=page), line("- Văn phòng", 20, 374, page=page),
               line("KT. CHỦ TỊCH", 440, 380, page=page), line("(Đã ký)", 440, 404, page=page),
               line("Nguyễn Văn An", 440, 428, page=page)]
    return result


def test_administrative_header_footer_and_wrapped_agency():
    data = values(admin_lines())
    assert data["issuing_body"] == "PHÒNG GIÁO DỤC HƯ CẤU"
    assert data["number_symbol"] == "12/2024/QĐ-UBND"
    assert data["issue_date"] == "2024-02-03"
    assert data["summary"] == "Về việc kiểm tra"
    assert data["signer"] == "Nguyễn Văn An"
    assert data["signer_title"] == "KT. CHỦ TỊCH"


def test_administrative_without_motto_and_signature_on_page_two():
    lines = admin_lines(motto=False, page=0)
    lines += [line("CHỦ TỊCH", 440, 380, page=1), line("(Đã ký)", 440, 404, page=1),
              line("NGUYỄN VĂN AN", 440, 428, page=1)]
    assert values(lines)["signer"] == "NGUYỄN VĂN AN"


def test_administrative_scale_is_invariant():
    baseline = values(admin_lines())
    scaled = [line(item.text, item.bbox.x0 * 3, item.bbox.y0 * 3, page=item.page,
                   width=(item.bbox.x1 - item.bbox.x0) * 3, height=(item.bbox.y1 - item.bbox.y0) * 3)
              for item in admin_lines()]
    assert values(scaled) == baseline


def test_motto_and_body_mention_do_not_classify_document():
    lines = [line("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"), line("Thư mời tham dự cuộc họp", y=50),
             line("Nội dung có nhắc đến quyết định", y=80)]
    assert classify(lines)[0] == DocType.unknown


def test_summary_collects_wrapped_lines_and_stops_at_body():
    lines = [line("QUYẾT ĐỊNH", 220, 100), line("Về việc triển khai", 220, 125),
             line("nhiệm vụ mới", 220, 148), line("Căn cứ tình hình thực tế", 220, 173)]
    assert values(lines)["summary"] == "Về việc triển khai nhiệm vụ mới"
