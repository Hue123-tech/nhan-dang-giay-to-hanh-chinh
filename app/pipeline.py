"""Ghép tiền xử lý, OCR và trích xuất."""

from dataclasses import dataclass

import numpy as np

from app import card, qr
from app.extract import extract
from app.ocr import LocalOcrEngine, OcrEngine
from app.preprocess import pdf_text_lines, preprocess
from app.schemas import DocType, ExtractionResult, Field, OcrLine


@dataclass
class PipelineResult:
    """Kết quả gồm ảnh trang, dòng OCR và trường trích xuất."""

    pages: list[np.ndarray]
    lines: list[OcrLine]
    extraction: ExtractionResult


def filled(fields: list[Field]) -> int:
    return sum(field.value is not None for field in fields)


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
            if hasattr(reader, "upright"):
                image = pages[page_index] = reader.upright(image)
            page_lines = reader.read(image, page_index)
        lines.extend(page_lines)
    lines.sort(key=lambda line: (line.page, line.bbox.y0, line.bbox.x0))
    extraction = extract(lines)
    if len(pages) == 1 and extraction.doc_type in card.ANCHORS:
        codes = qr.read(pages[0]) if extraction.doc_type == DocType.citizen_id else None
        aligned = card.align(pages[0], lines, extraction.doc_type)
        if aligned:
            fields = extract(aligned[1], extraction.doc_type).fields
            # Khớp khuôn mà mất bớt thông tin thì thẻ có bố cục khác, giữ ảnh ban đầu.
            if filled(fields) >= filled(extraction.fields):
                pages[0], lines = aligned
                extraction = extraction.model_copy(update={"fields": fields})
        qr.apply(extraction.fields, codes)
    return PipelineResult(pages=pages, lines=lines, extraction=extraction)
