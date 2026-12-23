"""Lưu giấy tờ và kết quả nhận dạng trên máy."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from uuid import uuid4

import cv2
import numpy as np

from app import qr
from app.schemas import OcrLine

_lock = RLock()


def data_dir() -> Path:
    path = Path(os.environ.get("APP_DATA_DIR", "data")).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def _db():
    connection = sqlite3.connect(data_dir() / "documents.sqlite3", timeout=20)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    from app.text import fold_text
    connection.create_function("fold_text", 1, fold_text)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize() -> None:
    with _lock, _db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY, filename TEXT NOT NULL, original_name TEXT NOT NULL DEFAULT '', media_type TEXT NOT NULL,
            uploaded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            status TEXT NOT NULL, doc_type TEXT NOT NULL DEFAULT 'unknown',
            type_confidence REAL NOT NULL DEFAULT 0, error TEXT, page_count INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS lines (
            document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            position INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(document_id, position)
        );
        CREATE TABLE IF NOT EXISTS fields (
            document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            name TEXT NOT NULL, label TEXT NOT NULL, raw TEXT, value TEXT,
            confidence REAL NOT NULL, line_indexes TEXT NOT NULL,
            PRIMARY KEY(document_id, name)
        );
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(documents)")}
        if "original_name" not in columns:
            db.execute("ALTER TABLE documents ADD COLUMN original_name TEXT NOT NULL DEFAULT ''")
        if "page_count" not in columns:
            db.execute("ALTER TABLE documents ADD COLUMN page_count INTEGER NOT NULL DEFAULT 0")


def create_document(data: bytes, media_type: str, original_name: str = "") -> str:
    doc_id = uuid4().hex
    suffix = {"image/jpeg": ".jpg", "image/png": ".png", "application/pdf": ".pdf"}[media_type]
    safe_name = Path(original_name.replace("\\", "/")).name
    safe_name = "".join(char for char in safe_name if char.isprintable() and char not in '<>:"|?*').strip()[:180]
    with _lock:
        (data_dir() / f"{doc_id}{suffix}").write_bytes(data)
        with _db() as db:
            db.execute("INSERT INTO documents(id,filename,original_name,media_type,status) VALUES(?,?,?,?, 'Đang nhận dạng')",
                       (doc_id, f"{doc_id}{suffix}", safe_name or f"Tệp{suffix}", media_type))
    return doc_id


def file_path(doc_id: str) -> Path | None:
    with _db() as db:
        row = db.execute("SELECT filename FROM documents WHERE id=?", (doc_id,)).fetchone()
    return data_dir() / row["filename"] if row else None


def read_source(doc_id: str):
    with _lock:
        path = file_path(doc_id)
        return (path.read_bytes(), path.name) if path else None


def read_page(doc_id: str, page: int):
    if len(doc_id) != 32 or any(c not in "0123456789abcdef" for c in doc_id):
        return None
    with _lock:
        path = page_path(doc_id, page)
        return path.read_bytes() if path else None


def get(doc_id: str) -> dict | None:
    with _db() as db:
        db.execute("BEGIN")
        row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not row:
            return None
        fields = db.execute("SELECT * FROM fields WHERE document_id=? ORDER BY rowid", (doc_id,)).fetchall()
        lines = db.execute("SELECT data FROM lines WHERE document_id=? ORDER BY position", (doc_id,)).fetchall()
    result = dict(row)
    result["fields"] = [{**dict(item), "line_indexes": json.loads(item["line_indexes"])} for item in fields]
    result["lines"] = [json.loads(item["data"]) for item in lines]
    return result


def list_documents(search: str = "", doc_type: str = "", status: str = "") -> list[dict]:
    sql = "SELECT d.*, (SELECT value FROM fields WHERE document_id=d.id AND name IN ('number_symbol','number') LIMIT 1) AS number, (SELECT value FROM fields WHERE document_id=d.id AND name IN ('summary','full_name') LIMIT 1) AS summary FROM documents d WHERE 1=1"
    args: list[str] = []
    if search:
        sql += " AND (fold_text(d.id) LIKE fold_text(?) OR fold_text(d.original_name) LIKE fold_text(?) OR EXISTS (SELECT 1 FROM fields f WHERE f.document_id=d.id AND (fold_text(f.value) LIKE fold_text(?) OR fold_text(f.raw) LIKE fold_text(?))))"
        args += [f"%{search}%"] * 4
    if doc_type:
        sql += " AND d.doc_type=?"
        args.append(doc_type)
    if status:
        sql += " AND d.status=?"
        args.append(status)
    sql += " ORDER BY d.uploaded_at DESC"
    with _db() as db:
        return [dict(row) for row in db.execute(sql, args)]


def save_result(doc_id: str, result, lines: list[OcrLine], pages=None) -> bool:
    with _lock, _db() as db:
        if not db.execute("SELECT 1 FROM documents WHERE id=?", (doc_id,)).fetchone():
            return False
        if pages is not None:
            save_pages(doc_id, pages)
        db.execute("UPDATE documents SET doc_type=?,type_confidence=?,page_count=COALESCE(?,page_count),status='Chờ kiểm tra',error=NULL WHERE id=?",
                   (result.doc_type.value, result.doc_type_confidence, len(pages) if pages is not None else None, doc_id))
        db.execute("DELETE FROM fields WHERE document_id=?", (doc_id,))
        db.execute("DELETE FROM lines WHERE document_id=?", (doc_id,))
        db.executemany("INSERT INTO lines VALUES(?,?,?)", [(doc_id, i, line.model_dump_json()) for i, line in enumerate(lines)])
        db.executemany("INSERT INTO fields VALUES(?,?,?,?,?,?,?)", [
            (doc_id, f.name, f.label, f.raw, f.value, f.confidence, json.dumps(f.line_indexes)) for f in result.fields])
        return True


def set_status(doc_id: str, status: str, error: str | None = None) -> None:
    with _db() as db:
        db.execute("UPDATE documents SET status=?,error=? WHERE id=?", (status, error, doc_id))


def update_fields(doc_id: str, values: dict[str, str | None]) -> bool:
    with _lock, _db() as db:
        known = {row[0] for row in db.execute("SELECT name FROM fields WHERE document_id=?", (doc_id,))}
        if not known or not set(values) <= known:
            return False
        for name, value in values.items():
            db.execute("UPDATE fields SET value=? WHERE document_id=? AND name=?", (value, doc_id, name))
        db.execute("UPDATE documents SET status='Đã kiểm tra' WHERE id=?", (doc_id,))
    return True


def reextract_type(doc_id: str, doc_type: str) -> bool:
    """Đổi loại và lưu lại trường trong một khóa."""
    from app.extract import extract
    from app.schemas import DocType

    with _lock:
        item = get(doc_id)
        if item is None:
            return False
        lines = [OcrLine.model_validate(value) for value in item["lines"]]
        result = extract(lines, DocType(doc_type))
        page = read_page(doc_id, 0) if doc_type == DocType.citizen_id else None
        image = cv2.imdecode(np.frombuffer(page, np.uint8), cv2.IMREAD_COLOR) if page else None
        if image is not None:
            qr.apply(result.fields, qr.read(image))
        return save_result(doc_id, result, lines)


def delete(doc_id: str) -> bool:
    with _lock:
        with _db() as db:
            row = db.execute("SELECT filename FROM documents WHERE id=?", (doc_id,)).fetchone()
            if not row:
                return False
            db.execute("DELETE FROM documents WHERE id=?", (doc_id,))
        (data_dir() / row["filename"]).unlink(missing_ok=True)
        for path in data_dir().glob(f"{doc_id}_page_*.png"):
            path.unlink(missing_ok=True)
    return True


def save_pages(doc_id: str, pages) -> None:
    from PIL import Image
    for index, page in enumerate(pages):
        target = data_dir() / f"{doc_id}_page_{index}.png"
        Image.fromarray(page[:, :, ::-1]).save(target, format="PNG")


def page_path(doc_id: str, page: int) -> Path | None:
    path = data_dir() / f"{doc_id}_page_{page}.png"
    return path if path.is_file() else None


def pending_ids() -> list[str]:
    with _db() as db:
        return [row[0] for row in db.execute("SELECT id FROM documents WHERE status='Đang nhận dạng' ORDER BY uploaded_at")]
