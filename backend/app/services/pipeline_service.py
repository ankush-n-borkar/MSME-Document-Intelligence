"""
End-to-End Document Processing Pipeline Service.
Stage sequence:
Upload -> File Validation -> Duplicate Checking -> Secure Storage -> OCR ->
Document Classification -> Information Extraction -> Validation -> Dual-DB Persistence -> Human Review.

Explicitly handles partial failures between PostgreSQL (structured source of truth)
and MongoDB (OCR output, raw JSON, versions, logs) without claiming cross-database atomicity.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from app.core.config import ROOT_DIR, settings
from app.repositories.mongodb.extraction_repo import MongoExtractionRepository
from app.repositories.mongodb.log_repo import MongoLogRepository
from app.repositories.mongodb.ocr_repo import MongoOCRRepository
from app.repositories.mongodb.version_repo import MongoVersionRepository
from app.repositories.postgresql.document_item_repo import DocumentItemRepository
from app.repositories.postgresql.document_repo import DocumentRepository
from app.repositories.postgresql.extraction_repo import ExtractionRepository
from app.repositories.postgresql.typed_document_repo import TypedDocumentRepository
from app.schemas.document import DocumentUploadResponse
from app.services.classification_service import DOCUMENT_TYPE_IDS, ClassificationResult, document_classifier
from app.services.field_extraction_service import field_extraction_service
from app.services.ocr.ocr_engine import OCREngineError, ocr_engine
from app.services.validation_service import ValidationWarning, validation_service
from app.utils.file_storage import save_upload_file, validate_file
from app.utils.hashing import compute_sha256

logger = logging.getLogger(__name__)

TYPE_ID_TO_NAME: dict[int, str] = {v: k for k, v in DOCUMENT_TYPE_IDS.items()}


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
            ids = ", ".join(str(document_id) for document_id in existing_ids)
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
    def _process_upload_sync(
        cls,
        file: UploadFile,
        content: bytes,
        user_id: int,
        business_id: int,
        type_id: int | None,
    ) -> DocumentUploadResponse:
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
        storage_rel_path, clean_orig_name = save_upload_file(file, content)
        abs_file_path = cls._resolve_storage_path(storage_rel_path)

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

        return cls._run_pipeline_on_stored_document(
            doc=doc,
            doc_id=doc_id,
            abs_file_path=abs_file_path,
            storage_rel_path=storage_rel_path,
            clean_orig_name=clean_orig_name,
            ext=ext,
            business_id=business_id,
            declared_type_id=type_id,
            file_sha256=file_sha256,
            file_size_bytes=len(content),
            filename_dup_ids=filename_dup_ids,
            sha256_dup_ids=sha256_dup_ids,
            initial_mongo_warnings=[],
        )

    @classmethod
    def reprocess_document(cls, document_id: int) -> DocumentUploadResponse:
        """Run OCR, classification, extraction, and validation on an existing stored document."""
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise ValueError(f"Document {document_id} not found")

        storage_rel_path = doc.get("file_path") or ""
        abs_file_path = cls._resolve_storage_path(storage_rel_path)
        if not abs_file_path.exists():
            raise FileNotFoundError(f"Stored file missing on disk: {abs_file_path}")

        file_bytes = abs_file_path.read_bytes()
        DocumentRepository.update_document(document_id=document_id, status="processing")

        return cls._run_pipeline_on_stored_document(
            doc=doc,
            doc_id=document_id,
            abs_file_path=abs_file_path,
            storage_rel_path=storage_rel_path,
            clean_orig_name=doc["file_name"],
            ext=doc["file_type"],
            business_id=int(doc.get("business_id") or 1),
            declared_type_id=doc.get("type_id"),
            file_sha256=compute_sha256(file_bytes),
            file_size_bytes=len(file_bytes),
            filename_dup_ids=[],
            sha256_dup_ids=[],
            initial_mongo_warnings=[],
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
    ) -> DocumentUploadResponse:
        mongo_errors: list[str] = list(initial_mongo_warnings)

        # 5. OCR Stage
        try:
            ocr_result = ocr_engine.process_file(abs_file_path, file_type=ext)
        except OCREngineError as exc:
            logger.error("OCR stage failed for document %s: %s", doc_id, exc)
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
                    processing_time=0.0,
                    error_message=str(exc),
                    metadata={
                        "model_name": "PaddleOCR",
                        "sha256": file_sha256,
                        "file_size_bytes": file_size_bytes,
                    },
                )
            except Exception as mongo_exc:
                mongo_errors.append(f"processing_logs write failed: {mongo_exc}")

            return DocumentUploadResponse(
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
            )

        # 6. Document Classification Stage
        cls_start = time.perf_counter()
        classification: ClassificationResult = document_classifier.classify(
            ocr_result.full_text,
            ocr_confidence=ocr_result.average_confidence,
        )
        cls_elapsed_ms = round((time.perf_counter() - cls_start) * 1000.0, 2)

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
        ext_start = time.perf_counter()
        extraction = field_extraction_service.extract(
            ocr_result=ocr_result,
            document_type=effective_doc_type,
        )
        ext_elapsed_ms = round((time.perf_counter() - ext_start) * 1000.0, 2)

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

        # 9. Database Storage (PostgreSQL structured records first, then MongoDB raw/versioned docs)
        # Note: PostgreSQL and MongoDB do not share a distributed 2PC transaction; partial failures
        # in MongoDB are captured explicitly in partial_failure_warning.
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

        # Build comprehensive JSON payload for MongoDB audit/version collections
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
        return DocumentUploadResponse(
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
        )


pipeline_service = DocumentProcessingPipeline()
