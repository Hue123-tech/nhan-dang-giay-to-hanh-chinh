from io import BytesIO
from pathlib import Path
from threading import Event
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from app import main, storage
from app.pipeline import process
from app.schemas import BBox, DocType, ExtractionResult, Field, OcrLine


def png_bytes():
    stream = BytesIO()
    Image.new("RGB", (24, 16), "white").save(stream, format="PNG")
    return stream.getvalue()


@pytest.fixture
def data_dir(monkeypatch):
    class FakeEngine:
        def read(self, _image, _page):
            return []

    monkeypatch.setattr(main.worker, "engine", FakeEngine())
    directory = Path(".tmp/pytest") / f"api-{uuid4().hex}"
    directory.mkdir(parents=True)
    return directory


def setup_doc(data_dir, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    storage.initialize()
    doc_id = storage.create_document(png_bytes(), "image/png")
    storage.save_result(doc_id, ExtractionResult(doc_type=DocType.citizen_id, doc_type_confidence=.9,
        fields=[Field(name="number", label="Số", value="=1+1", raw="11", confidence=.5)]),
        [OcrLine(text="Số 11", bbox=BBox(x0=1, y0=1, x1=20, y1=8), confidence=.9)])
    return doc_id


def test_delete_while_worker_reads(data_dir, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    started = Event()
    release = Event()

    def wait_for_delete(_image, _page):
        started.set()
        assert release.wait(10)
        return []

    monkeypatch.setattr(main.worker.engine, "read", wait_for_delete)
    with TestClient(main.app) as client:
        uploaded = client.post("/api/documents", files={"file": ("a.png", png_bytes())})
        doc_id = uploaded.json()["id"]
        url = f"/api/documents/{doc_id}"
        try:
            assert started.wait(10)
            assert client.put(url + "/type", json={"doc_type": "citizen_id"}).status_code == 409
            assert client.delete(url).status_code == 204
        finally:
            release.set()
    assert storage.get(doc_id) is None
    assert not list(data_dir.glob(f"{doc_id}*"))


def test_upload_content_validation_and_list_export(data_dir, monkeypatch):
    setup_doc(data_dir, monkeypatch)
    monkeypatch.setattr(main.worker, "submit", lambda _doc_id: None)
    with TestClient(main.app) as client:
        response = client.post("/api/documents", files={"file": ("fake.txt", png_bytes(), "text/plain")})
        assert response.status_code == 202
        storage.set_status(response.json()["id"], "Lỗi nhận dạng", "fake worker")
        assert client.get("/api/documents", params={"doc_type": "citizen_id"}).json()
        csv_response = client.get("/api/export.csv")
        assert csv_response.content.startswith(b"\xef\xbb\xbf")
        assert b"'=1+1" in csv_response.content
        assert client.post("/api/documents", files={"file": ("bad.png", b"not png", "image/png")}).status_code == 400


def test_detail_update_reextract_export_and_delete(data_dir, monkeypatch):
    doc_id = setup_doc(data_dir, monkeypatch)
    with TestClient(main.app) as client:
        assert client.get(f"/api/documents/{doc_id}").status_code == 200
        saved = client.put(f"/api/documents/{doc_id}/fields", json={"fields": {"number": "123"}})
        assert saved.json()["fields"][0]["value"] == "123"
        changed = client.put(f"/api/documents/{doc_id}/type", json={"doc_type": "administrative"})
        assert changed.status_code == 200
        assert client.get(f"/api/documents/{doc_id}/export").json()["doc_type"] == "administrative"
        assert client.delete(f"/api/documents/{doc_id}").status_code == 204
        assert client.get(f"/api/documents/{doc_id}").status_code == 404


def test_upload_name_dates_and_host_validation(data_dir, monkeypatch):
    doc_id = setup_doc(data_dir, monkeypatch)
    storage.save_result(doc_id, ExtractionResult(doc_type=DocType.birth_certificate, doc_type_confidence=.9,
        fields=[Field(name="date_of_birth", label="Ngày sinh", value="2024-03-05", raw="2024-03-05", confidence=.9)]), [])
    with TestClient(main.app) as client:
        uploaded = client.post("/api/documents", files={"file": ("../Hồ sơ.png", png_bytes(), "image/png")})
        item = client.get(f"/api/documents/{uploaded.json()['id']}").json()
        assert item["original_name"] == "Hồ sơ.png"
        assert item["filename"] != item["original_name"]
        assert client.put(f"/api/documents/{doc_id}/fields", json={"fields": {"date_of_birth": "31/02/2024"}}).status_code == 422
        response = client.put(f"/api/documents/{doc_id}/fields", json={"fields": {"date_of_birth": "05/03/2024"}})
        assert response.status_code == 200
        assert response.json()["fields"][0]["value"] == "2024-03-05"
        assert client.get("/", headers={"host": "evil.example"}).status_code == 400


def test_csv_exports_union_and_protects_only_formula_values(data_dir, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    storage.initialize()
    first = storage.create_document(png_bytes(), "image/png", "Một.png")
    second = storage.create_document(png_bytes(), "image/png", "Hai.png")
    storage.save_result(first, ExtractionResult(doc_type=DocType.administrative, doc_type_confidence=.8,
        fields=[Field(name="summary", label="Trích yếu", value="- Như trên", raw="- Như trên", confidence=.9)]), [])
    storage.save_result(second, ExtractionResult(doc_type=DocType.citizen_id, doc_type_confidence=.8,
        fields=[Field(name="date_of_birth", label="Ngày sinh", value="2024-03-05", raw="", confidence=.9)]), [])
    with TestClient(main.app) as client:
        content = client.get("/api/export.csv").content.decode("utf-8-sig")
    assert "Tên tệp" in content and "Trích yếu" in content and "Ngày sinh" in content
    assert "- Như trên" in content and "'- Như trên" not in content
    assert "05/03/2024" in content
    assert "Văn bản hành chính" in content and "Căn cước công dân" in content


def test_delete_during_ocr_does_not_recreate_document(data_dir, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    storage.initialize()
    doc_id = storage.create_document(png_bytes(), "image/png")
    storage.delete(doc_id)
    result = ExtractionResult(doc_type=DocType.unknown, doc_type_confidence=0, fields=[])
    assert not storage.save_result(doc_id, result, [], [Image.new("RGB", (2, 2))])
    assert storage.get(doc_id) is None
    assert not list(data_dir.glob(f"{doc_id}_page_*.png"))


def test_fake_engine_pipeline_saves_pages_before_review(data_dir, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(data_dir))
    storage.initialize()
    doc_id = storage.create_document(png_bytes(), "image/png", "fake.png")

    class FakeEngine:
        def read(self, _image, _page):
            return []

    output = process(png_bytes(), "fake.png", FakeEngine())
    assert storage.save_result(doc_id, output.extraction, output.lines, output.pages)
    item = storage.get(doc_id)
    assert item["page_count"] == len(output.pages) == 1
    assert storage.page_path(doc_id, 0).is_file()
    assert item["status"] == "Chờ kiểm tra"

