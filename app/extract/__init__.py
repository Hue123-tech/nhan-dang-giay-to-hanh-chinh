from app.classify import classify
from app.schemas import DocType, ExtractionResult, OcrLine
from app.extract import administrative, birth_certificate, citizen_id


def extract(lines: list[OcrLine], doc_type: DocType | None = None) -> ExtractionResult:
    if doc_type is None:
        doc_type, confidence = classify(lines)
    else:
        confidence = 1.0
    handlers = {
        DocType.administrative: administrative.extract_fields,
        DocType.citizen_id: citizen_id.extract_fields,
        DocType.birth_certificate: birth_certificate.extract_fields,
    }
    fields = handlers[doc_type](lines) if doc_type in handlers else []
    return ExtractionResult(doc_type=doc_type, doc_type_confidence=confidence, fields=fields)

