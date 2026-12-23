Read SPEC.md first. Implement part 1 only: project skeleton, data types, classify, extract, unit tests.

Environment: Windows, Python 3.12, interpreter `.venv\Scripts\python.exe`. Do not install packages, use the network, run git, or touch files outside this folder. Part 1 uses only the standard library, pydantic and pytest. If pydantic or pytest is not importable yet, still write the code and say so.

Create:
- `app/__init__.py`, `app/schemas.py`: `BBox(x0,y0,x1,y1)`, `OcrLine(text,bbox,confidence,page=0)`, `DocType` enum (`administrative`, `citizen_id`, `birth_certificate`, `unknown`), `Field(name,label,value|None,raw|None,confidence,line_indexes)`, `ExtractionResult(doc_type,doc_type_confidence,fields)`.
- `app/text.py`: Unicode NFC, whitespace cleanup, accent-insensitive folding (including đ/Đ), date parsing to ISO for `dd/mm/yyyy`, `dd-mm-yyyy`, `dd.mm.yyyy`, `ngày dd tháng mm năm yyyy`; reject impossible dates.
- `app/classify.py`: `classify(lines) -> (DocType, confidence)`, weighted accent-insensitive keywords; `unknown` when evidence is weak.
- `app/extract/`: `base.py` with shared helpers (value after label on the same line, value on following lines, value to the right by bbox), and `administrative.py`, `citizen_id.py`, `birth_certificate.py`; `extract(lines, doc_type=None) -> ExtractionResult` in `__init__.py`. Fields exactly as in the SPEC.md table.
- `tests/` with synthetic OCR lines.

Behaviour:
- Labels must match despite missing accents and small OCR errors, bilingual ID labels ("Họ và tên / Full name:"), and values on the next line.
- Administrative header is two columns: issuing body and number on the left; national motto, place and date on the right. Use bboxes; do not merge the columns. Signer title and name are at the bottom right; "Nơi nhận" is bottom left and multi-line. Official letters put the summary after "V/v"; decisions put it under the "QUYẾT ĐỊNH" title.
- A field that is not found has value None and confidence 0. Never guess a value. Citizen ID numbers must have 12 digits; do not silently repair them.
- Field confidence comes from OCR confidence and match quality, in [0,1].

Tests: all three types, both administrative layouts, missing fields, missing accents, noisy labels, invalid dates, unknown documents, empty input. Use obviously fictional people. Do not weaken a test to make it pass.

Run `.venv\Scripts\python.exe -m pytest -q` and fix failures. Finish with a short summary: files, test result, known limits.
