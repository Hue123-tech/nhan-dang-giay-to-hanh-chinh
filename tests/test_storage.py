from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image
import pytest

from app import storage
from app.schemas import BBox, DocType, ExtractionResult, Field, OcrLine


def png_bytes():
    stream = BytesIO()
    Image.new("RGB", (30, 20), "white").save(stream, format="PNG")
    return stream.getvalue()


@pytest.fixture
def data_dir():
    directory = Path(".tmp/pytest") / f"storage-{uuid4().hex}"
    directory.mkdir(parents=True)
    return directory


def test_document_files_fields_filters_and_delete(data_dir, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    storage.initialize()
    doc_id = storage.create_document(png_bytes(), "image/png")
    line = OcrLine(text="Số: +123", bbox=BBox(x0=1, y0=2, x1=20, y1=8), confidence=.7)
    result = ExtractionResult(doc_type=DocType.citizen_id, doc_type_confidence=.8,
                              fields=[Field(name="number", label="Số", value="+123", raw="123", confidence=.7)])
    storage.save_result(doc_id, result, [line])
    item = storage.get(doc_id)
    assert item["fields"][0]["raw"] == "123"
    assert item["fields"][0]["value"] == "+123"
    assert item["lines"][0]["text"] == "Số: +123"
    assert storage.update_fields(doc_id, {"number": "456"})
    assert storage.get(doc_id)["status"] == "Đã kiểm tra"
    assert storage.list_documents(search="456", doc_type="citizen_id")[0]["number"] == "456"
    assert storage.delete(doc_id)
    assert storage.get(doc_id) is None


def test_search_ignores_vietnamese_accents_and_keeps_display_filename(data_dir, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    storage.initialize()
    doc_id = storage.create_document(png_bytes(), "image/png", "Hồ sơ Nguyễn.png")
    assert storage.get(doc_id)["original_name"] == "Hồ sơ Nguyễn.png"
    assert storage.file_path(doc_id).name != "Hồ sơ Nguyễn.png"
    assert storage.list_documents(search="ho so nguyen")[0]["id"] == doc_id


def test_pages_are_written_before_ready_status(data_dir, monkeypatch):
    import numpy as np

    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    storage.initialize()
    doc_id = storage.create_document(png_bytes(), "image/png")
    result = ExtractionResult(doc_type=DocType.citizen_id, doc_type_confidence=.9, fields=[])
    page = np.zeros((12, 16, 3), dtype=np.uint8)
    assert storage.save_result(doc_id, result, [], [page])
    item = storage.get(doc_id)
    assert item["status"] == "Chờ kiểm tra"
    assert item["page_count"] == 1
    assert storage.page_path(doc_id, 0).is_file()
    assert storage.reextract_type(doc_id, "birth_certificate")
    assert storage.get(doc_id)["page_count"] == 1
    assert storage.read_page(doc_id, 0).startswith(b"\x89PNG")

