"""Đọc và chuẩn hóa ảnh giấy tờ trước khi OCR."""

from __future__ import annotations

from io import BytesIO

import cv2
import numpy as np
import pymupdf
from PIL import Image, ImageOps


class DocumentError(ValueError):
    """Lỗi đầu vào tài liệu không thể xử lý."""


ERROR_MESSAGE = "Tệp không đọc được, rỗng hoặc được mã hóa. Kiểm tra lại tài liệu."
MAX_PAGES = 10
MAX_SIDE = 2200


def _resize(image: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    scale = min(1.0, MAX_SIDE / max(height, width))
    if scale < 1.0:
        image = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
    return image


def _deskew_angle(gray: np.ndarray) -> float:
    scale = min(1.0, 900 / max(gray.shape))
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
    binary = cv2.threshold(small, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    components = cv2.connectedComponentsWithStats(binary, 8)
    for index, (_, _, width, height, area) in enumerate(components[2][1:], 1):
        if width > binary.shape[1] * 0.7 or height > binary.shape[0] * 0.7 or area > binary.size * 0.03:
            binary[components[1] == index] = 0
    if cv2.countNonZero(binary) < 20:
        return 0.0

    def score(angle: float) -> float:
        height, width = binary.shape
        matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
        rotated = cv2.warpAffine(binary, matrix, (width, height), flags=cv2.INTER_NEAREST,
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        rows = np.count_nonzero(rotated, axis=1).astype(np.float64)
        return float(np.var(rows))

    coarse = [(score(angle), angle) for angle in np.arange(-8.0, 8.01, 0.5)]
    baseline = score(0.0)
    best_score, best_angle = max(coarse)
    fine = [(score(angle), angle) for angle in np.arange(best_angle - 0.5, best_angle + 0.501, 0.1)]
    best_score, best_angle = max(fine)
    if abs(best_angle) <= 0.3 or best_score < baseline * 1.03:
        return 0.0
    return float(best_angle)


def _deskew(gray: np.ndarray) -> np.ndarray:
    angle = _deskew_angle(gray)
    return _rotate(gray, angle) if angle else gray


def _rotate(image: np.ndarray, angle: float) -> np.ndarray:
    height, width = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    return cv2.warpAffine(image, matrix, (width, height), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))


def _normalize(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    angle = _deskew_angle(gray)
    return _rotate(image, angle) if angle else image


def _from_image(data: bytes) -> list[np.ndarray]:
    with Image.open(BytesIO(data)) as source:
        if source.format not in {"JPEG", "PNG"}:
            raise DocumentError(ERROR_MESSAGE)
        image = ImageOps.exif_transpose(source).convert("RGB")
        bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    return [_normalize(_resize(bgr))]


def _from_pdf(data: bytes) -> list[np.ndarray]:
    document = pymupdf.open(stream=data, filetype="pdf")
    try:
        if document.is_encrypted and not document.authenticate(""):
            raise DocumentError(ERROR_MESSAGE)
        if document.page_count == 0:
            raise DocumentError(ERROR_MESSAGE)
        pages = []
        for page in document[:MAX_PAGES]:
            pixmap = page.get_pixmap(dpi=200, alpha=False)
            image = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width, pixmap.n)
            if pixmap.n == 4:
                image = cv2.cvtColor(image, cv2.COLOR_RGBA2BGR)
            else:
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            pages.append(_normalize(_resize(image)))
        return pages
    finally:
        document.close()


def preprocess(data: bytes) -> list[np.ndarray]:
    """Trả về tối đa mười trang ảnh BGR đã chuẩn hóa."""
    if not data:
        raise DocumentError(ERROR_MESSAGE)
    try:
        pages = _from_pdf(data) if data.lstrip().startswith(b"%PDF") else _from_image(data)
        if not pages or any(page.size == 0 for page in pages):
            raise DocumentError(ERROR_MESSAGE)
        return pages
    except DocumentError:
        raise
    except Exception as error:
        raise DocumentError(ERROR_MESSAGE) from error


def pdf_text_lines(data: bytes, pages: list[np.ndarray]):
    """Đọc text layer PDF, đổi bbox sang pixel ảnh tương ứng."""
    from app.schemas import BBox, OcrLine

    result: dict[int, list[OcrLine]] = {}
    if not data.lstrip().startswith(b"%PDF"):
        return result
    document = pymupdf.open(stream=data, filetype="pdf")
    try:
        for page_index, image in enumerate(pages):
            page = document[page_index]
            scale_x, scale_y = image.shape[1] / page.rect.width, image.shape[0] / page.rect.height
            lines = []
            for block in page.get_text("dict").get("blocks", []):
                for paragraph in block.get("lines", []):
                    text = "".join(span["text"] for span in paragraph.get("spans", [])).strip()
                    if not text:
                        continue
                    x0, y0, x1, y1 = pymupdf.Rect(paragraph["bbox"]) * page.rotation_matrix
                    lines.append(OcrLine(text=text, bbox=BBox(x0=x0 * scale_x, y0=y0 * scale_y,
                                                               x1=x1 * scale_x, y1=y1 * scale_y),
                                         confidence=1.0, page=page_index))
            if lines:
                result[page_index] = sorted(lines, key=lambda line: (line.bbox.y0, line.bbox.x0))
        return result
    finally:
        document.close()
