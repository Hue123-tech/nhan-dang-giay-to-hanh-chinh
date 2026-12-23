from app.classify import classify
from app.schemas import DocType, ExtractionResult, OcrLine
from app.card import value_in_region
from app.extract import administrative, birth_certificate, citizen_id, driver_license
from app.extract.base import convert


def extract(lines: list[OcrLine], doc_type: DocType | None = None) -> ExtractionResult:
    if doc_type is None:
        doc_type, confidence = classify(lines)
    else:
        confidence = 1.0
    handlers = {
        DocType.administrative: administrative.extract_fields,
        DocType.citizen_id: citizen_id.extract_fields,
        DocType.birth_certificate: birth_certificate.extract_fields,
        DocType.driver_license: driver_license.extract_fields,
    }
    fields = handlers[doc_type](lines) if doc_type in handlers else []
    for field in fields:
        if field.value is None and (found := value_in_region(lines, doc_type, field.name)):
            text, indexes = found
            value = convert(text, "name" if field.name == "full_name" else "text")
            if value:
                field.value = field.raw = value
                field.line_indexes = indexes
                field.confidence = round(min(lines[index].confidence for index in indexes), 3)
    return ExtractionResult(doc_type=doc_type, doc_type_confidence=confidence, fields=fields)

