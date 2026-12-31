from typing import Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class DocumentBase(BaseModel):
    file_name: str
    file_type: str
    status: str = "pending"
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)


class DocumentCreate(DocumentBase):
    user_id: int
    type_id: int | None = None
    file_path: str | None = None


class DocumentUpdate(BaseModel):
    type_id: int | None = None
    status: str | None = Field(default=None, pattern="^(pending|processing|completed|failed)$")
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)


class DocumentRead(DocumentBase):
    document_id: int
    user_id: int
    type_id: int | None = None
    type_name: str | None = None
    uploaded_by: str | None = None
    business_name: str | None = None
    business_id: int | None = None
    total_amount: float | None = None
    file_path: str | None = None
    upload_date: datetime
    is_archived: bool = False
    archived_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class DocumentUploadResponse(BaseModel):
    document_id: int
    file_name: str
    file_type: str
    status: str
    upload_date: datetime
    message: str = "File uploaded and queued for processing"
    type_id: int | None = None
    type_name: str | None = None
    confidence_score: float | None = None
    requires_human_review: bool = True
    ocr_word_count: int = 0
    validation_warnings: list[dict] = Field(default_factory=list)
    partial_failure_warning: str | None = None
    stage_timings: dict[str, Any] | None = None


class DocumentProcessingStatusResponse(BaseModel):
    document_id: int
    status: str
    stage: str
    progress: int = Field(ge=0, le=100)
    message: str
    error: str | None = None
    stage_timings: dict[str, Any] = Field(default_factory=dict)
    result: DocumentUploadResponse | None = None
