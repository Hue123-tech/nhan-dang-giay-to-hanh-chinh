import json
import re
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"


def test_generated_samples_have_expected_types_fields_and_layouts():
    documents = json.loads((SAMPLES / "ground_truth.json").read_text(encoding="utf-8"))
    assert len(documents) == 24
    assert {kind: sum(d["type"] == kind for d in documents) for kind in
            ("administrative", "citizen_id", "birth_certificate", "driver_license")} == {
                "administrative": 6, "citizen_id": 6, "birth_certificate": 6, "driver_license": 6,
            }
    assert not any(term in json.dumps(documents, ensure_ascii=False).casefold()
                   for term in ("hư cấu", "thử nghiệm"))
    for document in documents:
        image = Image.open(SAMPLES / document["file"])
        expected = (1800, 1500) if document["type"] in ("citizen_id", "driver_license") else (1240, 1754)
        assert image.size == expected
        assert document["line_texts"]
        assert all(isinstance(value, str) and value for value in document["fields"].values())
        assert any(r > g * 1.35 and r > b * 1.35 for r, g, b in image.convert("RGB").getdata())


def test_ground_truth_dates_are_iso_and_identity_numbers_start_with_zeroes():
    documents = json.loads((SAMPLES / "ground_truth.json").read_text(encoding="utf-8"))
    for document in documents:
        dates = [value for key, value in document["fields"].items() if key.endswith("date") or key in
                 ("date_of_birth", "valid_until", "issue_date")]
        assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) or value == "Không thời hạn" for value in dates)
        if document["type"] == "citizen_id":
            assert re.fullmatch(r"000\d{9}", document["fields"]["number"])


def test_administrative_templates_have_six_real_document_forms():
    documents = [d for d in json.loads((SAMPLES / "ground_truth.json").read_text(encoding="utf-8"))
                 if d["type"] == "administrative"]
    text = " ".join(line for document in documents for line in document["line_texts"])
    assert text.count("CÔNG VĂN") == 0
    assert text.count("QUYẾT ĐỊNH") == 2
    assert text.count("THÔNG BÁO") == 1
    assert all(d["fields"]["recipients"] == "Như trên; Lưu: VT, VP" for d in documents)
    assert all(d["fields"]["signer_title"] and not d["fields"]["recipients"].endswith(".")
               for d in documents)
