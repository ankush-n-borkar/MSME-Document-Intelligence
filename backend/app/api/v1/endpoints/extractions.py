from typing import Any
from fastapi import APIRouter, Depends
from app.api.deps import get_current_user, require_roles
from app.services.extraction_service import ExtractionService
from app.schemas.extraction import (
    ExtractionListResponse,
    ExtractionReviewRequest,
    DocumentDecisionRequest
)

router = APIRouter(prefix="/documents", tags=["Extractions & Review"])


@router.get(
    "/{document_id}/extractions",
    response_model=ExtractionListResponse,
    summary="Get extracted fields for a document"
)
def get_document_extractions(
    document_id: int,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """
    Retrieve reviewable structured key-value pairs from PostgreSQL,
    combined with raw OCR text and unstructured JSON from MongoDB.
    """
    return ExtractionService.get_extractions(document_id)


@router.put(
    "/{document_id}/extractions",
    response_model=ExtractionListResponse,
    summary="Human review: Update and correct extracted fields"
)
def update_document_extractions(
    document_id: int,
    payload: ExtractionReviewRequest,
    _user: dict[str, Any] = Depends(require_roles("admin", "manager", "reviewer")),
):
    """
    Save user-corrected extracted field values. Updates PostgreSQL extracted_data,
    sets confidence score to 1.0 (verified), and creates a new version snapshot in MongoDB.
    """
    return ExtractionService.review_and_update_extractions(
        document_id=document_id,
        review=payload
    )


@router.post(
    "/{document_id}/approve",
    summary="Approve extracted document"
)
def approve_document(
    document_id: int,
    payload: DocumentDecisionRequest = DocumentDecisionRequest(),
    _user: dict[str, Any] = Depends(require_roles("admin", "manager", "reviewer")),
):
    """
    Mark document as completed/approved. Updates PostgreSQL status and logs decision in MongoDB.
    """
    return ExtractionService.approve_document(
        document_id=document_id,
        decision=payload
    )


@router.post(
    "/{document_id}/reject",
    summary="Reject extracted document"
)
def reject_document(
    document_id: int,
    payload: DocumentDecisionRequest = DocumentDecisionRequest(),
    _user: dict[str, Any] = Depends(require_roles("admin", "manager", "reviewer")),
):
    """
    Mark document as rejected/failed with reason. Updates PostgreSQL status and logs in MongoDB.
    """
    return ExtractionService.reject_document(
        document_id=document_id,
        decision=payload
    )
