from io import BytesIO

import pymupdf
import pytest
from PIL import Image

from app.preprocess import DocumentError, _deskew, preprocess


def png_bytes() -> bytes:
    image = Image.new("RGB", (320, 180), "white")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_png_loads_and_respects_size_limit():
    page = preprocess(png_bytes())[0]
    assert page.shape == (180, 320, 3)
    assert page.dtype.name == "uint8"


def test_jpeg_exif_rotation_is_applied():
    image = Image.new("RGB", (100, 200), "white")
    image.getexif()[274] = 6
    output = BytesIO()
    image.save(output, format="JPEG", exif=image.getexif())
    page = preprocess(output.getvalue())[0]
    assert page.shape[:2] == (100, 200)


def test_pdf_is_rendered_at_expected_size_and_limited_to_ten_pages():
    document = pymupdf.open()
    for _ in range(11):
        document.new_page(width=300, height=400)
    data = document.tobytes()
    document.close()
    pages = preprocess(data)
    assert len(pages) == 10
    assert pages[0].shape[:2] == (1112, 834)


@pytest.mark.parametrize("data", [b"", b"not an image", b"%PDF broken"])
def test_invalid_or_empty_input_has_clear_error(data):
    with pytest.raises(DocumentError, match="Tệp không đọc được"):
        preprocess(data)


def test_encrypted_pdf_has_clear_error():
    document = pymupdf.open()
    document.new_page()
    data = document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="secret")
    document.close()
    with pytest.raises(DocumentError, match="Tệp không đọc được"):
        preprocess(data)


@pytest.mark.parametrize("angle", [-4, -0.8, 0, 0.8, 2.5, 6])
def test_sparse_text_deskew_recovers_page_angle(angle):
    import cv2
    import numpy as np

    image = np.full((520, 760), 255, dtype=np.uint8)
    for row, text in enumerate(("Sparse document line", "Second line of text", "Last short line")):
        cv2.putText(image, text, (110, 100 + row * 125), cv2.FONT_HERSHEY_SIMPLEX, 1.1, 0, 2)
    matrix = cv2.getRotationMatrix2D((380, 260), angle, 1)
    tilted = cv2.warpAffine(image, matrix, (760, 520), borderValue=255)
    corrected = _deskew(tilted)
    edges = cv2.Canny(corrected, 40, 120)
    segments = cv2.HoughLinesP(edges, 1, np.pi / 720, 35, minLineLength=100, maxLineGap=30)
    assert segments is not None
    slopes = [abs(np.degrees(np.arctan2(y2 - y1, x2 - x1))) for [x1, y1, x2, y2] in segments.reshape(-1, 4)
              if abs(x2 - x1) > abs(y2 - y1) * 2]
    assert np.median(slopes) < 0.4
