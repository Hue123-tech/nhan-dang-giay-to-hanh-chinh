from io import BytesIO

import pymupdf
import pytest
from PIL import Image

from app.preprocess import DocumentError, preprocess


def png_bytes() -> bytes:
    image = Image.new("RGB", (320, 180), "white")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_png_loads_and_respects_size_limit():
    page = preprocess(png_bytes())[0]
    assert page.shape == (180, 320, 3)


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
