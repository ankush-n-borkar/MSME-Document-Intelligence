from pydantic import BaseModel, Field, ConfigDict


class ExtractedFieldItem(BaseModel):
    field_id: int | None = None
    field_name: str
    field_value: str | None = None
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)

    model_config = ConfigDict(from_attributes=True)


class ExtractionListResponse(BaseModel):
    document_id: int
    fields: list[ExtractedFieldItem]
    raw_ocr_text: str | None = None
    structured_json: dict | None = None
    validation_warnings: list[dict] = Field(default_factory=list)
    line_items: list[dict] = Field(default_factory=list)


class ExtractedFieldUpdate(BaseModel):
    field_name: str
    field_value: str
    confidence_score: float | None = 1.0  # human edited fields have 1.0 confidence


class ExtractionReviewRequest(BaseModel):
    fields: list[ExtractedFieldUpdate]
    create_new_version: bool = True
    comment: str | None = None


class DocumentDecisionRequest(BaseModel):
    comment: str | None = None
    reason: str | None = None
