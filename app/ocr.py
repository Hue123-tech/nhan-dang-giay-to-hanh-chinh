"""OCR cục bộ bằng RapidOCR và VietOCR."""

from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import Protocol

import cv2
import numpy as np
from PIL import Image

from app.schemas import BBox, OcrLine


class OcrEngine(Protocol):
    """Giao diện OCR cho một trang ảnh."""

    def read(self, image: np.ndarray, page: int) -> list[OcrLine]: ...


class LocalOcrEngine:
    """Nhận dạng dòng tiếng Việt hoàn toàn trên máy."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._rapid = None
        self._predictor = None

    def _load(self) -> None:
        if self._rapid is not None and self._predictor is not None:
            return
        with self._lock:
            if self._rapid is not None and self._predictor is not None:
                return
            root = Path(__file__).resolve().parent.parent
            config_path = root / "models" / "vgg_transformer.yml"
            weights_path = root / "models" / "vgg_transformer.pth"
            if not config_path.is_file() or not weights_path.is_file():
                raise RuntimeError("Thiếu mô hình OCR; chạy scripts/download_models.py để tải mô hình.")
            from rapidocr_onnxruntime import RapidOCR
            from vietocr.tool.config import Cfg
            from vietocr.tool.predictor import Predictor

            config = Cfg.load_config_from_file(str(config_path))
            config["weights"] = str(weights_path)
            config["device"] = "cpu"
            config["cnn"]["pretrained"] = False
            self._rapid = RapidOCR()
            self._predictor = Predictor(config)

    def read(self, image: np.ndarray, page: int) -> list[OcrLine]:
        """Phát hiện và nhận dạng các dòng theo thứ tự đọc."""
        self._load()
        detected, _ = self._rapid(image, use_det=True, use_cls=False, use_rec=False)
        if not detected:
            return []
        height, width = image.shape[:2]
        boxes = []
        crops = []
        for item in detected:
            polygon = np.asarray(item, dtype=np.float32)
            if polygon.shape != (4, 2):
                continue
            x0, y0 = np.maximum(np.floor(polygon.min(axis=0)), 0).astype(int)
            x1, y1 = np.minimum(np.ceil(polygon.max(axis=0)), (width, height)).astype(int)
            if x1 <= x0 or y1 <= y0:
                continue
            boxes.append(BBox(x0=int(x0), y0=int(y0), x1=int(x1), y1=int(y1)))
            # Nới vùng cắt một chút: cắt quá sát làm VietOCR đọc thừa chữ ở đầu dòng.
            margin = max(2, round((y1 - y0) * 0.2))
            crop = image[max(0, y0 - margin):y1 + margin, max(0, x0 - margin):x1 + margin]
            crops.append(Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)))
        if not crops:
            return []
        # Nhận dạng theo lô nhanh hơn từng dòng một.
        texts, scores = self._predictor.predict_batch(crops, return_prob=True)
        lines = [
            OcrLine(text=text.strip(), bbox=box, confidence=float(score), page=page)
            for text, box, score in zip(texts, boxes, scores)
            if text.strip()
        ]
        return sorted(lines, key=lambda line: (line.bbox.y0, line.bbox.x0))
