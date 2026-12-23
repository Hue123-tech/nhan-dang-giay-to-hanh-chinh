"""Khớp ảnh chụp với khuôn thẻ Việt Nam.

Căn cước gắn chip và giấy phép lái xe có kích thước 85,6 x 54 mm, chữ in sẵn luôn ở cùng một chỗ.
Các dòng chữ in sẵn được dùng làm mốc để tính phép biến đổi từ ảnh chụp về khuôn, từ đó cắt riêng
tấm thẻ, nắn thẳng, bỏ chữ ngoài thẻ và biết mỗi thông tin nằm ở đâu.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from app.schemas import BBox, DocType, OcrLine
from app.text import find_label

WIDTH, HEIGHT = 1600, 1009
MARGIN = 24
MIN_ANCHORS = 5
MAX_ERROR = 28.0


@dataclass(frozen=True)
class Anchor:
    """Dòng in sẵn trên thẻ: vị trí giữa mép trái và (nếu cả dòng cố định) mép phải."""

    text: str
    left: tuple[float, float]
    right: tuple[float, float] | None = None


MOTTO = "Cộng hòa xã hội chủ nghĩa Việt Nam"
ANCHORS = {
    DocType.citizen_id: (
        Anchor(MOTTO, (480, 78), (1251, 78)),
        Anchor("Socialist Republic of Viet Nam", (592, 168), (1134, 168)),
        Anchor("Independence Freedom Happiness", (599, 202), (1124, 202)),
        Anchor("Căn cước công dân", (476, 281), (1246, 281)),
        Anchor("Citizen Identity Card", (473, 369)),
        Anchor("Số", (473, 459)),
        Anchor("Họ và tên", (476, 531)),
        Anchor("Ngày sinh", (470, 651)),
        Anchor("Giới tính", (470, 717)),
        Anchor("Quê quán", (468, 790)),
        Anchor("Nơi thường trú", (466, 893)),
        Anchor("Có giá trị đến", (38, 916)),
        Anchor("Date of expiry", (36, 952)),
    ),
    DocType.driver_license: (
        Anchor(MOTTO, (525, 59), (1500, 59)),
        Anchor("Độc lập Tự do Hạnh phúc", (681, 121), (1339, 121)),
        Anchor("Giấy phép lái xe Driver's license", (479, 195), (1541, 195)),
        Anchor("Số", (829, 283)),
        Anchor("Họ tên", (505, 362)),
        Anchor("Ngày sinh", (500, 435)),
        Anchor("Quốc tịch", (503, 505)),
        Anchor("Nơi cư trú", (503, 580)),
        Anchor("Hạng", (50, 855)),
        Anchor("Có giá trị đến", (48, 945)),
    ),
}
# Vùng chứa giá trị trên khuôn (x0, y0, x1, y1), dùng khi nhãn bị đọc hỏng.
REGIONS = {
    DocType.citizen_id: {
        "full_name": (440, 555, 1400, 625),
        "place_of_origin": (440, 805, 1500, 870),
        "place_of_residence": (440, 930, 1560, 1000),
    },
    DocType.driver_license: {
        "full_name": (860, 325, 1590, 392),
        "place_of_residence": (540, 600, 1590, 655),
    },
}


def _matches(lines: list[OcrLine], kind: DocType) -> tuple[np.ndarray, np.ndarray]:
    source, target = [], []
    for anchor in ANCHORS[kind]:
        for line in lines:
            found = find_label(line.text, anchor.text)
            if not found or found[0] != 0:
                continue
            middle = (line.bbox.y0 + line.bbox.y1) / 2
            source.append((line.bbox.x0, middle))
            target.append(anchor.left)
            if anchor.right and found[1] >= len(line.text.rstrip()) - 1:
                source.append((line.bbox.x1, middle))
                target.append(anchor.right)
            break
    return np.float32(source).reshape(-1, 2), np.float32(target).reshape(-1, 2)


def locate(lines: list[OcrLine], kind: DocType) -> np.ndarray | None:
    """Ma trận 2x3 đưa tọa độ ảnh về khuôn thẻ. Không đủ mốc khớp thì trả None."""
    if kind not in ANCHORS or len({line.page for line in lines}) != 1:
        return None
    source, target = _matches(lines, kind)
    if len(source) < MIN_ANCHORS:
        return None
    matrix, inliers = cv2.estimateAffine2D(source, target, method=cv2.RANSAC, ransacReprojThreshold=MAX_ERROR)
    if matrix is None or int(inliers.sum()) < max(MIN_ANCHORS, len(source) * 0.6):
        return None
    scale_x, scale_y = np.linalg.norm(matrix[:, 0]), np.linalg.norm(matrix[:, 1])
    if np.linalg.det(matrix[:, :2]) <= 0 or not 0.85 < scale_x / scale_y < 1.18:
        return None
    return matrix


def straight_size(width: float, height: float, angle: float) -> tuple[float, float]:
    """Kích thước thật của dòng chữ nghiêng, tính từ khung chữ nhật thẳng bao quanh nó."""
    sin, cos = np.sin(angle), np.cos(angle)
    turn = cos * cos - sin * sin
    if turn < 0.5:
        return width, height
    real_height = (height * cos - width * sin) / turn
    return (width * cos - height * sin) / turn, max(real_height, height * 0.4)


def align(image: np.ndarray, lines: list[OcrLine], kind: DocType) -> tuple[np.ndarray, list[OcrLine]] | None:
    """Cắt và nắn tấm thẻ, đổi vị trí các dòng chữ theo ảnh mới."""
    matrix = locate(lines, kind)
    if matrix is None:
        return None
    # Giữ độ phân giải gần bằng ảnh gốc.
    zoom = float(np.clip(1 / np.linalg.norm(matrix[:, 0]), 1.0, 1.35))
    matrix = matrix * zoom
    matrix[:, 2] += MARGIN
    size = (round(WIDTH * zoom) + 2 * MARGIN, round(HEIGHT * zoom) + 2 * MARGIN)
    scale = np.linalg.norm(matrix[:, 0]), np.linalg.norm(matrix[:, 1])
    angle = abs(np.arctan2(matrix[1, 0], matrix[0, 0]))
    moved = []
    for line in lines:
        box = line.bbox
        x, y = matrix @ ((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2, 1)
        if not (0 <= x <= size[0] and 0 <= y <= size[1]):
            continue
        width, height = straight_size(box.x1 - box.x0, box.y1 - box.y0, angle)
        half_width, half_height = width * scale[0] / 2, height * scale[1] / 2
        moved.append(line.model_copy(update={"bbox": BBox(
            x0=float(max(0, x - half_width)), y0=float(max(0, y - half_height)),
            x1=float(min(size[0], x + half_width)), y1=float(min(size[1], y + half_height)))}))
    card = cv2.warpAffine(image, matrix, size, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    moved.sort(key=lambda line: (line.page, line.bbox.y0, line.bbox.x0))
    return card, moved


def below_address(lines: list[OcrLine]) -> set[int]:
    """Các dòng nằm dưới phần địa chỉ của giấy phép lái xe (ngày cấp, người ký)."""
    matrix = locate(lines, DocType.driver_license)
    if matrix is None:
        return set()
    points = [matrix @ (line.bbox.x0, (line.bbox.y0 + line.bbox.y1) / 2, 1) for line in lines]
    return {index for index, (x, y) in enumerate(points) if x > 600 and y > 685}


def value_in_region(lines: list[OcrLine], kind: DocType, name: str) -> tuple[str, list[int]] | None:
    """Chữ nằm đúng vùng của một trường trên khuôn."""
    region = REGIONS.get(kind, {}).get(name)
    matrix = locate(lines, kind) if region else None
    if matrix is None:
        return None
    found = []
    for index, line in enumerate(lines):
        box = line.bbox
        x, y = matrix @ (box.x0, (box.y0 + box.y1) / 2, 1)
        if region[0] <= x <= region[2] and region[1] <= y <= region[3]:
            found.append((x, index))
    if not found:
        return None
    indexes = [index for _, index in sorted(found)]
    return " ".join(lines[index].text for index in indexes), indexes
