from fastapi import APIRouter, UploadFile, File, Form, Query, status
from app.services.document_service import DocumentService
from app.schemas.document import DocumentRead, DocumentUploadResponse, DocumentUpdate
from app.repositories.postgresql.document_repo import DocumentRepository
from app.repositories.mongodb.version_repo import MongoVersionRepository
from app.repositories.mongodb.log_repo import MongoLogRepository
from app.schemas.processing import DocumentVersionRead, ProcessingLogRead

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.get("", response_model=list[DocumentRead], summary="List documents")
def list_documents(
    status: str | None = Query(None, description="Filter by status (pending, completed, failed)"),
    type_id: int | None = Query(None, description="Filter by document_type ID"),
    type_name: str | None = Query(None, description="Filter by document type name"),
    business_id: int | None = Query(None, description="Filter by business ID"),
    search: str | None = Query(None, min_length=1, max_length=120, description="Search file, ID, type, business, user, invoice, or supplier"),
    sort_by: str = Query("date", pattern="^(id|date|confidence|name)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """List documents with optional filtering and pagination."""
    return DocumentService.list_documents(
        status=status,
        type_id=type_id,
        type_name=type_name,
        business_id=business_id,
        search=search,
        limit=limit,
        offset=offset,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/count", summary="Count documents matching filters")
def count_documents(
    status: str | None = Query(None),
    type_id: int | None = None,
    type_name: str | None = Query(None),
    business_id: int | None = Query(None, ge=1),
    search: str | None = Query(None, min_length=1, max_length=120),
):
    return {
        "total": DocumentRepository.count_documents(
            status=status,
            type_id=type_id,
            type_name=type_name,
            business_id=business_id,
            search=search,
        )
    }


@router.get("/{document_id}", response_model=DocumentRead, summary="Get document by ID")
def get_document(document_id: int):
    """Get metadata for a specific uploaded document."""
    return DocumentService.get_document(document_id)


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a new document"
)
async def upload_document(
    file: UploadFile = File(..., description="Document file (PDF, PNG, JPG, JPEG)"),
    user_id: int = Form(1, description="ID of the uploading user"),
    business_id: int = Form(1, description="Business ID to associate document with"),
    type_id: int | None = Form(None, description="Initial document type ID if known")
):
    """
    Upload a business document for OCR processing and intelligence extraction.
    Executes file validation, duplicate checking, PaddleOCR, document classification,
    field extraction, domain validation, and PostgreSQL + MongoDB persistence.
    """
    return await DocumentService.upload_document(
        file=file,
        user_id=user_id,
        business_id=business_id,
        type_id=type_id
    )


@router.post(
    "/{document_id}/process",
    response_model=DocumentUploadResponse,
    summary="Re-run OCR and extraction pipeline on an uploaded document"
)
def process_existing_document(document_id: int):
    """Execute or re-run the PaddleOCR + classification + extraction + validation pipeline."""
    return DocumentService.reprocess_document(document_id)


@router.put("/{document_id}", response_model=DocumentRead, summary="Update document metadata")
def update_document(document_id: int, payload: DocumentUpdate):
    """Update document status, classification type, or confidence score."""
    return DocumentService.update_document(
        document_id=document_id,
        update_data=payload.model_dump(exclude_unset=True)
    )


@router.delete("/{document_id}", summary="Delete a document")
def delete_document(document_id: int):
    """Delete a document record from PostgreSQL."""
    return DocumentService.delete_document(document_id)


@router.get(
    "/{document_id}/versions",
    response_model=list[DocumentVersionRead],
    summary="Get document versions (MongoDB)"
)
def get_document_versions(document_id: int):
    """Retrieve version history snapshots stored in MongoDB for this document."""
    # Verify document exists in PostgreSQL first
    DocumentService.get_document(document_id)
    rows = MongoVersionRepository.get_versions_by_document(document_id)
    return [DocumentVersionRead(**r) for r in rows]


@router.get(
    "/{document_id}/processing-logs",
    response_model=list[ProcessingLogRead],
    summary="Get processing logs (MongoDB)"
)
def get_document_processing_logs(document_id: int):
    """Retrieve processing log history stored in MongoDB for this document."""
    # Verify document exists in PostgreSQL first
    DocumentService.get_document(document_id)
    rows = MongoLogRepository.get_logs_by_document(document_id)
    return [ProcessingLogRead(**r) for r in rows]
