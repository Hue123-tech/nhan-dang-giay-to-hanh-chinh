"""OCR cục bộ bằng RapidOCR và VietOCR."""

from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import Protocol

import cv2
import numpy as np
from PIL import Image

from app.schemas import BBox, OcrLine

# Mặc định 0.5 bỏ sót dòng chữ nhạt trên nền hoa văn của căn cước thật.
BOX_THRESHOLD = 0.4
# Dưới mức này thường là hoa văn hoặc đồ vật quanh thẻ bị nhận nhầm thành chữ.
MIN_CONFIDENCE = 0.5


class OcrEngine(Protocol):
    """Giao diện OCR cho một trang ảnh."""

    def read(self, image: np.ndarray, page: int) -> list[OcrLine]: ...


def crop_line(image: np.ndarray, polygon: np.ndarray) -> np.ndarray:
    """Cắt một dòng chữ, chừa lề vì cắt quá sát làm VietOCR đọc thừa chữ ở đầu dòng.

    polygon gồm 4 góc theo thứ tự: trên trái, trên phải, dưới phải, dưới trái.
    """
    top_left, top_right, _, bottom_left = polygon
    along, down = top_right - top_left, bottom_left - top_left
    width, height = float(np.linalg.norm(along)), float(np.linalg.norm(down))
    if width < 1 or height < 1 or abs(along[1]) <= height * 0.1:
        # Dòng nằm ngang: cắt theo hình chữ nhật thẳng.
        x0, y0 = np.floor(polygon.min(axis=0)).astype(int)
        x1, y1 = np.ceil(polygon.max(axis=0)).astype(int)
        margin = max(2, round((y1 - y0) * 0.2))
        return image[max(0, y0 - margin):y1 + margin, max(0, x0 - margin):x1 + margin]
    # Dòng nghiêng: xoay thẳng riêng dòng đó để không lẫn chữ của dòng trên và dưới.
    side, edge = along / width * height * 0.15, down * 0.12
    corners = np.float32([top_left - side - edge, top_right + side - edge,
                          top_right + down + side + edge, bottom_left - side + edge])
    size = (max(1, int(width + height * 0.3)), max(1, int(height * 1.24)))
    target = np.float32([[0, 0], [size[0], 0], [size[0], size[1]], [0, size[1]]])
    matrix = cv2.getPerspectiveTransform(corners, target)
    return cv2.warpPerspective(image, matrix, size, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def text_angle(polygons: list[np.ndarray]) -> float | None:
    """Góc nghiêng chung của các dòng chữ, từ -90 đến 90 độ. Dòng dài có trọng số lớn hơn."""
    total = 0j
    for top_left, top_right, _, bottom_left in polygons:
        across, down = top_right - top_left, bottom_left - top_left
        side = max(across, down, key=np.linalg.norm)
        if np.linalg.norm(side) < 3 * min(np.linalg.norm(across), np.linalg.norm(down)):
            continue  # Ô gần vuông không cho biết hướng.
        # Nhân đôi góc để dòng xuôi và dòng ngược được tính như nhau.
        total += (complex(side[0], side[1])) ** 2
    return float(np.degrees(np.angle(total)) / 2) if total else None


def rotate(image: np.ndarray, angle: float) -> np.ndarray:
    """Xoay và nới khung để không mất góc ảnh."""
    height, width = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    cos, sin = abs(matrix[0, 0]), abs(matrix[0, 1])
    size = (round(width * cos + height * sin), round(width * sin + height * cos))
    matrix[:, 2] += (size[0] / 2 - width / 2, size[1] / 2 - height / 2)
    return cv2.warpAffine(image, matrix, size, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT,
                          borderValue=(255, 255, 255))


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

    def _detect(self, image: np.ndarray) -> list[np.ndarray]:
        detected, _ = self._rapid(image, use_det=True, use_cls=False, use_rec=False,
                                  box_thresh=BOX_THRESHOLD)
        polygons = [np.asarray(item, dtype=np.float32) for item in detected or []]
        return [polygon for polygon in polygons if polygon.shape == (4, 2)]

    def upright(self, image: np.ndarray) -> np.ndarray:
        """Xoay ảnh chụp nghiêng, nằm ngang hoặc ngược theo hướng của các dòng chữ."""
        self._load()
        polygons = self._detect(image)
        angle = text_angle(polygons)
        if angle is None:
            return image
        if abs(angle) > 1.5:
            image = rotate(image, angle)
            polygons = self._detect(image)
        longest = sorted(polygons, key=lambda item: -np.linalg.norm(item[1] - item[0]))[:4]
        if not longest:
            return image
        crops = [crop_line(image, polygon) for polygon in longest]
        crops += [cv2.rotate(crop, cv2.ROTATE_180) for crop in crops]
        _, scores = self._predictor.predict_batch(
            [Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)) for crop in crops], return_prob=True)
        half = len(longest)
        if sum(scores[half:]) > sum(scores[:half]) + 0.05 * half:
            image = cv2.rotate(image, cv2.ROTATE_180)
        return image

    def read(self, image: np.ndarray, page: int) -> list[OcrLine]:
        """Phát hiện và nhận dạng các dòng theo thứ tự đọc."""
        self._load()
        height, width = image.shape[:2]
        boxes = []
        crops = []
        for polygon in self._detect(image):
            x0, y0 = np.maximum(np.floor(polygon.min(axis=0)), 0).astype(int)
            x1, y1 = np.minimum(np.ceil(polygon.max(axis=0)), (width, height)).astype(int)
            if x1 <= x0 or y1 <= y0:
                continue
            boxes.append(BBox(x0=int(x0), y0=int(y0), x1=int(x1), y1=int(y1)))
            crops.append(Image.fromarray(cv2.cvtColor(crop_line(image, polygon), cv2.COLOR_BGR2RGB)))
        if not crops:
            return []
        # Nhận dạng theo lô nhanh hơn từng dòng một.
        texts, scores = self._predictor.predict_batch(crops, return_prob=True)
        lines = [
            OcrLine(text=text.strip(), bbox=box, confidence=float(score), page=page)
            for text, box, score in zip(texts, boxes, scores)
            if text.strip() and score >= MIN_CONFIDENCE
        ]
        return sorted(lines, key=lambda line: (line.bbox.y0, line.bbox.x0))
