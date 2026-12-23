"""Ghép tiền xử lý, OCR và trích xuất."""

from dataclasses import dataclass

import numpy as np

from app.extract import extract
from app.ocr import LocalOcrEngine, OcrEngine
from app.preprocess import pdf_text_lines, preprocess
from app.schemas import ExtractionResult, OcrLine


@dataclass
class PipelineResult:
    """Kết quả gồm ảnh trang, dòng OCR và trường trích xuất."""

    pages: list[np.ndarray]
    lines: list[OcrLine]
    extraction: ExtractionResult


def process(data: bytes, filename: str, engine: OcrEngine | None = None) -> PipelineResult:
    """Xử lý tài liệu và trả các bbox theo pixel ảnh trang."""
    del filename  # Kiểu tệp được xác định từ nội dung để hỗ trợ tên Unicode.
    pages = preprocess(data)
    text_pages = pdf_text_lines(data, pages)
    reader = engine or LocalOcrEngine()
    lines = []
    for page_index, image in enumerate(pages):
        page_lines = text_pages.get(page_index)
        if page_lines is None:
            page_lines = reader.read(image, page_index)
        lines.extend(page_lines)
    lines.sort(key=lambda line: (line.page, line.bbox.y0, line.bbox.x0))
    return PipelineResult(pages=pages, lines=lines, extraction=extract(lines))
