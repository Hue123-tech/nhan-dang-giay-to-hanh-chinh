"""Đọc mã QR trên căn cước gắn chip để đối chiếu với chữ đọc được.

Nội dung QR: số căn cước|số CMND cũ|họ tên|ngày sinh|giới tính|nơi thường trú|ngày cấp.
"""

import re
from datetime import datetime

import cv2
import numpy as np

from app.schemas import Field
from app.text import normalize_text

QR_CONFIDENCE = 0.99


def parse(text: str) -> dict[str, str] | None:
    parts = [normalize_text(part) for part in text.split("|")]
    if len(parts) < 6 or not re.fullmatch(r"\d{12}", parts[0]) or not all(parts[2:6]):
        return None
    try:
        birth = datetime.strptime(parts[3], "%d%m%Y").date().isoformat()
    except ValueError:
        return None
    return {"number": parts[0], "full_name": parts[2].upper(), "date_of_birth": birth, "sex": parts[4],
            "place_of_residence": parts[5]}


def read(image: np.ndarray) -> dict[str, str] | None:
    import zxingcpp

    for scale in (1, 2):
        scaled = image if scale == 1 else cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        for code in zxingcpp.read_barcodes(scaled, formats=zxingcpp.BarcodeFormat.QRCode):
            if values := parse(code.text):
                return values
    return None


def apply(fields: list[Field], values: dict[str, str] | None) -> None:
    """Điền theo QR, giữ chữ OCR đọc được ở raw. Số không khớp thì không dùng QR và báo cần kiểm tra."""
    if not values:
        return
    by_name = {field.name: field for field in fields}
    number = by_name.get("number")
    if number is None:
        return
    if number.value and number.value != values["number"]:
        number.confidence = min(number.confidence, 0.5)
        return
    for name, value in values.items():
        if field := by_name.get(name):
            field.raw = field.raw or value
            field.value = value
            field.confidence = QR_CONFIDENCE
