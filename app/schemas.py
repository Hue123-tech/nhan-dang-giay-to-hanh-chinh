from enum import StrEnum

from pydantic import BaseModel, Field as PydanticField


class BBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float


class OcrLine(BaseModel):
    text: str
    bbox: BBox
    confidence: float
    page: int = 0


class DocType(StrEnum):
    administrative = "administrative"
    citizen_id = "citizen_id"
    birth_certificate = "birth_certificate"
    driver_license = "driver_license"
    unknown = "unknown"


class Field(BaseModel):
    name: str
    label: str
    value: str | None = None
    raw: str | None = None
    confidence: float = 0.0
    line_indexes: list[int] = PydanticField(default_factory=list)


class ExtractionResult(BaseModel):
    doc_type: DocType
    doc_type_confidence: float
    fields: list[Field]

