from io import BytesIO
from pathlib import Path

from PIL import Image
import pytest

from app.ocr import LocalOcrEngine
from app.pipeline import process
from app.schemas import BBox, OcrLine


class FakeEngine:
    def __init__(self):
        self.pages = []

    def read(self, image, page):
        self.pages.append(page)
        return [OcrLine(text="CĂN CƯỚC CÔNG DÂN", bbox=BBox(x0=10, y0=12, x1=230, y1=40),
                        confidence=0.9, page=page),
                OcrLine(text="Số / No.: 012345678901", bbox=BBox(x0=10, y0=60, x1=230, y1=88),
                        confidence=0.9, page=page)]


def test_pipeline_uses_fake_engine_and_keeps_pixel_coordinates():
    image = Image.new("RGB", (400, 240), "white")
    stream = BytesIO()
    image.save(stream, format="PNG")
    engine = FakeEngine()
    result = process(stream.getvalue(), "tài_liệu.png", engine)
    assert len(result.pages) == 1
    assert engine.pages == [0]
    assert result.lines[0].bbox.x1 <= result.pages[0].shape[1]
    assert result.lines[0].page == 0
    assert result.extraction.doc_type.value == "citizen_id"


def test_pdf_text_layer_skips_fake_engine():
    import pymupdf

    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((30, 50), "CĂN CƯỚC CÔNG DÂN", fontsize=14)
    page.insert_text((30, 75), "Số / No.: 012345678901", fontsize=14)
    data = document.tobytes()
    document.close()
    engine = FakeEngine()
    result = process(data, "có_văn_bản.pdf", engine)
    assert engine.pages == []
    assert result.lines
    assert all(line.confidence == 1.0 for line in result.lines)
    assert max(line.bbox.x1 for line in result.lines) <= result.pages[0].shape[1]


def test_rotated_pdf_text_boxes_follow_rendered_page():
    import pymupdf

    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((30, 50), "CĂN CƯỚC CÔNG DÂN", fontsize=14)
    page.set_rotation(90)
    data = document.tobytes()
    document.close()
    result = process(data, "xoay.pdf", FakeEngine())
    line = result.lines[0]
    assert line.bbox.x0 > result.pages[0].shape[1] * 0.65
    assert line.bbox.y0 < result.pages[0].shape[0] * 0.3


@pytest.mark.slow
@pytest.mark.parametrize("kind", ["administrative", "citizen_id", "birth_certificate"])
def test_local_ocr_runs_on_each_sample_type(kind):
    path = Path(__file__).resolve().parent.parent / "samples" / f"{kind}_01.png"
    result = process(path.read_bytes(), path.name, LocalOcrEngine())
    assert result.lines
    assert all(0 <= line.bbox.x0 < line.bbox.x1 <= result.pages[line.page].shape[1] for line in result.lines)
