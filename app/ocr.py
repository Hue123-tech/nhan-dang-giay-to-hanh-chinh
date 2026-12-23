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
        lines = []
        for item in detected:
            polygon = np.asarray(item, dtype=np.float32)
            if polygon.ndim != 2 and isinstance(item, (list, tuple)) and item:
                polygon = np.asarray(item[0], dtype=np.float32)
            if polygon.shape != (4, 2):
                continue
            x0 = max(0, int(np.floor(polygon[:, 0].min())))
            y0 = max(0, int(np.floor(polygon[:, 1].min())))
            x1 = min(width, int(np.ceil(polygon[:, 0].max())))
            y1 = min(height, int(np.ceil(polygon[:, 1].max())))
            if x1 <= x0 or y1 <= y0:
                continue
            crop = image[y0:y1, x0:x1]
            pil = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            recognized = self._predictor.predict(pil, return_prob=True)
            if isinstance(recognized, tuple):
                text, confidence = recognized
            else:
                text, confidence = recognized, 0.0
            text = str(text).strip()
            if text:
                lines.append(OcrLine(text=text, bbox=BBox(x0=x0, y0=y0, x1=x1, y1=y1),
                                     confidence=float(confidence or 0.0), page=page))
        return sorted(lines, key=lambda line: (line.bbox.y0, line.bbox.x0))
