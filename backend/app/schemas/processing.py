from datetime import datetime
from typing import Any
from pydantic import BaseModel


class DocumentVersionRead(BaseModel):
    version_id: int
    document_id: int
    version_no: int
    file_path: str
    ocr_text: str
    extracted_json: dict[str, Any]
    created_at: datetime


class ProcessingLogRead(BaseModel):
    log_id: int
    document_id: int
    model_id: int
    status: str
    processing_time: float
    error_message: str | None = None
    created_at: datetime
    metadata: dict[str, Any] | None = None
