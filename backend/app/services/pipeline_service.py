"""
End-to-End Document Processing Pipeline Service.
Stage sequence:
Upload -> File Validation -> Duplicate Checking -> Secure Storage -> OCR ->
Document Classification -> Information Extraction -> Validation -> Dual-DB Persistence -> Human Review.

Explicitly handles partial failures between PostgreSQL (structured source of truth)
and MongoDB (OCR output, raw JSON, versions, logs) without claiming cross-database atomicity.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from app.core.config import ROOT_DIR, settings
from app.repositories.mongodb.archive_repo import MongoArchiveRepository
from app.repositories.mongodb.extraction_repo import MongoExtractionRepository
from app.repositories.mongodb.log_repo import MongoLogRepository
from app.repositories.mongodb.ocr_repo import MongoOCRRepository
from app.repositories.mongodb.version_repo import MongoVersionRepository
from app.repositories.postgresql.document_item_repo import DocumentItemRepository
from app.repositories.postgresql.document_repo import DocumentRepository
from app.repositories.postgresql.extraction_repo import ExtractionRepository
from app.repositories.postgresql.typed_document_repo import TypedDocumentRepository
from app.schemas.document import DocumentProcessingStatusResponse, DocumentUploadResponse
from app.services.classification_service import DOCUMENT_TYPE_IDS, ClassificationResult, document_classifier
from app.services.field_extraction_service import field_extraction_service
from app.services.ocr.ocr_engine import OCREngineError, ocr_engine
from app.services.validation_service import ValidationWarning, validation_service
from app.utils.file_storage import save_upload_file, validate_file
from app.utils.hashing import compute_sha256

logger = logging.getLogger(__name__)

TYPE_ID_TO_NAME: dict[int, str] = {v: k for k, v in DOCUMENT_TYPE_IDS.items()}

_PIPELINE_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="doc-pipeline")


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class _ProcessingProgressStore:
    """Thread-safe in-memory tracker for active/recent document pipeline stages and timings."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[int, dict[str, Any]] = {}

    def init_document(self, document_id: int, upload_started_at: str) -> None:
        with self._lock:
            self._entries[document_id] = {
                "document_id": document_id,
                "status": "processing",
                "stage": "queued",
                "progress": 10,
                "message": "File validated and queued for OCR processing...",
                "error": None,
                "stage_timings": {"upload_started_at": upload_started_at},
                "result": None,
            }

    def update_stage(
        self,
        document_id: int,
        *,
        stage: str,
        progress: int,
        message: str,
        timings_update: dict[str, Any] | None = None,
    ) -> None:
        with self._lock:
            entry = self._entries.setdefault(
                document_id,
                {
                    "document_id": document_id,
                    "status": "processing",
                    "stage": stage,
                    "progress": progress,
                    "message": message,
                    "error": None,
                    "stage_timings": {},
                    "result": None,
                },
            )
            entry["stage"] = stage
            entry["progress"] = progress
            entry["message"] = message
            if timings_update:
                entry["stage_timings"].update(timings_update)

    def complete(
        self,
        document_id: int,
        result: DocumentUploadResponse,
        timings: dict[str, Any],
    ) -> None:
        with self._lock:
            self._entries[document_id] = {
                "document_id": document_id,
                "status": result.status,
                "stage": "failed" if result.status == "failed" else "completed",
                "progress": 100 if result.status != "failed" else 0,
                "message": result.message,
                "error": result.message if result.status == "failed" else None,
                "stage_timings": timings,
                "result": result,
            }

    def fail(self, document_id: int, error: str, timings: dict[str, Any] | None = None) -> None:
        with self._lock:
            entry = self._entries.get(document_id) or {}
            merged_timings = dict(entry.get("stage_timings") or {})
            if timings:
                merged_timings.update(timings)
            self._entries[document_id] = {
                "document_id": document_id,
                "status": "failed",
                "stage": "failed",
                "progress": 0,
                "message": f"Processing failed: {error}",
                "error": error,
                "stage_timings": merged_timings,
                "result": None,
            }

    def get(self, document_id: int) -> dict[str, Any] | None:
        with self._lock:
            entry = self._entries.get(document_id)
            return dict(entry) if entry else None


progress_store = _ProcessingProgressStore()


class DocumentProcessingPipeline:
    """Coordinates all stages of document ingestion, AI extraction, validation, and storage."""

    @staticmethod
    def _check_duplicate_hash(file_sha256: str) -> None:
        try:
            existing_ids = MongoLogRepository.find_document_ids_by_sha256(file_sha256)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"MongoDB is required for duplicate protection; no file was stored: {exc}",
            ) from exc
        if existing_ids:
            active_ids = DocumentRepository.filter_active_document_ids(existing_ids)
            if not DocumentRepository.has_archive_columns() and active_ids:
                try:
                    archived_ids = MongoArchiveRepository.get_archived_ids()
                    active_ids = [doc_id for doc_id in active_ids if doc_id not in archived_ids]
                except Exception:
                    pass
            if active_ids:
                ids = ", ".join(str(document_id) for document_id in active_ids)
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"This file content was already uploaded as document ID(s): {ids}.",
                )

    @staticmethod
    def _resolve_storage_path(rel_or_abs_path: str) -> Path:
        p = Path(rel_or_abs_path)
        if p.is_absolute():
            return p
        return ROOT_DIR / p

    @classmethod
    async def process_upload(
        cls,
        file: UploadFile,
        user_id: int = 1,
        business_id: int = 1,
        type_id: int | None = None,
    ) -> DocumentUploadResponse:
        # Bound memory use before validating and persisting the upload.
        content = await file.read(settings.MAX_FILE_SIZE_MB * 1024 * 1024 + 1)
        return await run_in_threadpool(
            cls._process_upload_sync,
            file=file,
            content=content,
            user_id=user_id,
            business_id=business_id,
            type_id=type_id,
        )

    @classmethod
    async def process_upload_async(
        cls,
        file: UploadFile,
        user_id: int = 1,
        business_id: int = 1,
        type_id: int | None = None,
    ) -> DocumentUploadResponse:
        """Validate, store, create PostgreSQL record, and dispatch OCR/extraction in background."""
        content = await file.read(settings.MAX_FILE_SIZE_MB * 1024 * 1024 + 1)
        prep = await run_in_threadpool(
            cls._prepare_upload_sync,
            file=file,
            content=content,
            user_id=user_id,
            business_id=business_id,
            type_id=type_id,
        )
        _PIPELINE_EXECUTOR.submit(cls._run_background_pipeline, prep)
        doc = prep["doc"]
        return DocumentUploadResponse(
            document_id=prep["doc_id"],
            file_name=prep["clean_orig_name"],
            file_type=prep["ext"],
            status="processing",
            upload_date=doc["upload_date"],
            message="File stored and queued for OCR processing.",
            type_id=type_id,
            type_name=TYPE_ID_TO_NAME.get(type_id) if type_id else None,
            confidence_score=None,
            requires_human_review=True,
            stage_timings=prep["timings"],
        )

    @classmethod
    def _prepare_upload_sync(
        cls,
        *,
        file: UploadFile,
        content: bytes,
        user_id: int,
        business_id: int,
        type_id: int | None,
    ) -> dict[str, Any]:
        pipeline_t0 = time.perf_counter()
        upload_started_at = _utc_iso()

        # 1. File validation (extension, size, non-empty)
        ext = validate_file(file, content)

        # 2. Duplicate checking before saving / processing
        file_sha256 = compute_sha256(content)
        filename_dup_ids = DocumentRepository.check_duplicate_by_filename(
            business_id=business_id,
            file_name=file.filename or "",
        )
        cls._check_duplicate_hash(file_sha256)
        sha256_dup_ids: list[int] = []

        # 3. Store uploaded file securely on disk
        storage_t0 = time.perf_counter()
        storage_rel_path, clean_orig_name = save_upload_file(file, content)
        abs_file_path = cls._resolve_storage_path(storage_rel_path)
        file_storage_ms = round((time.perf_counter() - storage_t0) * 1000.0, 2)

        # 4. Create initial document record in PostgreSQL (status='processing')
        doc = DocumentRepository.create_document(
            user_id=user_id,
            type_id=type_id,
            file_name=clean_orig_name,
            file_type=ext,
            file_path=storage_rel_path,
            status="processing",
            confidence_score=None,
        )
        doc_id = int(doc["document_id"])
        timings: dict[str, Any] = {
            "upload_started_at": upload_started_at,
            "file_storage_ms": file_storage_ms,
            "_pipeline_t0": pipeline_t0,
        }
        progress_store.init_document(doc_id, upload_started_at)
        progress_store.update_stage(
            doc_id,
            stage="file_saved",
            progress=20,
            message="File stored securely; starting PaddleOCR...",
            timings_update={"file_storage_ms": file_storage_ms},
        )
        logger.info(
            "[doc=%s] stage=file_saved elapsed_ms=%.2f size_bytes=%s",
            doc_id,
            file_storage_ms,
            len(content),
        )
        return {
            "doc": doc,
            "doc_id": doc_id,
            "abs_file_path": abs_file_path,
            "storage_rel_path": storage_rel_path,
            "clean_orig_name": clean_orig_name,
            "ext": ext,
            "business_id": business_id,
            "declared_type_id": type_id,
            "file_sha256": file_sha256,
            "file_size_bytes": len(content),
            "filename_dup_ids": filename_dup_ids,
            "sha256_dup_ids": sha256_dup_ids,
            "initial_mongo_warnings": [],
            "timings": timings,
        }

    @classmethod
    def _run_background_pipeline(cls, prep: dict[str, Any]) -> None:
        doc_id = prep["doc_id"]
        timings = dict(prep["timings"])
        timings.pop("_pipeline_t0", None)
        try:
            cls._run_pipeline_on_stored_document(
                doc=prep["doc"],
                doc_id=doc_id,
                abs_file_path=prep["abs_file_path"],
                storage_rel_path=prep["storage_rel_path"],
                clean_orig_name=prep["clean_orig_name"],
                ext=prep["ext"],
                business_id=prep["business_id"],
                declared_type_id=prep["declared_type_id"],
                file_sha256=prep["file_sha256"],
                file_size_bytes=prep["file_size_bytes"],
                filename_dup_ids=prep["filename_dup_ids"],
                sha256_dup_ids=prep["sha256_dup_ids"],
                initial_mongo_warnings=prep["initial_mongo_warnings"],
                timings=prep["timings"],
            )
        except HTTPException as exc:
            logger.error("[doc=%s] background pipeline HTTP error: %s", doc_id, exc.detail)
            progress_store.fail(doc_id, str(exc.detail), timings)
        except Exception as exc:
            logger.exception("[doc=%s] background pipeline unexpected error: %s", doc_id, exc)
            try:
                DocumentRepository.update_document(
                    document_id=doc_id,
                    status="failed",
                    confidence_score=0.0,
                )
            except Exception as db_exc:
                logger.error("[doc=%s] failed to update PostgreSQL status='failed': %s", doc_id, db_exc)
            try:
                MongoLogRepository.create_log(
                    document_id=doc_id,
                    model_id=1,
                    status="failed",
                    processing_time=0.0,
                    error_message=str(exc),
                    metadata={"stage": "background_pipeline", "timings": timings},
                )
            except Exception:
                pass
            progress_store.fail(doc_id, str(exc), timings)

    @classmethod
    def get_processing_status(cls, document_id: int) -> DocumentProcessingStatusResponse:
        tracked = progress_store.get(document_id)
        if tracked is not None:
            return DocumentProcessingStatusResponse(**tracked)

        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found",
            )
        doc_status = doc.get("status") or "pending"
        if doc_status == "processing":
            return DocumentProcessingStatusResponse(
                document_id=document_id,
                status="processing",
                stage="ocr",
                progress=45,
                message="Document is currently being processed...",
            )
        if doc_status == "failed":
            return DocumentProcessingStatusResponse(
                document_id=document_id,
                status="failed",
                stage="failed",
                progress=0,
                message="Document processing failed.",
                error="Processing failed. Check processing logs for details.",
            )
        return DocumentProcessingStatusResponse(
            document_id=document_id,
            status=doc_status,
            stage="completed",
            progress=100,
            message=f"Processing completed (status: {doc_status}).",
            result=DocumentUploadResponse(
                document_id=document_id,
                file_name=doc["file_name"],
                file_type=doc["file_type"],
                status=doc_status,
                upload_date=doc["upload_date"],
                message=f"Processed as '{doc.get('type_name') or 'unknown'}'.",
                type_id=doc.get("type_id"),
                type_name=doc.get("type_name"),
                confidence_score=float(doc["confidence_score"]) if doc.get("confidence_score") is not None else None,
                requires_human_review=(doc_status != "completed"),
            ),
        )

    @classmethod
    def _process_upload_sync(
        cls,
        file: UploadFile,
        content: bytes,
        user_id: int,
        business_id: int,
        type_id: int | None,
    ) -> DocumentUploadResponse:
        prep = cls._prepare_upload_sync(
            file=file,
            content=content,
            user_id=user_id,
            business_id=business_id,
            type_id=type_id,
        )
        return cls._run_pipeline_on_stored_document(
            doc=prep["doc"],
            doc_id=prep["doc_id"],
            abs_file_path=prep["abs_file_path"],
            storage_rel_path=prep["storage_rel_path"],
            clean_orig_name=prep["clean_orig_name"],
            ext=prep["ext"],
            business_id=prep["business_id"],
            declared_type_id=prep["declared_type_id"],
            file_sha256=prep["file_sha256"],
            file_size_bytes=prep["file_size_bytes"],
            filename_dup_ids=prep["filename_dup_ids"],
            sha256_dup_ids=prep["sha256_dup_ids"],
            initial_mongo_warnings=prep["initial_mongo_warnings"],
            timings=prep["timings"],
        )

    @classmethod
    def _prepare_reprocess(cls, document_id: int) -> dict[str, Any]:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise ValueError(f"Document {document_id} not found")

        storage_rel_path = doc.get("file_path") or ""
        abs_file_path = cls._resolve_storage_path(storage_rel_path)
        if not abs_file_path.exists():
            raise FileNotFoundError(f"Stored file missing on disk: {abs_file_path}")

        file_bytes = abs_file_path.read_bytes()
        DocumentRepository.update_document(document_id=document_id, status="processing")
        upload_started_at = _utc_iso()
        timings: dict[str, Any] = {
            "upload_started_at": upload_started_at,
            "file_storage_ms": 0.0,
            "_pipeline_t0": time.perf_counter(),
        }
        return {
            "doc": doc,
            "doc_id": document_id,
            "abs_file_path": abs_file_path,
            "storage_rel_path": storage_rel_path,
            "clean_orig_name": doc["file_name"],
            "ext": doc["file_type"],
            "business_id": int(doc.get("business_id") or 1),
            "declared_type_id": doc.get("type_id"),
            "file_sha256": compute_sha256(file_bytes),
            "file_size_bytes": len(file_bytes),
            "filename_dup_ids": [],
            "sha256_dup_ids": [],
            "initial_mongo_warnings": [],
            "timings": timings,
        }

    @classmethod
    def reprocess_document(cls, document_id: int) -> DocumentUploadResponse:
        """Run OCR, classification, extraction, and validation on an existing stored document."""
        prep = cls._prepare_reprocess(document_id)
        return cls._run_pipeline_on_stored_document(
            doc=prep["doc"],
            doc_id=prep["doc_id"],
            abs_file_path=prep["abs_file_path"],
            storage_rel_path=prep["storage_rel_path"],
            clean_orig_name=prep["clean_orig_name"],
            ext=prep["ext"],
            business_id=prep["business_id"],
            declared_type_id=prep["declared_type_id"],
            file_sha256=prep["file_sha256"],
            file_size_bytes=prep["file_size_bytes"],
            filename_dup_ids=[],
            sha256_dup_ids=[],
            initial_mongo_warnings=[],
            timings=prep["timings"],
        )

    @classmethod
    def reprocess_document_async(cls, document_id: int) -> DocumentUploadResponse:
        """Queue reprocessing of an existing stored document in the background."""
        prep = cls._prepare_reprocess(document_id)
        progress_store.init_document(document_id, prep["timings"]["upload_started_at"])
        progress_store.update_stage(
            document_id,
            stage="file_saved",
            progress=20,
            message="Reusing stored file; starting PaddleOCR reprocessing...",
            timings_update={"file_storage_ms": 0.0},
        )
        _PIPELINE_EXECUTOR.submit(cls._run_background_pipeline, prep)
        doc = prep["doc"]
        return DocumentUploadResponse(
            document_id=document_id,
            file_name=prep["clean_orig_name"],
            file_type=prep["ext"],
            status="processing",
            upload_date=doc["upload_date"],
            message="Document queued for reprocessing.",
            type_id=doc.get("type_id"),
            type_name=doc.get("type_name"),
            confidence_score=None,
            requires_human_review=True,
            stage_timings=prep["timings"],
        )

    @classmethod
    def _run_pipeline_on_stored_document(
        cls,
        *,
        doc: dict[str, Any],
        doc_id: int,
        abs_file_path: Path,
        storage_rel_path: str,
        clean_orig_name: str,
        ext: str,
        business_id: int,
        declared_type_id: int | None,
        file_sha256: str,
        file_size_bytes: int,
        filename_dup_ids: list[int],
        sha256_dup_ids: list[int],
        initial_mongo_warnings: list[str],
        timings: dict[str, Any] | None = None,
    ) -> DocumentUploadResponse:
        mongo_errors: list[str] = list(initial_mongo_warnings)
        stage_timings: dict[str, Any] = dict(timings or {})
        pipeline_t0 = float(stage_timings.pop("_pipeline_t0", time.perf_counter()))
        stage_timings.setdefault("upload_started_at", _utc_iso())

        # 5. OCR Stage
        ocr_started_at = _utc_iso()
        ocr_t0 = time.perf_counter()
        stage_timings["ocr_started_at"] = ocr_started_at
        progress_store.update_stage(
            doc_id,
            stage="ocr",
            progress=40,
            message="Running PaddleOCR text recognition...",
            timings_update={"ocr_started_at": ocr_started_at},
        )
        try:
            ocr_result = ocr_engine.process_file(abs_file_path, file_type=ext)
        except OCREngineError as exc:
            ocr_ms = round((time.perf_counter() - ocr_t0) * 1000.0, 2)
            stage_timings["ocr_completed_at"] = _utc_iso()
            stage_timings["ocr_ms"] = ocr_ms
            stage_timings["total_ms"] = round((time.perf_counter() - pipeline_t0) * 1000.0, 2)
            logger.error("[doc=%s] stage=ocr status=failed elapsed_ms=%.2f error=%s", doc_id, ocr_ms, exc)
            DocumentRepository.update_document(
                document_id=doc_id,
                status="failed",
                confidence_score=0.0,
            )
            try:
                MongoLogRepository.create_log(
                    document_id=doc_id,
                    model_id=1,
                    status="failed",
                    processing_time=ocr_ms,
                    error_message=str(exc),
                    metadata={
                        "model_name": "PaddleOCR",
                        "sha256": file_sha256,
                        "file_size_bytes": file_size_bytes,
                        "timings": stage_timings,
                    },
                )
            except Exception as mongo_exc:
                mongo_errors.append(f"processing_logs write failed: {mongo_exc}")

            fail_response = DocumentUploadResponse(
                document_id=doc_id,
                file_name=clean_orig_name,
                file_type=ext,
                status="failed",
                upload_date=doc["upload_date"],
                message=f"OCR processing failed: {exc}",
                type_id=declared_type_id,
                type_name=TYPE_ID_TO_NAME.get(declared_type_id) if declared_type_id else None,
                confidence_score=0.0,
                requires_human_review=True,
                validation_warnings=[
                    {
                        "code": "OCR_FAILED",
                        "severity": "error",
                        "field_name": None,
                        "message": str(exc),
                    }
                ],
                partial_failure_warning="; ".join(mongo_errors) if mongo_errors else None,
                stage_timings=stage_timings,
            )
            progress_store.complete(doc_id, fail_response, stage_timings)
            return fail_response

        ocr_ms = round((time.perf_counter() - ocr_t0) * 1000.0, 2)
        stage_timings["ocr_completed_at"] = _utc_iso()
        stage_timings["ocr_ms"] = ocr_ms
        logger.info(
            "[doc=%s] stage=ocr status=ok elapsed_ms=%.2f pages=%s words=%s blocks=%s",
            doc_id,
            ocr_ms,
            len(ocr_result.pages),
            ocr_result.word_count,
            ocr_result.block_count,
        )

        # 6. Document Classification Stage
        progress_store.update_stage(
            doc_id,
            stage="classification",
            progress=60,
            message="Classifying document category...",
            timings_update={"ocr_ms": ocr_ms, "ocr_completed_at": stage_timings["ocr_completed_at"]},
        )
        cls_start = time.perf_counter()
        classification: ClassificationResult = document_classifier.classify(
            ocr_result.full_text,
            ocr_confidence=ocr_result.average_confidence,
        )
        cls_elapsed_ms = round((time.perf_counter() - cls_start) * 1000.0, 2)
        stage_timings["classification_ms"] = cls_elapsed_ms

        # Resolve effective document type without hiding uncertainty
        extra_warnings: list[str] = []
        if classification.is_confident and classification.type_id is not None:
            effective_type_id: int | None = classification.type_id
            effective_doc_type = classification.document_type
            if declared_type_id is not None and declared_type_id != classification.type_id:
                declared_name = TYPE_ID_TO_NAME.get(declared_type_id, str(declared_type_id))
                extra_warnings.append(
                    f"Declared type '{declared_name}' differs from AI-classified type "
                    f"'{classification.document_type}' (confidence {classification.confidence:.2%})."
                )
        elif classification.type_id is not None:
            effective_type_id = classification.type_id
            effective_doc_type = classification.document_type
        else:
            # Unrecognized / unsupported document: never force a confident classification
            effective_type_id = None
            effective_doc_type = "unknown"

        # 7. Information Extraction Stage
        progress_store.update_stage(
            doc_id,
            stage="extraction",
            progress=72,
            message=f"Extracting structured fields ({effective_doc_type})...",
            timings_update={"classification_ms": cls_elapsed_ms},
        )
        ext_start = time.perf_counter()
        extraction = field_extraction_service.extract(
            ocr_result=ocr_result,
            document_type=effective_doc_type,
        )
        ext_elapsed_ms = round((time.perf_counter() - ext_start) * 1000.0, 2)
        stage_timings["extraction_ms"] = ext_elapsed_ms

        # Check business-scoped document number duplicates in PostgreSQL
        doc_num_dup_id: int | None = None
        doc_num_field: str | None = None
        doc_num_val: str | None = None
        num_field_by_type = {
            "invoice": "invoice_number",
            "purchase_order": "po_number",
            "delivery_challan": "challan_number",
        }
        if effective_doc_type in num_field_by_type:
            doc_num_field = num_field_by_type[effective_doc_type]
            doc_num_val = extraction.get_value(doc_num_field)
            if doc_num_val:
                doc_num_dup_id = TypedDocumentRepository.find_duplicate_number(
                    doc_type=effective_doc_type,
                    business_id=business_id,
                    doc_number=doc_num_val,
                    exclude_document_id=doc_id,
                )

        # 8. Domain Validation Stage
        progress_store.update_stage(
            doc_id,
            stage="validation",
            progress=82,
            message="Validating extracted fields and totals...",
            timings_update={"extraction_ms": ext_elapsed_ms},
        )
        val_start = time.perf_counter()
        validation = validation_service.validate(
            extraction=extraction,
            classification=classification,
            ocr_confidence=ocr_result.average_confidence,
            ocr_warnings=list(ocr_result.warnings) + extra_warnings,
            duplicate_flags={
                "sha256_duplicate_ids": [i for i in sha256_dup_ids if i != doc_id],
                "filename_duplicate_ids": [i for i in filename_dup_ids if i != doc_id],
                "doc_number_duplicate": doc_num_dup_id,
                "doc_number_field": doc_num_field,
                "doc_number_value": doc_num_val,
            },
        )
        val_elapsed_ms = round((time.perf_counter() - val_start) * 1000.0, 2)
        stage_timings["validation_ms"] = val_elapsed_ms

        # 9. Database Storage (PostgreSQL structured records first, then MongoDB raw/versioned docs)
        # Note: PostgreSQL and MongoDB do not share a distributed 2PC transaction; partial failures
        # in MongoDB are captured explicitly in partial_failure_warning.
        progress_store.update_stage(
            doc_id,
            stage="persisting_pg",
            progress=90,
            message="Saving structured records to PostgreSQL...",
            timings_update={"validation_ms": val_elapsed_ms},
        )
        pg_t0 = time.perf_counter()
        updated_doc = DocumentRepository.update_document(
            document_id=doc_id,
            type_id=effective_type_id,
            status=validation.recommended_status,
            confidence_score=validation.overall_confidence,
        )

        ExtractionRepository.replace_extracted_fields(
            document_id=doc_id,
            fields_list=[f.to_pg_dict() for f in extraction.fields],
        )

        if extraction.line_items:
            DocumentItemRepository.replace_document_items(
                document_id=doc_id,
                items=[it.to_dict() for it in extraction.line_items],
            )
        pg_ms = round((time.perf_counter() - pg_t0) * 1000.0, 2)
        stage_timings["pg_persistence_ms"] = pg_ms

        # Build comprehensive JSON payload for MongoDB audit/version collections
        progress_store.update_stage(
            doc_id,
            stage="persisting_mongo",
            progress=95,
            message="Saving OCR output and version snapshot to MongoDB...",
            timings_update={"pg_persistence_ms": pg_ms},
        )
        mongo_t0 = time.perf_counter()
        full_extraction_payload: dict[str, Any] = {
            **extraction.structured_json,
            "classification": classification.to_dict(),
            "validation": validation.to_dict(),
            "validation_warnings": [w.to_dict() for w in validation.warnings],
            "ocr_summary": {
                "pages": len(ocr_result.pages),
                "word_count": ocr_result.word_count,
                "block_count": ocr_result.block_count,
                "average_confidence": ocr_result.average_confidence,
                "processing_time_ms": ocr_result.processing_time_ms,
            },
            "stage_timings": stage_timings,
        }

        # MongoDB writes (explicit partial-failure capture per collection)
        try:
            MongoOCRRepository.upsert_ocr_result(
                document_id=doc_id,
                pages=[p.to_mongo_dict() for p in ocr_result.pages],
            )
        except Exception as exc:
            mongo_errors.append(f"ocr_results write failed: {exc}")

        try:
            MongoExtractionRepository.upsert_extraction(
                document_id=doc_id,
                model_id=3,
                document_type=effective_doc_type,
                fields=full_extraction_payload,
            )
        except Exception as exc:
            mongo_errors.append(f"extraction_results write failed: {exc}")

        try:
            MongoVersionRepository.create_version(
                document_id=doc_id,
                file_path=storage_rel_path,
                ocr_text=ocr_result.full_text,
                extracted_json=full_extraction_payload,
            )
        except Exception as exc:
            mongo_errors.append(f"document_versions write failed: {exc}")

        mongo_ms = round((time.perf_counter() - mongo_t0) * 1000.0, 2)
        stage_timings["mongo_persistence_ms"] = mongo_ms
        total_ms = round((time.perf_counter() - pipeline_t0) * 1000.0, 2)
        stage_timings["total_ms"] = total_ms

        # Log individual pipeline stages in MongoDB processing_logs
        stage_logs = [
            (
                1,
                "completed" if ocr_result.block_count > 0 else "partial",
                ocr_result.processing_time_ms,
                None if ocr_result.block_count > 0 else "OCR completed with 0 detected text blocks",
                {
                    "model_name": ocr_result.model_name,
                    "model_version": ocr_result.model_version,
                    "pages": len(ocr_result.pages),
                    "words_detected": ocr_result.word_count,
                    "blocks_detected": ocr_result.block_count,
                    "average_confidence": ocr_result.average_confidence,
                    "sha256": file_sha256,
                    "file_size_bytes": file_size_bytes,
                    "timings": stage_timings,
                },
            ),
            (
                2,
                "completed" if classification.is_confident else "partial",
                cls_elapsed_ms,
                classification.reason,
                {
                    "model_name": classification.classifier_name,
                    "predicted_class": effective_doc_type,
                    "score": classification.confidence,
                    "matched_keywords": classification.matched_keywords,
                },
            ),
            (
                3,
                "completed" if not validation.requires_human_review else "partial",
                ext_elapsed_ms,
                "; ".join(w.message for w in validation.warnings[:3]) if validation.warnings else None,
                {
                    "model_name": "FieldExtractor",
                    "fields_count": len(extraction.fields),
                    "line_items_count": len(extraction.line_items),
                    "warnings_count": len(validation.warnings),
                    "requires_human_review": validation.requires_human_review,
                },
            ),
        ]
        for model_id, st, elapsed, err_msg, meta in stage_logs:
            try:
                MongoLogRepository.create_log(
                    document_id=doc_id,
                    model_id=model_id,
                    status=st,
                    processing_time=elapsed,
                    error_message=err_msg,
                    metadata=meta,
                )
            except Exception as exc:
                mongo_errors.append(f"processing_logs (model {model_id}) write failed: {exc}")

        logger.info(
            "[doc=%s] pipeline=completed total_ms=%.2f ocr_ms=%.2f cls_ms=%.2f ext_ms=%.2f val_ms=%.2f pg_ms=%.2f mongo_ms=%.2f type=%s fields=%s items=%s",
            doc_id,
            total_ms,
            ocr_ms,
            cls_elapsed_ms,
            ext_elapsed_ms,
            val_elapsed_ms,
            pg_ms,
            mongo_ms,
            effective_doc_type,
            len(extraction.fields),
            len(extraction.line_items),
        )

        if mongo_errors:
            logger.warning(
                "Partial failure for document %s: PostgreSQL committed, MongoDB had errors: %s",
                doc_id,
                mongo_errors,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    f"Document {doc_id} was processed and saved in PostgreSQL, but one or more "
                    f"MongoDB persistence steps failed: {'; '.join(mongo_errors)}. "
                    "The document remains available for recovery after MongoDB is restored."
                ),
            )

        status_msg = (
            f"Processed as '{effective_doc_type}' ({validation.overall_confidence:.0%} confidence). "
            + (
                f"Flagged for human review ({len(validation.warnings)} warning(s))."
                if validation.requires_human_review
                else "Validation passed cleanly."
            )
        )
        response = DocumentUploadResponse(
            document_id=doc_id,
            file_name=clean_orig_name,
            file_type=ext,
            status=(updated_doc or doc)["status"],
            upload_date=doc["upload_date"],
            message=status_msg,
            type_id=effective_type_id,
            type_name=effective_doc_type,
            confidence_score=validation.overall_confidence,
            requires_human_review=validation.requires_human_review,
            ocr_word_count=ocr_result.word_count,
            validation_warnings=[w.to_dict() for w in validation.warnings],
            partial_failure_warning=None,
            stage_timings=stage_timings,
        )
        progress_store.complete(doc_id, response, stage_timings)
        return response


pipeline_service = DocumentProcessingPipeline()
