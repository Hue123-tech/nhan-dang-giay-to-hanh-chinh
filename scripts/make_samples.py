"""Tạo ảnh giấy tờ giả phục vụ kiểm thử OCR."""

from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "samples"
FONT = Path("C:/Windows/Fonts/arial.ttf")
BOLD = Path("C:/Windows/Fonts/arialbd.ttf")

PEOPLE = ["Nguyễn An Bình", "Trần Minh Khoa", "Lê Gia Hân", "Phạm Thu Hà", "Đỗ Quốc Bảo"]
ADMIN = "ỦY BAN NHÂN DÂN HƯ CẤU"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Nạp font Windows có hỗ trợ tiếng Việt."""
    return ImageFont.truetype(str(BOLD if bold else FONT), size)


def make_lines(kind: str, index: int) -> tuple[dict[str, str], list[str]]:
    """Tạo trường và các dòng in tương ứng."""
    name = PEOPLE[index]
    number = f"000000000{index + 1:03d}"
    birth = f"0{index + 1}/0{index + 2}/200{index + 1}"
    if kind == "administrative":
        title = "QUYẾT ĐỊNH" if index % 2 else "CÔNG VĂN"
        fields = {"issuing_body": ADMIN, "number_symbol": f"{index + 1:02d}/UBND-HC",
                  "place": "Hà Nội", "issue_date": "2024-02-03", "document_type": title.lower(),
                  "summary": "Về việc thử nghiệm dữ liệu hư cấu", "recipients": "Phòng thử nghiệm",
                  "signer": name, "signer_title": "CHỦ TỊCH"}
        lines = [ADMIN, "Số/ký hiệu: " + fields["number_symbol"], "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
                 "Hà Nội, ngày 3 tháng 2 năm 2024", title, "V/v: " + fields["summary"], "Nơi nhận:",
                 "- Phòng thử nghiệm", "CHỦ TỊCH", name]
    elif kind == "citizen_id":
        fields = {"number": number, "full_name": name, "date_of_birth": "2001-02-03", "sex": "Nam",
                  "nationality": "Việt Nam", "place_of_origin": "Đà Nẵng",
                  "place_of_residence": "Hà Nội", "valid_until": "2031-02-03"}
        lines = ["CĂN CƯỚC CÔNG DÂN", "Số / No.: " + number, "Họ và tên / Full name: " + name,
                 "Ngày sinh / Date of birth: 03/02/2001", "Giới tính / Sex: Nam",
                 "Quốc tịch / Nationality: Việt Nam", "Quê quán / Place of origin: Đà Nẵng",
                 "Nơi thường trú / Place of residence: Hà Nội", "Có giá trị đến / Date of expiry: 03/02/2031"]
    else:
        fields = {"number": f"KS-{index + 1:03d}", "full_name": name, "date_of_birth": "2001-02-03",
                  "sex": "Nam", "place_of_birth": "Hải Phòng", "ethnicity": "Kinh",
                  "nationality": "Việt Nam", "father_full_name": "Trần Văn Hư Cấu",
                  "mother_full_name": "Lê Thị Hư Cấu", "registration_date": "2001-02-10"}
        lines = ["GIẤY KHAI SINH", "Số: " + fields["number"], "Họ và tên: " + name,
                 "Ngày sinh: 03/02/2001", "Giới tính: Nam", "Nơi sinh: Hải Phòng", "Dân tộc: Kinh",
                 "Quốc tịch: Việt Nam", "Họ tên cha: Trần Văn Hư Cấu", "Họ tên mẹ: Lê Thị Hư Cấu",
                 "Ngày đăng ký: 10/02/2001"]
    return fields, lines


def render(lines: list[str], rng: random.Random, variant: int) -> Image.Image:
    """Vẽ một trang giấy và áp dụng nhiễu nhẹ."""
    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    if lines[0] == ADMIN:
        positions = [(100, 110), (100, 165), (650, 110), (650, 165), (390, 260), (310, 325),
                     (100, 640), (100, 695), (790, 900), (790, 1060)]
        for index, (text, position) in enumerate(zip(lines, positions)):
            heading = index in (0, 2, 4, 8)
            draw.text(position, text, fill=(20, 20, 20), font=font(28 if heading else 25, heading))
    else:
        y = 115
        for index, text in enumerate(lines):
            is_heading = index == 0
            draw.text((105, y), text, fill=(20, 20, 20), font=font(31 if is_heading else 26, is_heading))
            y += 64 if is_heading else 58
    draw.text((970, 1660), "MẪU", fill=(170, 30, 30), font=font(54, True))
    angle = rng.uniform(-1.1, 1.1)
    image = image.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor="white")
    if variant % 3 == 1:
        array = np.asarray(image).astype(np.int16)
        noise = np.random.default_rng(20_000 + variant).normal(0, 3, array.shape[:2])[:, :, None]
        image = Image.fromarray(np.uint8(np.clip(array + noise, 0, 255)))
    elif variant % 3 == 2:
        image = image.filter(ImageFilter.GaussianBlur(radius=0.45))
    return image


def main() -> None:
    """Ghi 15 ảnh PNG và ground truth JSON."""
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20241223)
    documents = []
    for kind in ("administrative", "citizen_id", "birth_certificate"):
        for index in range(5):
            fields, lines = make_lines(kind, index)
            filename = f"{kind}_{index + 1:02d}.png"
            render(lines, rng, index).save(OUT / filename, format="PNG")
            documents.append({"file": filename, "type": kind, "fields": fields, "line_texts": lines})
    (OUT / "ground_truth.json").write_text(json.dumps(documents, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
