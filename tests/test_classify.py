import pytest

from app.classify import classify
from app.extract import extract
from app.schemas import BBox, DocType, OcrLine


def page(*texts):
    return [OcrLine(text=text, bbox=BBox(x0=100, y0=40 * i, x1=100 + 11 * len(text), y1=40 * i + 24), confidence=.92)
            for i, text in enumerate(texts)]


DECREE = [
    OcrLine(text=text, bbox=BBox(x0=x0, y0=y0, x1=x1, y1=y0 + 24), confidence=.92) for text, x0, y0, x1 in (
        ("CHÍNH PHỦ", 150, 50, 330), ("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", 500, 48, 1000),
        ("Độc lập - Tự do - Hạnh phúc", 600, 80, 900), ("Số: 99/2020/NĐ-CP", 140, 130, 340),
        ("Hà Nội, ngày 05 tháng 3 năm 2020", 580, 130, 940), ("NGHỊ ĐỊNH", 480, 200, 640),
        ("Về công tác văn thư", 440, 235, 680), ("Căn cứ Luật Tổ chức Chính phủ;", 150, 300, 600),
        ("hội - nghề nghiệp căn cứ quy định của Nghị định này", 150, 340, 900),
        ("đứng đầu cơ quan quản lý ngành, lĩnh vực quy định.", 150, 380, 900),
        ("cấp thẻ căn cước công dân và giấy phép lái xe cho người dân", 150, 420, 950))]


def test_decree_is_administrative_not_identity_card():
    result = extract(DECREE)
    assert result.doc_type == DocType.administrative
    fields = {field.name: field.value for field in result.fields}
    assert fields["document_type"] == "nghị định"
    assert fields["number_symbol"] == "99/2020/NĐ-CP"
    assert fields["issuing_body"] == "CHÍNH PHỦ"
    assert fields["summary"] == "Về công tác văn thư"
    assert fields["signer_title"] is None


@pytest.mark.parametrize("texts", [
    ("HÓA ĐƠN BÁN HÀNG", "Căn cứ hợp đồng số 12", "Tổng cộng: 250.000 đồng", "Cơ quan quản lý thuế"),
    ("Hôm nay trời đẹp, cả nhà đi chơi công viên.", "Buổi chiều về nhà nấu cơm."),
])
def test_other_papers_are_unknown(texts):
    assert classify(page(*texts))[0] == DocType.unknown
