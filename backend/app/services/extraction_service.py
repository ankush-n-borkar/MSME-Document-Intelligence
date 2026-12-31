from fastapi import HTTPException, status
import psycopg
from app.repositories.postgresql.document_repo import DocumentRepository
from app.repositories.postgresql.document_item_repo import DocumentItemRepository
from app.repositories.postgresql.extraction_repo import ExtractionRepository
from app.repositories.postgresql.typed_document_repo import TypedDocumentRepository
from app.repositories.mongodb.version_repo import MongoVersionRepository
from app.repositories.mongodb.log_repo import MongoLogRepository
from app.repositories.mongodb.extraction_repo import MongoExtractionRepository
from app.schemas.extraction import (
    ExtractionListResponse,
    ExtractedFieldItem,
    ExtractionReviewRequest,
    DocumentDecisionRequest
)
from app.services.classification_service import ClassificationResult, DOCUMENT_TYPE_IDS
from app.services.field_extraction_service import ExtractedFieldCandidate, FieldExtractionResult
from app.services.validation_service import validation_service


class ExtractionService:
    @staticmethod
    def _mongo_failure(action: str, exc: Exception) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"{action} was saved in PostgreSQL, but MongoDB persistence failed: {exc}. "
                "The operation may be retried after MongoDB is available."
            ),
        )

    @staticmethod
    def get_extractions(document_id: int) -> ExtractionListResponse:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found"
            )

        # 1. Normalized relational fields & raw line items from PostgreSQL
        pg_fields = ExtractionRepository.get_fields_by_document(document_id)
        field_items = [ExtractedFieldItem(**f) for f in pg_fields]
        pg_items = DocumentItemRepository.get_items_by_document(document_id)

        # 2. Raw OCR & JSON (including validation warnings) from MongoDB
        raw_ocr = None
        structured_json = None
        validation_warnings: list[dict] = []
        try:
            latest_version = MongoVersionRepository.get_latest_version(document_id)
            mongo_extract = MongoExtractionRepository.get_by_document(document_id)
            if latest_version:
                raw_ocr = latest_version.get("ocr_text")
                structured_json = latest_version.get("extracted_json")
            elif mongo_extract:
                structured_json = mongo_extract.get("fields")

            if isinstance(structured_json, dict):
                validation_warnings = structured_json.get("validation_warnings") or []
            if not validation_warnings and mongo_extract and isinstance(mongo_extract.get("fields"), dict):
                validation_warnings = mongo_extract["fields"].get("validation_warnings") or []
        except Exception as exc:
            raise ExtractionService._mongo_failure("Loading OCR and extraction details", exc) from exc

        line_items = [
            {
                "document_item_id": item.get("document_item_id"),
                "product_id": item.get("product_id"),
                "product_name": item.get("product_name"),
                "description": item.get("description"),
                "quantity": float(item["quantity"]) if item.get("quantity") is not None else None,
                "unit_price": float(item["unit_price"]) if item.get("unit_price") is not None else None,
                "tax_amount": float(item.get("tax_amount") or 0),
                "discount": float(item.get("discount") or 0),
            }
            for item in pg_items
        ]
        if not line_items and isinstance(structured_json, dict):
            line_items = structured_json.get("line_items") or []

        return ExtractionListResponse(
            document_id=document_id,
            fields=field_items,
            raw_ocr_text=raw_ocr,
            structured_json=structured_json,
            validation_warnings=validation_warnings,
            line_items=line_items,
        )

    @staticmethod
    def review_and_update_extractions(
        document_id: int,
        review: ExtractionReviewRequest
    ) -> ExtractionListResponse:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found"
            )

        # 1. Replace structured fields in PostgreSQL
        fields_payload = [
            {
                "field_name": f.field_name,
                "field_value": f.field_value,
                "confidence_score": f.confidence_score or 1.0
            }
            for f in review.fields
        ]
        updated_rows = ExtractionRepository.replace_extracted_fields(document_id, fields_payload)

        # 2. Re-run domain validation on user-corrected fields
        doc_type = doc.get("type_name") or "unknown"
        candidates = [
            ExtractedFieldCandidate(
                field_name=f.field_name,
                field_value=f.field_value,
                confidence_score=f.confidence_score or 1.0,
            )
            for f in review.fields
        ]
        revalidated = validation_service.validate(
            extraction=FieldExtractionResult(document_type=doc_type, fields=candidates),
            classification=ClassificationResult(
                document_type=doc_type,
                type_id=DOCUMENT_TYPE_IDS.get(doc_type),
                confidence=1.0 if doc_type in DOCUMENT_TYPE_IDS else 0.0,
                is_confident=doc_type in DOCUMENT_TYPE_IDS,
            ),
            ocr_confidence=1.0,
        )
        warnings_dicts = [w.to_dict() for w in revalidated.warnings]

        # 3. Update document overall confidence score in PostgreSQL
        DocumentRepository.update_document(
            document_id=document_id,
            confidence_score=1.0000
        )

        # 4. Create a new revision snapshot in MongoDB document_versions & update extraction_results
        raw_ocr = ""
        extracted_dict: dict = {}
        if review.create_new_version:
            try:
                latest = MongoVersionRepository.get_latest_version(document_id)
                raw_ocr = latest.get("ocr_text", "") if latest else ""

                # Preserve existing line_items from PostgreSQL or prior MongoDB snapshot
                preserved_items = [
                    {
                        "document_item_id": item.get("document_item_id"),
                        "product_id": item.get("product_id"),
                        "product_name": item.get("product_name"),
                        "description": item.get("description"),
                        "quantity": float(item["quantity"]) if item.get("quantity") is not None else None,
                        "unit_price": float(item["unit_price"]) if item.get("unit_price") is not None else None,
                        "tax_amount": float(item.get("tax_amount") or 0),
                        "discount": float(item.get("discount") or 0),
                    }
                    for item in DocumentItemRepository.get_items_by_document(document_id)
                ]
                if not preserved_items and latest and isinstance(latest.get("extracted_json"), dict):
                    preserved_items = latest["extracted_json"].get("line_items") or []

                extracted_dict = {
                    "document_type": doc_type,
                    "flat_fields": {f.field_name: f.field_value for f in review.fields},
                    "fields": {
                        f.field_name: {"value": f.field_value, "confidence": f.confidence_score or 1.0}
                        for f in review.fields
                    },
                    "line_items": preserved_items,
                    "validation": revalidated.to_dict(),
                    "validation_warnings": warnings_dicts,
                    "user_reviewed": True,
                }
                if review.comment:
                    extracted_dict["review_comment"] = review.comment

                MongoVersionRepository.create_version(
                    document_id=document_id,
                    file_path=doc.get("file_path") or "",
                    ocr_text=raw_ocr,
                    extracted_json=extracted_dict
                )
                MongoExtractionRepository.upsert_extraction(
                    document_id=document_id,
                    model_id=3,
                    document_type=doc_type,
                    fields=extracted_dict,
                )
            except Exception as exc:
                raise ExtractionService._mongo_failure("Saving corrected extraction data", exc) from exc

        return ExtractionListResponse(
            document_id=document_id,
            fields=[ExtractedFieldItem(**r) for r in updated_rows],
            raw_ocr_text=raw_ocr or None,
            structured_json=extracted_dict or None,
            validation_warnings=warnings_dicts,
        )

    @staticmethod
    def approve_document(document_id: int, decision: DocumentDecisionRequest) -> dict:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found"
            )

        # Promote confirmed invoice / purchase_order / delivery_challan records into PostgreSQL typed tables
        promoted_record = None
        doc_type = doc.get("type_name") or ""
        if doc_type in {"invoice", "purchase_order", "delivery_challan"}:
            pg_fields = ExtractionRepository.get_fields_by_document(document_id)
            fields_map = {row["field_name"]: row["field_value"] for row in pg_fields if row.get("field_value") is not None}
            items = DocumentItemRepository.get_items_by_document(document_id)
            if not items:
                try:
                    mongo_ext = MongoExtractionRepository.get_by_document(document_id)
                    raw_items = (mongo_ext or {}).get("fields", {}).get("line_items") or []
                    if not raw_items:
                        latest_ver = MongoVersionRepository.get_latest_version(document_id)
                        raw_items = (latest_ver or {}).get("extracted_json", {}).get("line_items") or []
                    if raw_items:
                        items = DocumentItemRepository.replace_document_items(document_id, raw_items)
                except Exception:
                    pass
            try:
                promoted_record = TypedDocumentRepository.promote_approved_document(
                    document_id=document_id,
                    business_id=int(doc.get("business_id") or 1),
                    doc_type=doc_type,
                    fields_map=fields_map,
                    items=items,
                )
            except psycopg.errors.UniqueViolation as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cannot approve document {document_id}: duplicate business document number conflict ({exc}).",
                ) from exc
            except (psycopg.errors.CheckViolation, psycopg.errors.InvalidTextRepresentation, ValueError) as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Cannot approve document {document_id}: invalid field value for structured persistence ({exc}).",
                ) from exc

        DocumentRepository.update_document(
            document_id=document_id,
            status="completed"
        )

        try:
            MongoLogRepository.create_log(
                document_id=document_id,
                model_id=3,
                status="completed",
                processing_time=0.0,
                error_message=None,
                metadata={
                    "action": "human_approved",
                    "comment": decision.comment,
                    "promoted_record": promoted_record,
                }
            )
        except Exception as exc:
            raise ExtractionService._mongo_failure("Approving the document", exc) from exc

        return {
            "success": True,
            "document_id": document_id,
            "status": "completed",
            "promoted_record": promoted_record,
            "message": "Document approved successfully."
        }

    @staticmethod
    def reject_document(document_id: int, decision: DocumentDecisionRequest) -> dict:
        doc = DocumentRepository.get_document_by_id(document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found"
            )

        DocumentRepository.update_document(
            document_id=document_id,
            status="failed"
        )

        try:
            MongoLogRepository.create_log(
                document_id=document_id,
                model_id=3,
                status="failed",
                processing_time=0.0,
                error_message=decision.reason or "Document rejected during human verification",
                metadata={"action": "human_rejected", "comment": decision.comment}
            )
        except Exception as exc:
            raise ExtractionService._mongo_failure("Rejecting the document", exc) from exc

        return {
            "success": True,
            "document_id": document_id,
            "status": "failed",
            "message": "Document marked as rejected / failed."
        }
