"""Generate fictional scanned-paper samples for OCR development."""

from __future__ import annotations

import io
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "samples"
REGULAR = Path("C:/Windows/Fonts/times.ttf")
BOLD = Path("C:/Windows/Fonts/timesbd.ttf")
ITALIC = Path("C:/Windows/Fonts/timesi.ttf")

PEOPLE = [
    "Nguyễn Mai Anh", "Trần Quốc Bảo", "Lê Minh Châu",
    "Phạm Gia Huy", "Đỗ Thảo Linh", "Vũ Đức Thành",
]
PLACES = ["An Bình", "Minh Hải", "Tân Lộc", "Hòa Phúc", "Bình Minh", "Đông Phú"]
ADMIN_DOCS = [
    ("letter", "công văn", "CÔNG VĂN", "V/v phối hợp rà soát hồ sơ học sinh"),
    ("letter", "công văn", "CÔNG VĂN", "V/v tổ chức tập huấn nghiệp vụ văn thư"),
    ("letter", "công văn", "CÔNG VĂN", "V/v cung cấp số liệu phổ cập giáo dục"),
    ("decision", "quyết định", "QUYẾT ĐỊNH", "Về việc thành lập Hội đồng kiểm kê thiết bị trường học"),
    ("decision", "quyết định", "QUYẾT ĐỊNH", "Về việc công nhận kết quả bồi dưỡng giáo viên"),
    ("notice", "thông báo", "THÔNG BÁO", "Về lịch tiếp nhận hồ sơ tuyển sinh năm học mới"),
]


def font(size: int, face: str = "regular") -> ImageFont.FreeTypeFont:
    path = {"regular": REGULAR, "bold": BOLD, "italic": ITALIC}[face]
    return ImageFont.truetype(str(path), size)


def centered(draw: ImageDraw.ImageDraw, text: str, y: int, x: int, size: int,
             face: str = "regular", width: int | None = None, spacing: int = 5) -> int:
    f = font(size, face)
    if width is None:
        draw.text((x - draw.textlength(text, font=f) / 2, y), text, font=f, fill=(28, 27, 25))
        return y + size + spacing
    words, rows, row = text.split(), [], ""
    for word in words:
        trial = f"{row} {word}".strip()
        if row and draw.textlength(trial, font=f) > width:
            rows.append(row)
            row = word
        else:
            row = trial
    if row:
        rows.append(row)
    for item in rows:
        draw.text((x - draw.textlength(item, font=f) / 2, y), item, font=f, fill=(28, 27, 25))
        y += size + spacing
    return y


def wrapped(draw: ImageDraw.ImageDraw, text: str, xy: tuple[int, int], width: int,
            size: int = 25, face: str = "regular", spacing: int = 8) -> int:
    f, x, y = font(size, face), *xy
    words, row = text.split(), ""
    for word in words:
        trial = f"{row} {word}".strip()
        if row and draw.textlength(trial, font=f) > width:
            draw.text((x, y), row, font=f, fill=(30, 29, 27))
            y += size + spacing
            row = word
        else:
            row = trial
    if row:
        draw.text((x, y), row, font=f, fill=(30, 29, 27))
        y += size + spacing
    return y


def administrative(index: int) -> tuple[dict[str, str], list[str]]:
    kind, document_type, title, summary = ADMIN_DOCS[index]
    place, person = PLACES[index], PEOPLE[index]
    day, month = 5 + index, 3 + index % 5
    authority = f"SỞ GIÁO DỤC VÀ ĐÀO TẠO TỈNH {place.upper()}"
    number = f"{125 + index}/SGDĐT-{['VP', 'TCCB', 'GDTrH'][index % 3]}"
    signer_title = "KT. GIÁM ĐỐC PHÓ GIÁM ĐỐC" if index % 2 else "GIÁM ĐỐC"
    recipients = ["Như trên", "Lưu: VT, VP"]
    fields = {
        "issuing_body": authority, "number_symbol": number, "place": place,
        "issue_date": f"2024-{month:02d}-{day:02d}", "document_type": document_type,
        "summary": summary.removeprefix("V/v "),
        "recipients": "; ".join(recipients), "signer": person,
        "signer_title": signer_title,
    }
    lines = [authority, number, *( [] if kind == "letter" else [title] ), summary,
             "- Như trên;", "- Lưu: VT, VP.", signer_title, person]
    return fields, lines


def draw_administrative(index: int) -> tuple[Image.Image, dict[str, str], list[str]]:
    fields, lines = administrative(index)
    kind, _, title, summary = ADMIN_DOCS[index]
    image = Image.new("RGB", (1240, 1754), (250, 249, 246))
    d = ImageDraw.Draw(image)
    authority = fields["issuing_body"]
    centered(d, "ỦY BAN NHÂN DÂN TỈNH", 75, 350, 23)
    y = centered(d, authority, 108, 350, 22, "bold", 410)
    d.line((220, y + 7, 480, y + 7), fill=(50, 49, 47), width=1)
    d.text((220, y + 20), f"Số: {fields['number_symbol']}", font=font(22), fill=(28, 27, 25))
    if kind == "letter":
        summary_end = centered(d, summary, y + 55, 350, 20, width=270, spacing=3)
    else:
        summary_end = 0
    centered(d, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", 77, 860, 21, "bold", 540)
    centered(d, "Độc lập - Tự do - Hạnh phúc", 116, 860, 23, "bold")
    d.line((700, 151, 1020, 151), fill=(50, 49, 47), width=1)
    centered(d, f"{PLACES[index]}, ngày {5 + index} tháng {3 + index % 5} năm 2024", 169, 860, 21, "italic", 430)

    if kind == "letter":
        body_y = max(y + 92, summary_end + 20, 258)
        wrapped(d, "Kính gửi: Phòng Giáo dục và Đào tạo các huyện; các trường trực thuộc Sở", (125, body_y), 990, 25)
        paragraphs = [
            f"Thực hiện Quyết định số {42 + index}/QĐ-UBND ngày 12 tháng 2 năm 2024 của Ủy ban nhân dân tỉnh {PLACES[index]}, Sở Giáo dục và Đào tạo đề nghị các đơn vị phối hợp rà soát thông tin và gửi báo cáo đúng thời hạn.",
            "Nội dung tổng hợp cần ghi rõ số lượng hồ sơ, tình hình cập nhật dữ liệu và những khó khăn phát sinh tại cơ sở. Đề nghị thủ trưởng đơn vị phân công cán bộ đầu mối, kiểm tra tính chính xác trước khi gửi về Văn phòng Sở.",
            f"Báo cáo gửi trước ngày {18 + index} tháng {4 + index % 3} năm 2024. Trong quá trình thực hiện, nếu cần trao đổi, liên hệ Phòng Chuyên môn qua số máy 0210 382 14{index + 10}.",
        ]
        body_y += 52
        for p in paragraphs:
            body_y = wrapped(d, p, (125, body_y), 990, 24, spacing=10) + 15
    else:
        centered(d, title, 260, 620, 32, "bold")
        sy = centered(d, summary, 308, 620, 25, "bold", 910)
        d.line((380, sy + 3, 860, sy + 3), fill=(55, 54, 52), width=1)
        centered(d, authority, sy + 22, 620, 21, "bold", 950)
        body_y = sy + 70
        clauses = [
            "Căn cứ kế hoạch năm học, Sở Giáo dục và Đào tạo thông báo lịch tiếp nhận hồ sơ như sau:",
            "1. Thời gian: từ ngày 01 tháng 7 năm 2024 đến hết ngày 15 tháng 7 năm 2024, trong giờ hành chính.",
            "2. Địa điểm: bộ phận tiếp nhận hồ sơ tại các trường trung học phổ thông trên địa bàn tỉnh.",
            "3. Hồ sơ thực hiện theo Quyết định số 21/QĐ-UBND ngày 10 tháng 1 năm 2024. Đề nghị các đơn vị thông báo để phụ huynh và học sinh biết.",
        ] if kind == "notice" else [
            f"Căn cứ Luật Tổ chức chính quyền địa phương ngày 19 tháng 6 năm 2015;",
            f"Căn cứ Quyết định số 18/2022/QĐ-UBND ngày 14 tháng 9 năm 2022 của Ủy ban nhân dân tỉnh {PLACES[index]} quy định chức năng, nhiệm vụ của Sở;",
            f"Căn cứ tình hình thực tế và đề nghị của Trưởng phòng Tổ chức cán bộ tại Tờ trình số {31 + index}/TTr-TCCB ngày 20 tháng 2 năm 2024;",
            "Theo đề nghị của Chánh Văn phòng Sở Giáo dục và Đào tạo.",
        ]
        for clause in clauses:
            body_y = wrapped(d, clause, (155, body_y), 930, 23, spacing=8) + 8
        if kind == "decision":
            d.text((155, body_y + 5), "QUYẾT ĐỊNH:", font=font(24, "bold"), fill=(25, 25, 24))
            body_y += 48
            body_y = wrapped(d, f"Điều 1. {summary.removeprefix('Về việc ')}. Các đơn vị liên quan có trách nhiệm phối hợp triển khai, bảo đảm đúng quy định và tiến độ được giao.", (155, body_y), 930, 23, spacing=8)
            body_y = wrapped(d, "Điều 2. Quyết định này có hiệu lực kể từ ngày ký. Chánh Văn phòng Sở, Trưởng các phòng chuyên môn và thủ trưởng đơn vị chịu trách nhiệm thi hành Quyết định này.", (155, body_y + 13), 930, 23, spacing=8)
            body_y = wrapped(d, f"Điều 3. Trong quá trình thực hiện, các đơn vị báo cáo kết quả về Sở trước ngày 30 tháng 6 năm 2024 để tổng hợp.", (155, body_y + 13), 930, 23, spacing=8)

    row = max(body_y + 62, 1340)
    d.text((135, row), "Nơi nhận:", font=font(21, "bold"), fill=(25, 25, 24))
    d.text((135, row + 34), "- Như trên;", font=font(20), fill=(25, 25, 24))
    d.text((135, row + 65), "- Lưu: VT, VP.", font=font(20), fill=(25, 25, 24))
    title_rows = ["KT. GIÁM ĐỐC", "PHÓ GIÁM ĐỐC"] if index % 2 else ["GIÁM ĐỐC"]
    for offset, value in enumerate(title_rows):
        centered(d, value, row + offset * 30, 895, 22, "bold")
    centered(d, fields["signer"], row + 145, 895, 23, "bold")
    return image, fields, lines


def draw_id(index: int) -> tuple[Image.Image, dict[str, str], list[str]]:
    w, h = 1200, 760
    image = Image.new("RGB", (w, h), (250, 249, 246))
    d = ImageDraw.Draw(image)
    name, place = PEOPLE[index], PLACES[index]
    number = f"000{124500000 + index:08d}"
    birth = f"200{index + 1}-{index % 9 + 1:02d}-{index % 20 + 1:02d}"
    expiry = f"203{index + 1}-{index % 9 + 1:02d}-{index % 20 + 1:02d}"
    sex = "Nam" if index % 2 else "Nữ"
    origin, residence = f"Xã Bình An, tỉnh {place}", f"Phường Minh Tâm, tỉnh {place}"
    fields = {"number": number, "full_name": name, "date_of_birth": birth, "sex": sex,
              "nationality": "Việt Nam", "place_of_origin": origin,
              "place_of_residence": residence, "valid_until": expiry}
    centered(d, "CĂN CƯỚC CÔNG DÂN", 42, 600, 30, "bold")
    centered(d, "CITIZEN IDENTITY CARD", 82, 600, 19)
    d.rounded_rectangle((62, 165, 265, 440), radius=1, outline=(145, 145, 142), width=2, fill=(226, 226, 222))
    d.text((115, 290), "ẢNH", font=font(24), fill=(125, 125, 120))
    rows = [
        ("Số / No.", number, 159),
        ("Họ và tên / Full name", name, 224),
        ("Ngày sinh / Date of birth", f"{birth[8:10]}/{birth[5:7]}/{birth[:4]}", 294),
    ]
    for label, value, y in rows:
        d.text((310, y), label, font=font(19, "italic"), fill=(70, 69, 66))
        d.text((310, y + 26), value, font=font(25, "bold" if label.startswith("Họ") else "regular"), fill=(25, 25, 24))
    d.text((310, 382), f"Giới tính / Sex: {sex}     Quốc tịch / Nationality: Việt Nam", font=font(21), fill=(25, 25, 24))
    d.text((310, 448), "Quê quán / Place of origin", font=font(19, "italic"), fill=(70, 69, 66))
    wrapped(d, origin, (310, 475), 770, 22, "bold", 5)
    d.text((310, 550), "Nơi thường trú / Place of residence", font=font(19, "italic"), fill=(70, 69, 66))
    wrapped(d, residence, (310, 577), 770, 22, "bold", 5)
    d.text((310, 657), f"Có giá trị đến / Date of expiry: {expiry[8:10]}/{expiry[5:7]}/{expiry[:4]}", font=font(20), fill=(25, 25, 24))
    lines = ["CĂN CƯỚC CÔNG DÂN", f"Số / No.: {number}", f"Họ và tên / Full name: {name}",
             f"Ngày sinh / Date of birth: {birth[8:10]}/{birth[5:7]}/{birth[:4]}",
             f"Giới tính / Sex: {sex}     Quốc tịch / Nationality: Việt Nam",
             f"Quê quán / Place of origin: {origin}", f"Nơi thường trú / Place of residence: {residence}",
             f"Có giá trị đến / Date of expiry: {expiry[8:10]}/{expiry[5:7]}/{expiry[:4]}"]
    return image, fields, lines


def draw_birth(index: int) -> tuple[Image.Image, dict[str, str], list[str]]:
    image = Image.new("RGB", (1240, 1754), (250, 249, 246))
    d = ImageDraw.Draw(image)
    name, place = PEOPLE[index], PLACES[index]
    birth = f"202{index}-{index % 9 + 1:02d}-{index % 20 + 1:02d}"
    registration = f"202{index}-{index % 9 + 1:02d}-{min(index % 20 + 8, 28):02d}"
    sex = "Nam" if index % 2 else "Nữ"
    mother, father = f"Lê Thị {['Hồng', 'Mai', 'Thu', 'Ngọc', 'Lan', 'Hạnh'][index]}", f"Nguyễn Văn {['Bình', 'Hải', 'Minh', 'Long', 'Tuấn', 'Phúc'][index]}"
    fields = {"number": f"KS-{241 + index:03d}/202{index}", "full_name": name,
              "date_of_birth": birth, "sex": sex, "place_of_birth": f"Bệnh viện {place}",
              "ethnicity": "Kinh", "nationality": "Việt Nam", "father_full_name": father,
              "mother_full_name": mother, "registration_date": registration}
    centered(d, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", 72, 620, 24, "bold")
    centered(d, "Độc lập - Tự do - Hạnh phúc", 111, 620, 23, "bold")
    d.line((390, 148, 850, 148), fill=(45, 44, 42), width=1)
    centered(d, "GIẤY KHAI SINH", 185, 620, 34, "bold")
    d.text((150, 255), f"Số: {fields['number']}", font=font(21), fill=(25, 25, 24))

    def field(label: str, value: str, y: int, bold: bool = True) -> int:
        d.text((150, y), label, font=font(21), fill=(60, 59, 56))
        d.text((150, y + 31), value, font=font(26 if bold else 23, "bold" if bold else "regular"), fill=(25, 25, 24))
        return y + 91

    y = field("Họ và tên:", name, 310)
    d.text((150, y), "Ngày, tháng, năm sinh:", font=font(21), fill=(60, 59, 56))
    d.text((150, y + 31), f"{birth[8:10]} tháng {int(birth[5:7])} năm {birth[:4]}", font=font(25, "bold"), fill=(25, 25, 24))
    d.text((700, y), "Giới tính:", font=font(21), fill=(60, 59, 56))
    d.text((700, y + 31), sex, font=font(25, "bold"), fill=(25, 25, 24))
    y += 105
    y = field("Nơi sinh:", fields["place_of_birth"], y)
    d.text((150, y), "Dân tộc:", font=font(21), fill=(60, 59, 56))
    d.text((150, y + 31), "Kinh", font=font(25, "bold"), fill=(25, 25, 24))
    d.text((700, y), "Quốc tịch:", font=font(21), fill=(60, 59, 56))
    d.text((700, y + 31), "Việt Nam", font=font(25, "bold"), fill=(25, 25, 24))
    y = field("Họ tên người mẹ:", mother, y + 100)
    y = field("Họ tên người cha:", father, y)
    y = field("Nơi đăng ký khai sinh:", f"Ủy ban nhân dân phường An Phú, tỉnh {place}", y)
    d.text((150, y), "Ngày đăng ký:", font=font(21), fill=(60, 59, 56))
    d.text((150, y + 31), f"{registration[8:10]} tháng {int(registration[5:7])} năm {registration[:4]}", font=font(25, "bold"), fill=(25, 25, 24))
    centered(d, "NGƯỜI KÝ GIẤY KHAI SINH", 1430, 900, 20, "bold")
    centered(d, "PHÓ CHỦ TỊCH", 1465, 900, 20, "bold")
    centered(d, f"Trần Minh {['Hòa', 'Tâm', 'Phúc', 'An', 'Khang', 'Hải'][index]}", 1575, 900, 22, "bold")
    lines = ["GIẤY KHAI SINH", f"Số: {fields['number']}", f"Họ và tên: {name}",
             f"Ngày sinh: {birth[8:10]}/{birth[5:7]}/{birth[:4]}", f"Giới tính: {sex}",
             f"Nơi sinh: {fields['place_of_birth']}", "Dân tộc: Kinh", "Quốc tịch: Việt Nam",
             f"Họ tên mẹ: {mother}", f"Họ tên cha: {father}", f"Ngày đăng ký: {registration[8:10]}/{registration[5:7]}/{registration[:4]}"]
    return image, fields, lines


def scan(image: Image.Image, seed: int, clean: bool) -> Image.Image:
    d = ImageDraw.Draw(image, "RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.text((image.width * 0.34, image.height * 0.47), "MẪU", font=font(72 if image.width > 1000 else 58, "bold"),
            fill=(190, 35, 38, 92), stroke_width=1, stroke_fill=(190, 35, 38, 92))
    overlay = overlay.rotate(25, resample=Image.Resampling.BICUBIC, expand=False)
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    rng = random.Random(seed)
    angle = 0 if clean else rng.uniform(-2.5, 2.5)
    image = image.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=(246, 245, 241))
    if clean:
        return image
    arr = np.asarray(image).astype(np.int16)
    noise = np.random.default_rng(seed).normal(0, 1.5, arr.shape[:2])[:, :, None]
    gradient = np.linspace(-1.5, 1.5, arr.shape[0], dtype=np.float32)[:, None, None]
    arr = np.uint8(np.clip(arr + noise + gradient, 0, 255))
    image = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(rng.uniform(0.05, 0.22)))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=rng.randint(84, 92))
    buffer.seek(0)
    return Image.open(buffer).convert("RGB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in (*OUT.glob("*.png"), OUT / "ground_truth.json"):
        if old.exists():
            old.unlink()
    documents = []
    for index in range(6):
        image, fields, lines = draw_administrative(index)
        filename = f"administrative_{index + 1:02d}.png"
        scan(image, 4100 + index, index == 0).save(OUT / filename)
        documents.append({"file": filename, "type": "administrative", "fields": fields, "line_texts": lines})
    for kind, renderer in (("citizen_id", draw_id), ("birth_certificate", draw_birth)):
        for index in range(6):
            image, fields, lines = renderer(index)
            filename = f"{kind}_{index + 1:02d}.png"
            scan(image, 5200 + index if kind == "citizen_id" else 6300 + index, index == 0).save(OUT / filename)
            documents.append({"file": filename, "type": kind, "fields": fields, "line_texts": lines})
    (OUT / "ground_truth.json").write_text(json.dumps(documents, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
