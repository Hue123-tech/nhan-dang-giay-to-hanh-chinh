import cv2
import numpy as np
import pytest

from app import card, qr
from app.extract import extract
from app.ocr import crop_line, rotate, text_angle
from app.schemas import BBox, DocType, Field, OcrLine


def printed_lines(kind, matrix):
    """Các dòng in sẵn của thẻ sau khi đặt vào ảnh theo ma trận 2x3."""
    lines = []
    for anchor in card.ANCHORS[kind]:
        right = anchor.right or (anchor.left[0] + 200, anchor.left[1])
        (x0, y0), (x1, y1) = (matrix @ (*point, 1) for point in (anchor.left, right))
        middle = (y0 + y1) / 2
        lines.append(OcrLine(text=anchor.text, bbox=BBox(x0=x0, y0=middle - 12, x1=x1, y1=middle + 12), confidence=0.9))
    return lines


@pytest.mark.parametrize("kind", list(card.ANCHORS))
def test_card_is_found_and_cropped_from_photo(kind):
    placed = np.array([[0.5, 0, 300], [0, 0.5, 700]])
    lines = printed_lines(kind, placed)
    lines.append(OcrLine(text="Ctrl", bbox=BBox(x0=10, y0=20, x1=60, y1=50), confidence=0.9))
    image = np.full((1500, 1400, 3), 200, np.uint8)
    result = card.align(image, lines, kind)
    assert result is not None
    cropped, moved = result
    assert abs(cropped.shape[1] / cropped.shape[0] - 85.6 / 54) < 0.05
    assert "Ctrl" not in [line.text for line in moved]
    assert card.locate(moved, kind) is not None


def test_too_few_printed_lines_is_not_a_card():
    lines = printed_lines(DocType.citizen_id, np.eye(2, 3))[:2]
    assert card.locate(lines, DocType.citizen_id) is None
    assert card.locate([], DocType.citizen_id) is None


def test_name_is_taken_from_its_place_when_label_is_unreadable():
    lines = [line for line in printed_lines(DocType.citizen_id, np.eye(2, 3)) if line.text != "Họ và tên"]
    lines.append(OcrLine(text="ĐỖ THỊ MẪU", bbox=BBox(x0=480, y0=565, x1=900, y1=615), confidence=0.9))
    fields = {field.name: field for field in extract(lines, DocType.citizen_id).fields}
    assert fields["full_name"].value == "ĐỖ THỊ MẪU"


QR_TEXT = "000111222333||Đỗ Thị Mẫu|04052001|Nữ|Thôn Trung, Bình An, Đông Phú|01012022"


def test_qr_text():
    values = qr.parse(QR_TEXT)
    assert values["date_of_birth"] == "2001-05-04"
    assert values["full_name"] == "ĐỖ THỊ MẪU"
    assert qr.parse("https://example.com") is None
    assert qr.parse("000111222333||A|99999999|Nam|B|01012022") is None


def make_fields(number):
    return [Field(name="number", label="Số", value=number, raw=number, confidence=0.9),
            Field(name="full_name", label="Họ và tên", value="ĐỖ THỊ MÂU", raw="ĐỖ THỊ MÂU", confidence=0.9)]


def test_qr_corrects_ocr_and_keeps_what_ocr_read():
    fields = make_fields("000111222333")
    qr.apply(fields, qr.parse(QR_TEXT))
    assert (fields[1].value, fields[1].raw) == ("ĐỖ THỊ MẪU", "ĐỖ THỊ MÂU")


def test_qr_of_another_card_is_not_used():
    fields = make_fields("000999888777")
    qr.apply(fields, qr.parse(QR_TEXT))
    assert fields[1].value == "ĐỖ THỊ MÂU"
    assert fields[0].confidence <= 0.5


def test_qr_is_read_from_image():
    import zxingcpp

    code = np.array(zxingcpp.create_barcode(QR_TEXT, zxingcpp.BarcodeFormat.QRCode).to_image(scale=6))
    image = cv2.copyMakeBorder(cv2.cvtColor(code, cv2.COLOR_GRAY2BGR), 80, 80, 80, 80, cv2.BORDER_CONSTANT,
                               value=(255, 255, 255))
    assert qr.read(image)["number"] == "000111222333"
    assert qr.read(np.full((300, 300, 3), 255, np.uint8)) is None


@pytest.mark.parametrize("angle", [-60, -20, 15, 40])
def test_text_angle(angle):
    direction = np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])
    normal = np.array([-direction[1], direction[0]])
    start = np.array([300.0, 300.0])
    polygon = np.float32([start, start + 200 * direction, start + 200 * direction + 20 * normal, start + 20 * normal])
    assert abs(text_angle([polygon]) - angle) < 0.5
    assert text_angle([]) is None


def test_rotate_keeps_whole_image_and_tilted_line_is_straightened():
    assert rotate(np.zeros((100, 200, 3), np.uint8), 90).shape[:2] == (200, 100)
    polygon = np.float32([[50, 50], [250, 80], [247, 100], [47, 70]])
    height, width = crop_line(np.zeros((200, 300, 3), np.uint8), polygon).shape[:2]
    assert height < 30 and width > 200
