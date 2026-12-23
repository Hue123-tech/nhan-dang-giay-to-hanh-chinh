"""API cục bộ cho danh sách và trang kiểm tra."""

from __future__ import annotations

import csv
import io
import json
import re
from contextlib import asynccontextmanager
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

import pymupdf
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

from app import storage
from app.schemas import DocType
from app.text import fold_text
from app.worker import OcrWorker

MAX_UPLOAD = 15 * 1024 * 1024
worker = OcrWorker()


def is_date_field(name: str) -> bool:
    return name in {"date_of_birth", "registration_date", "issue_date", "valid_until"}


@asynccontextmanager
async def lifespan(_app):
    worker.start()
    try:
        yield
    finally:
        worker.close()


app = FastAPI(lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")


class FieldUpdate(BaseModel):
    fields: dict[str, str | None]


class TypeUpdate(BaseModel):
    doc_type: DocType


def detect_type(data: bytes) -> str:
    if data.startswith(b"%PDF"):
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
            valid = not doc.is_encrypted and 1 <= len(doc) <= 10
            doc.close()
            if valid:
                return "application/pdf"
        except Exception:
            pass
        raise HTTPException(400, "PDF không hợp lệ. Chọn PDF từ 1 đến 10 trang, không có mật khẩu.")
    try:
        with Image.open(BytesIO(data)) as image:
            kind = image.format
            image.verify()
        if kind == "JPEG":
            return "image/jpeg"
        if kind == "PNG":
            return "image/png"
    except Exception:
        pass
    raise HTTPException(400, "Tệp không phải JPG, PNG hoặc PDF hợp lệ. Chọn tệp khác.")


def required(doc_id: str) -> dict:
    item = storage.get(doc_id)
    if item is None:
        raise HTTPException(404, "Không tìm thấy giấy tờ.")
    return item


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/review")
def review_page():
    return FileResponse(Path(__file__).parent / "static" / "review.html")


@app.post("/api/documents", status_code=202)
async def upload(file: UploadFile = File(...)):
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Tệp vượt quá 15 MB. Chọn tệp nhỏ hơn.")
    media_type = detect_type(data)
    doc_id = storage.create_document(data, media_type, file.filename or "")
    worker.submit(doc_id)
    return {"id": doc_id, "status": "Đang nhận dạng"}


@app.get("/api/documents")
def documents(search: str = "", doc_type: str = "", status: str = ""):
    if doc_type and doc_type not in {item.value for item in DocType}:
        raise HTTPException(400, "Loại giấy tờ không hợp lệ.")
    return storage.list_documents(search.strip(), doc_type, status)


@app.get("/api/documents/{doc_id}")
def document(doc_id: str):
    return required(doc_id)


@app.get("/api/documents/{doc_id}/status")
def document_status(doc_id: str):
    item = required(doc_id)
    return {key: item[key] for key in ("status", "error", "page_count")}


@app.get("/api/documents/{doc_id}/pages/{page}")
def page_image(doc_id: str, page: int):
    data = storage.read_page(doc_id, page)
    if data is None:
        raise HTTPException(404, "Trang ảnh chưa sẵn sàng hoặc không tồn tại.")
    return Response(data, media_type="image/png")


@app.put("/api/documents/{doc_id}/fields")
def save_fields(doc_id: str, body: FieldUpdate):
    item = required(doc_id)
    fields = {field["name"]: field for field in item["fields"]}
    for name, value in body.fields.items():
        field = fields.get(name)
        if not field:
            continue
        if name == "valid_until" and fold_text(value or "") == "khong thoi han":
            body.fields[name] = "Không thời hạn"
        elif value and is_date_field(name):
            if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", value):
                raise HTTPException(422, "Ngày chưa đúng. Nhập theo dạng ngày/tháng/năm, ví dụ 05/03/2024.")
            try:
                parsed = datetime.strptime(value, "%d/%m/%Y").date()
            except ValueError:
                raise HTTPException(422, "Ngày chưa đúng. Nhập theo dạng ngày/tháng/năm, ví dụ 05/03/2024.")
            body.fields[name] = parsed.isoformat()
    if not storage.update_fields(doc_id, body.fields):
        raise HTTPException(400, "Danh sách trường không hợp lệ. Tải lại giấy tờ rồi thử lại.")
    return required(doc_id)


@app.put("/api/documents/{doc_id}/type")
def change_type(doc_id: str, body: TypeUpdate):
    item = required(doc_id)
    if body.doc_type == DocType.unknown:
        raise HTTPException(400, "Chọn một loại giấy tờ cụ thể.")
    if item["status"] not in ("Chờ kiểm tra", "Đã kiểm tra"):
        raise HTTPException(409, "Chưa có kết quả để đổi loại giấy tờ.")
    if not storage.reextract_type(doc_id, body.doc_type.value):
        raise HTTPException(404, "Không tìm thấy giấy tờ.")
    return required(doc_id)


@app.delete("/api/documents/{doc_id}", status_code=204)
def remove(doc_id: str):
    if not storage.delete(doc_id):
        raise HTTPException(404, "Không tìm thấy giấy tờ.")
    return Response(status_code=204)


@app.get("/api/documents/{doc_id}/export")
def export_one(doc_id: str):
    item = required(doc_id)
    payload = {key: item[key] for key in ("id", "uploaded_at", "status", "doc_type", "type_confidence", "fields")}
    return Response(json.dumps(payload, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{doc_id}.json"'})


def csv_safe(value):
    text = "" if value is None else str(value)
    stripped = text.lstrip()
    dangerous = stripped.startswith(("=", "@", "+")) or (stripped.startswith("-") and not stripped.startswith("- "))
    return "'" + text if dangerous else text


@app.get("/api/export.csv")
def export_csv(search: str = "", doc_type: str = "", status: str = ""):
    rows = storage.list_documents(search.strip(), doc_type, status)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    type_names = {"administrative": "Văn bản hành chính", "citizen_id": "Căn cước công dân", "birth_certificate": "Giấy khai sinh", "driver_license": "Giấy phép lái xe", "unknown": "Chưa xác định"}
    detail = {row["id"]: storage.get(row["id"]) for row in rows}
    rows = [row for row in rows if detail[row["id"]] is not None]
    columns = {}
    for row in rows:
        item = detail[row["id"]]
        for field in item["fields"]:
            columns.setdefault(field["name"], field["label"])
    writer.writerow(["Ngày tải lên", "Tên tệp", "Loại", "Số/ký hiệu", "Trích yếu / Họ tên", "Trạng thái", *columns.values()])
    for row in rows:
        item = detail[row["id"]]
        values = {field["name"]: field["value"] for field in item["fields"]}
        for field in item["fields"]:
            if is_date_field(field["name"]):
                try:
                    values[field["name"]] = date.fromisoformat(values[field["name"]]).strftime("%d/%m/%Y")
                except (ValueError, TypeError):
                    pass
        uploaded = datetime.fromisoformat(row["uploaded_at"].replace("Z", "+00:00")).astimezone().strftime("%d/%m/%Y %H:%M")
        writer.writerow([csv_safe(uploaded), csv_safe(item["original_name"]), csv_safe(type_names.get(row["doc_type"], row["doc_type"])),
                         csv_safe(row["number"]), csv_safe(row["summary"]), csv_safe(row["status"]),
                         *[csv_safe(values.get(name)) for name in columns]])
    return Response("\ufeff" + output.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="documents.csv"'})

