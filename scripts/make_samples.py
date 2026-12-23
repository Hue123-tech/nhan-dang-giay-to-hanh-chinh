"""Tạo ảnh giấy tờ giả để thử OCR: bản scan văn bản, giấy khai sinh và ảnh chụp thẻ."""

from __future__ import annotations

import io
import json
import random
from pathlib import Path

import cv2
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


def sans(size: int, face: str = "regular") -> ImageFont.FreeTypeFont:
    name = {"regular": "arial", "bold": "arialbd", "italic": "ariali"}[face]
    return ImageFont.truetype(f"C:/Windows/Fonts/{name}.ttf", size)


def card_background(seed: int, colors: tuple, size: tuple[int, int] = (1600, 1009)) -> Image.Image:
    """Nền chuyển màu với đường lượn sóng, làm chữ khó đọc gần như trên thẻ nhựa."""
    rng = np.random.default_rng(seed)
    x, y = np.meshgrid(np.linspace(0, 1, size[0]), np.linspace(0, 1, size[1]))
    blend = np.exp(-((x - 0.5) ** 2 / 0.06 + (y - 0.5) ** 2 / 0.25))[:, :, None]
    base = np.array(colors[0]) * (1 - blend) + np.array(colors[1]) * blend
    phase = rng.uniform(0, 6)
    waves = np.sin(90 * np.hypot(x - 0.75, (y - 0.5) * 0.63) + phase) + np.sin(150 * (y + 0.04 * np.sin(14 * x + phase)))
    base += waves[:, :, None] * np.array(colors[2])
    return Image.fromarray(np.uint8(np.clip(base, 0, 255)))


def put(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, face: ImageFont.FreeTypeFont, color: tuple,
        anchor: str = "lm") -> float:
    """Viết chữ theo tâm dòng, trả về vị trí cuối dòng."""
    draw.text((x, y), text, font=face, fill=color, anchor=anchor)
    return x + draw.textlength(text, font=face)


def label(draw: ImageDraw.ImageDraw, x: int, y: int, name: str, english: str, color: tuple, size: int = 34) -> float:
    end = put(draw, x, y, name + " / ", sans(size, "bold"), color)
    return put(draw, int(end), y, english, sans(size, "italic"), color)


def draw_id(index: int) -> tuple[Image.Image, dict[str, str], list[str]]:
    image = card_background(5200 + index, ((176, 222, 216), (244, 232, 176), (5, 4, 5)))
    d = ImageDraw.Draw(image)
    navy, black = (40, 62, 120), (32, 32, 36)
    name, place = PEOPLE[index], PLACES[index]
    number = f"000{124500000 + index:08d}"
    birth = f"200{index + 1}-{index % 9 + 1:02d}-{index % 20 + 1:02d}"
    expiry = f"203{index + 1}-{index % 9 + 1:02d}-{index % 20 + 1:02d}"
    sex = "Nam" if index % 2 else "Nữ"
    origin, village, residence = f"Xã Bình An, {place}", f"Thôn {['Đông', 'Đoài', 'Trung', 'Thượng', 'Hạ', 'Nội'][index]}", f"Minh Tâm, {place}"
    fields = {"number": number, "full_name": name.upper(), "date_of_birth": birth, "sex": sex,
              "nationality": "Việt Nam", "place_of_origin": origin,
              "place_of_residence": f"{village} {residence}", "valid_until": expiry}
    birth_text, expiry_text = ("/".join(reversed(value.split("-"))) for value in (birth, expiry))
    put(d, 865, 78, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", sans(38, "bold"), navy, "mm")
    put(d, 863, 124, "Độc lập - Tự do - Hạnh phúc", sans(32, "bold"), navy, "mm")
    put(d, 863, 168, "SOCIALIST REPUBLIC OF VIET NAM", sans(31, "bold"), navy, "mm")
    put(d, 861, 203, "Independence - Freedom - Happiness", sans(30, "italic"), navy, "mm")
    put(d, 861, 281, "CĂN CƯỚC CÔNG DÂN", sans(70, "bold"), (205, 50, 60), "mm")
    put(d, 473, 369, "Citizen Identity Card", sans(35, "bold"), navy)
    d.rectangle((60, 350, 430, 880), fill=(222, 224, 226), outline=(150, 155, 158), width=3)
    put(d, 245, 615, "ẢNH", sans(44), (130, 132, 134), "mm")
    d.rectangle((1310, 70, 1520, 280), outline=(90, 95, 100), width=3)
    put(d, 1415, 175, "QR", sans(44), (120, 124, 128), "mm")
    label(d, 473, 459, "Số", "No.:", navy)
    put(d, 662, 461, number, sans(72, "bold"), black)
    label(d, 473, 531, "Họ và tên", "Full name:", navy)
    put(d, 480, 590, name.upper(), sans(52), black)
    label(d, 473, 651, "Ngày sinh", "Date of birth:", navy)
    put(d, 945, 660, birth_text, sans(44), black)
    label(d, 473, 717, "Giới tính", "Sex:", navy)
    put(d, 770, 713, sex, sans(44), black)
    label(d, 900, 721, "Quốc tịch", "Nationality:", navy)
    put(d, 1330, 717, "Việt Nam", sans(44), black)
    label(d, 473, 790, "Quê quán", "Place of origin:", navy)
    put(d, 480, 839, origin, sans(44), black)
    label(d, 473, 893, "Nơi thường trú", "Place of residence:", navy)
    put(d, 1110, 901, village, sans(44), black)
    put(d, 480, 962, residence, sans(44), black)
    put(d, 38, 917, "Có giá trị đến:", sans(30, "bold"), navy)
    put(d, 38, 953, "Date of expiry", sans(28, "italic"), navy)
    put(d, 252, 936, expiry_text, sans(35), black)
    lines = ["CĂN CƯỚC CÔNG DÂN", f"Số / No.: {number}", f"Họ và tên / Full name: {name.upper()}",
             f"Ngày sinh / Date of birth: {birth_text}", f"Giới tính / Sex: {sex} Quốc tịch / Nationality: Việt Nam",
             f"Quê quán / Place of origin: {origin}", f"Nơi thường trú / Place of residence: {village}", residence,
             f"Có giá trị đến: {expiry_text}"]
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


def draw_license(index: int) -> tuple[Image.Image, dict[str, str], list[str]]:
    image = card_background(7400 + index, ((240, 226, 158), (248, 240, 200), (4, 4, 6)))
    d = ImageDraw.Draw(image)
    name, place = PEOPLE[index], PLACES[index]
    number = f"000{248000100 + index * 37:09d}"
    birth, issued = f"200{index + 1}-0{index + 2}-1{index}", f"202{index % 4 + 1}-0{index + 3}-0{index + 1}"
    kind = ["A1", "B2", "A1", "C", "B1", "A2"][index]
    expiry = "Không thời hạn" if kind.startswith("A") else f"203{index % 4 + 1}-0{index + 3}-0{index + 1}"
    address = f"P. Minh Tâm, TP. {place}"
    fields = {"number": number, "full_name": name.upper(), "date_of_birth": birth, "nationality": "VIỆT NAM",
              "place_of_residence": address, "license_class": kind, "issue_date": issued, "valid_until": expiry}

    def day(value: str) -> str:
        return "/".join(reversed(value.split("-"))) if value[0].isdigit() else value

    ink, red = (62, 52, 44), (196, 48, 44)
    put(d, 1012, 59, "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", font(48), ink, "mm")
    put(d, 1010, 121, "Độc lập - Tự do - Hạnh phúc", font(50, "bold"), ink, "mm")
    put(d, 1010, 195, "GIẤY PHÉP LÁI XE/DRIVER'S LICENSE", font(56, "bold"), red, "mm")
    put(d, 1106, 283, f"Số/No: {number}", font(54, "bold"), red, "mm")
    d.rectangle((30, 250, 490, 805), fill=(208, 216, 226), outline=(150, 155, 158), width=3)
    put(d, 260, 530, "ẢNH", font(48), (120, 126, 132), "mm")
    lines = ["GIẤY PHÉP LÁI XE/DRIVER'S LICENSE", f"Số/No: {number}"]
    for title, value, y in (("Họ tên/Full name:", name.upper(), 360), ("Ngày sinh/Date of Birth:", day(birth), 433),
                            ("Quốc tịch/Nationality:", "VIỆT NAM", 503)):
        put(d, 503, y, title, font(43), ink)
        put(d, 1235, y - 2, value, font(46, "bold"), ink, "mm")
        lines.append(f"{title} {value}")
    put(d, 503, 580, "Nơi cư trú/Address:", font(43), ink)
    put(d, 1040, 627, address, font(45), ink, "mm")
    year, month, date = issued.split("-")
    issue_line = f"{place}, ngày/date {date} tháng/month {month} năm/year {year}"
    put(d, 1135, 713, issue_line, font(41, "italic"), ink, "mm")
    put(d, 1200, 762, "NGƯỜI KÝ", font(42, "bold"), ink, "mm")
    put(d, 1200, 950, PEOPLE[(index + 1) % 6].upper(), font(46, "bold"), ink, "mm")
    put(d, 50, 855, f"Hạng/Class: {kind}", font(45), ink)
    put(d, 48, 945, f"Có giá trị đến/Expires: {day(expiry)}", font(45), ink)
    lines += [f"Nơi cư trú/Address: {address}", issue_line, f"Hạng/Class: {kind}", f"Có giá trị đến/Expires: {day(expiry)}"]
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


def photo(card: Image.Image, seed: int) -> Image.Image:
    """Đặt thẻ lên mặt bàn rồi chụp: nghiêng, lệch góc, lóa, hơi mờ và nén JPEG."""
    rng = np.random.default_rng(seed)
    overlay = Image.new("RGBA", card.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).text((1290, 545), "MẪU", font=font(120, "bold"), fill=(190, 35, 38, 150), anchor="mm")
    card = Image.alpha_composite(card.convert("RGBA"), overlay).convert("RGB")
    source = np.asarray(card)[:, :, ::-1]
    height, width = source.shape[:2]
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), 45, fill=255)
    size = (1800, 1500)
    grain = cv2.GaussianBlur(rng.normal(0, 1, (size[1], size[0])).astype(np.float32), (0, 0), sigmaX=40, sigmaY=1.2)
    tone = np.array([[70, 96, 134], [58, 58, 62], [150, 160, 168]][seed % 3], dtype=np.float32)
    scene = tone + (grain / grain.std() * 9)[:, :, None]
    scale, angle = rng.uniform(0.68, 0.95), np.radians(rng.uniform(-14, 14))
    corners = np.float32([[-width, -height], [width, -height], [width, height], [-width, height]]) / 2 * scale
    turn = np.float32([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    corners = corners @ turn.T + np.float32([900, 750]) + rng.uniform(-22, 22, (4, 2)).astype(np.float32)
    matrix = cv2.getPerspectiveTransform(np.float32([[0, 0], [width, 0], [width, height], [0, height]]), corners)
    warped = cv2.warpPerspective(source, matrix, size, flags=cv2.INTER_AREA)
    alpha = cv2.warpPerspective(np.asarray(mask), matrix, size)[:, :, None] / 255
    shadow = cv2.GaussianBlur(np.roll(alpha[:, :, 0], (10, 8), (0, 1)), (0, 0), 14)[:, :, None]
    scene = scene * (1 - 0.45 * shadow) * (1 - alpha) + warped * alpha
    x, y = np.meshgrid(np.linspace(0, 1, size[0]), np.linspace(0, 1, size[1]))
    glare = np.exp(-((x - rng.uniform(0.7, 0.95)) ** 2 + (y - rng.uniform(0.2, 0.8)) ** 2) / 0.012)
    light = 0.86 + 0.22 * (x * rng.uniform(-1, 1) + y * rng.uniform(-1, 1))
    scene = scene * light[:, :, None] + 95 * glare[:, :, None] + rng.normal(0, 3.5, scene.shape)
    scene = cv2.GaussianBlur(np.clip(scene, 0, 255).astype(np.uint8), (0, 0), rng.uniform(0.5, 1.0))
    data = cv2.imencode(".jpg", scene, [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(72, 90))])[1]
    return Image.fromarray(cv2.imdecode(data, cv2.IMREAD_COLOR)[:, :, ::-1])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in (*OUT.glob("*.png"), OUT / "ground_truth.json"):
        if old.exists():
            old.unlink()
    documents = []
    seeds = {"citizen_id": 5200, "birth_certificate": 6300, "driver_license": 7400}
    for index in range(6):
        image, fields, lines = draw_administrative(index)
        filename = f"administrative_{index + 1:02d}.png"
        scan(image, 4100 + index, index == 0).save(OUT / filename)
        documents.append({"file": filename, "type": "administrative", "fields": fields, "line_texts": lines})
    for kind, renderer in (("citizen_id", draw_id), ("birth_certificate", draw_birth), ("driver_license", draw_license)):
        for index in range(6):
            image, fields, lines = renderer(index)
            filename = f"{kind}_{index + 1:02d}.png"
            if kind == "birth_certificate":
                image = scan(image, seeds[kind] + index, index == 0)
            else:
                image = photo(image, seeds[kind] + index)
            image.save(OUT / filename)
            documents.append({"file": filename, "type": kind, "fields": fields, "line_texts": lines})
    (OUT / "ground_truth.json").write_text(json.dumps(documents, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
