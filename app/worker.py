"""Xử lý lần lượt các giấy tờ đang chờ."""

from __future__ import annotations

from queue import Queue
import logging
from threading import Event, Thread

from app import storage
from app.ocr import LocalOcrEngine
from app.pipeline import process

logger = logging.getLogger(__name__)


class OcrWorker:
    def __init__(self):
        self.jobs: Queue[str | None] = Queue()
        self.stop_event = Event()
        self.engine = None
        self.thread = Thread(target=self._run, daemon=True)

    def start(self):
        if self.thread.is_alive():
            return
        self.jobs = Queue()
        self.stop_event.clear()
        storage.initialize()
        for doc_id in storage.pending_ids():
            self.jobs.put(doc_id)
        self.thread = Thread(target=self._run, daemon=True)
        self.thread.start()

    def submit(self, doc_id: str):
        self.jobs.put(doc_id)

    def close(self):
        self.stop_event.set()
        self.jobs.put(None)
        self.thread.join()

    def _run(self):
        while not self.stop_event.is_set():
            doc_id = self.jobs.get()
            if doc_id is None:
                break
            try:
                source = storage.read_source(doc_id)
                if source is None:
                    continue
                data, name = source
                if self.engine is None:
                    self.engine = LocalOcrEngine()
                result = process(data, name, self.engine)
                storage.save_result(doc_id, result.extraction, result.lines, result.pages)
            except Exception:
                logger.exception("OCR failed for document %s", doc_id)
                storage.set_status(doc_id, "Lỗi nhận dạng", "Không nhận dạng được tệp. Kiểm tra ảnh rõ, đúng chiều rồi tải lại.")

