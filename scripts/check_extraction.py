"""Đo nhanh phần trích xuất trên kết quả OCR đã lưu, không cần chạy lại mô hình."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.extract import extract
from app.schemas import OcrLine


def clean(value):
    return re.sub(r"\s+", " ", value or "").strip()


def check(ocr_path: Path, truth_path: Path) -> None:
    ocr = json.loads(ocr_path.read_text(encoding="utf-8"))
    truth = json.loads(truth_path.read_text(encoding="utf-8"))
    correct = total = 0
    for item in truth:
        result = extract([OcrLine.model_validate(line) for line in ocr[item["file"]]])
        found = {field.name: field.value for field in result.fields}
        if result.doc_type.value != item["type"]:
            print(f"{item['file']}: loại {result.doc_type.value}, đúng là {item['type']}")
        for name, expected in item["fields"].items():
            total += 1
            if clean(found.get(name)) == clean(expected):
                correct += 1
            else:
                print(f"{item['file']} {name}: cần {expected!r}, được {found.get(name)!r}")
    print(f"Đúng {correct}/{total} trường")


if __name__ == "__main__":
    ocr_file = Path(sys.argv[1]) if len(sys.argv) > 2 else ROOT / "tests/fixtures/sample_ocr.json"
    truth_file = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "samples/ground_truth.json"
    check(ocr_file, truth_file)
