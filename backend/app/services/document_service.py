from pathlib import Path
from fastapi import UploadFile, HTTPException, status
from app.core.config import ROOT_DIR, settings
from app.repositories.mongodb.extraction_repo import MongoExtractionRepository
from app.repositories.mongodb.log_repo import MongoLogRepository
from app.repositories.mongodb.ocr_repo import MongoOCRRepository
from app.repositories.mongodb.version_repo import MongoVersionRepository
from app.repositories.postgresql.document_repo import DocumentRepository
from app.schemas.document import DocumentUploadResponse, DocumentRead
from app.services.pipeline_service import pipeline_service


class DocumentService:
    @staticmethod
    async def upload_document(
        file: UploadFile,
        user_id: int = 1,
        business_id: int = 1,
        type_id: int | None = None
    ) -> DocumentUploadResponse:
        return await pipeline_service.process_upload(
            file=file,
            user_id=user_id,
            business_id=business_id,
            type_id=type_id,
        )

    @staticmethod
    def reprocess_document(document_id: int) -> DocumentUploadResponse:
        try:
            return pipeline_service.reprocess_document(document_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    @staticmethod
    def get_document(document_id: int) -> DocumentRead:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found"
            )
        return DocumentRead(**doc)

    @staticmethod
    def list_documents(
        status: str | None = None,
        type_id: int | None = None,
        type_name: str | None = None,
        business_id: int | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
        sort_by: str = "date",
        sort_order: str = "desc",
    ) -> list[DocumentRead]:
        rows = DocumentRepository.list_documents(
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
        return [DocumentRead(**r) for r in rows]

    @staticmethod
    def update_document(document_id: int, update_data: dict) -> DocumentRead:
        # Verify existence
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found"
            )

        updated = DocumentRepository.update_document(
            document_id=document_id,
            type_id=update_data.get("type_id"),
            status=update_data.get("status"),
            confidence_score=update_data.get("confidence_score")
        )
        return DocumentRead(**updated)

    @staticmethod
    def delete_document(document_id: int) -> dict:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found"
            )
        if DocumentRepository.has_confirmed_typed_records(document_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Document {document_id} cannot be deleted because it is linked to a confirmed "
                    "invoice, purchase order, or delivery challan."
                ),
            )

        success = DocumentRepository.delete_document(document_id)

        # Clean up associated MongoDB documents
        try:
            MongoOCRRepository.delete_by_document(document_id)
            MongoExtractionRepository.delete_by_document(document_id)
            MongoVersionRepository.delete_by_document(document_id)
            MongoLogRepository.delete_by_document(document_id)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    f"Document {document_id} was deleted from PostgreSQL, "
                    f"but MongoDB cleanup failed: {exc}"
                ),
            ) from exc

        # Clean up stored file if it resides inside the configured upload directory
        file_path = doc.get("file_path")
        if file_path:
            candidate = Path(file_path) if Path(file_path).is_absolute() else (ROOT_DIR / file_path)
            try:
                resolved = candidate.resolve()
                upload_root = Path(settings.UPLOAD_DIR).resolve()
                if resolved.is_file() and (upload_root in resolved.parents or resolved == upload_root):
                    resolved.unlink(missing_ok=True)
            except OSError:
                pass

        return {"success": success, "message": f"Document {document_id} deleted"}
