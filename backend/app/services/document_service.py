from pathlib import Path
from fastapi import UploadFile, HTTPException, status
from app.core.config import ROOT_DIR, settings
from app.repositories.mongodb.archive_repo import MongoArchiveRepository
from app.repositories.mongodb.extraction_repo import MongoExtractionRepository
from app.repositories.mongodb.log_repo import MongoLogRepository
from app.repositories.mongodb.ocr_repo import MongoOCRRepository
from app.repositories.mongodb.version_repo import MongoVersionRepository
from app.repositories.postgresql.document_repo import DocumentRepository
from app.schemas.document import DocumentProcessingStatusResponse, DocumentUploadResponse, DocumentRead
from app.services.pipeline_service import pipeline_service


class DocumentService:
    @staticmethod
    async def upload_document(
        file: UploadFile,
        user_id: int = 1,
        business_id: int = 1,
        type_id: int | None = None,
        async_processing: bool = False,
    ) -> DocumentUploadResponse:
        if async_processing:
            return await pipeline_service.process_upload_async(
                file=file,
                user_id=user_id,
                business_id=business_id,
                type_id=type_id,
            )
        return await pipeline_service.process_upload(
            file=file,
            user_id=user_id,
            business_id=business_id,
            type_id=type_id,
        )

    @staticmethod
    def get_processing_status(document_id: int) -> DocumentProcessingStatusResponse:
        return pipeline_service.get_processing_status(document_id)

    @staticmethod
    def reprocess_document(document_id: int, async_processing: bool = False) -> DocumentUploadResponse:
        try:
            if async_processing:
                return pipeline_service.reprocess_document_async(document_id)
            return pipeline_service.reprocess_document(document_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    @staticmethod
    def _enrich_archive_metadata(doc: dict) -> dict:
        if DocumentRepository.has_archive_columns():
            return doc
        try:
            archived_map = MongoArchiveRepository.get_archived_map()
            doc_id = int(doc["document_id"])
            if doc_id in archived_map:
                doc["is_archived"] = True
                doc["archived_at"] = archived_map[doc_id]
        except Exception:
            pass
        return doc

    @staticmethod
    def get_document(document_id: int) -> DocumentRead:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found"
            )
        return DocumentRead(**DocumentService._enrich_archive_metadata(dict(doc)))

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
        archived: bool = False,
    ) -> list[DocumentRead]:
        if DocumentRepository.has_archive_columns():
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
                is_archived=archived,
            )
            return [DocumentRead(**r) for r in rows]

        rows = DocumentRepository.list_documents(
            status=status,
            type_id=type_id,
            type_name=type_name,
            business_id=business_id,
            search=search,
            limit=500,
            offset=0,
            sort_by=sort_by,
            sort_order=sort_order,
            is_archived=None,
        )
        archived_map: dict[int, object] = {}
        try:
            archived_map = MongoArchiveRepository.get_archived_map()
        except Exception:
            pass

        filtered: list[DocumentRead] = []
        for row in rows:
            doc_id = int(row["document_id"])
            is_arch = doc_id in archived_map
            if is_arch != archived:
                continue
            item = dict(row)
            item["is_archived"] = is_arch
            item["archived_at"] = archived_map.get(doc_id)
            filtered.append(DocumentRead(**item))
        return filtered[offset : offset + limit]

    @staticmethod
    def count_documents(
        status: str | None = None,
        type_id: int | None = None,
        type_name: str | None = None,
        business_id: int | None = None,
        search: str | None = None,
        archived: bool = False,
    ) -> int:
        if DocumentRepository.has_archive_columns():
            return DocumentRepository.count_documents(
                status=status,
                type_id=type_id,
                type_name=type_name,
                business_id=business_id,
                search=search,
                is_archived=archived,
            )
        return len(
            DocumentService.list_documents(
                status=status,
                type_id=type_id,
                type_name=type_name,
                business_id=business_id,
                search=search,
                limit=500,
                offset=0,
                archived=archived,
            )
        )

    @staticmethod
    def archive_document(document_id: int) -> DocumentRead:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found",
            )
        updated = DocumentRepository.set_archived_state(document_id, True) or doc
        try:
            arch = MongoArchiveRepository.set_archived(document_id, True)
            MongoLogRepository.create_log(
                document_id=document_id,
                model_id=3,
                status="completed",
                processing_time=0.0,
                error_message=None,
                metadata={"action": "archived"},
            )
            if not DocumentRepository.has_archive_columns():
                updated = dict(updated)
                updated["is_archived"] = True
                updated["archived_at"] = arch.get("archived_at")
        except Exception as exc:
            if not DocumentRepository.has_archive_columns():
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Failed to archive document {document_id}: {exc}",
                ) from exc
        return DocumentRead(**updated)

    @staticmethod
    def restore_document(document_id: int) -> DocumentRead:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found",
            )
        updated = DocumentRepository.set_archived_state(document_id, False) or doc
        try:
            MongoArchiveRepository.set_archived(document_id, False)
            MongoLogRepository.create_log(
                document_id=document_id,
                model_id=3,
                status="completed",
                processing_time=0.0,
                error_message=None,
                metadata={"action": "restored"},
            )
            if not DocumentRepository.has_archive_columns():
                updated = dict(updated)
                updated["is_archived"] = False
                updated["archived_at"] = None
        except Exception as exc:
            if not DocumentRepository.has_archive_columns():
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Failed to restore document {document_id}: {exc}",
                ) from exc
        return DocumentRead(**updated)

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
        linked_tables = DocumentRepository.get_confirmed_linked_records(document_id)
        if linked_tables:
            linked_label = ", ".join(t.replace("_", " ") for t in linked_tables)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Deletion restricted: Document #{document_id} is linked to a confirmed business "
                    f"transaction ({linked_label}). You can reprocess or archive it instead."
                ),
            )

        success = DocumentRepository.delete_document(document_id)

        # Clean up associated MongoDB documents
        try:
            MongoOCRRepository.delete_by_document(document_id)
            MongoExtractionRepository.delete_by_document(document_id)
            MongoVersionRepository.delete_by_document(document_id)
            MongoLogRepository.delete_by_document(document_id)
            MongoArchiveRepository.delete_by_document(document_id)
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
