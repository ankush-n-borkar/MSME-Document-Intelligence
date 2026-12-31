"""
Pipeline & Dual-Database Partial-Failure Integration Tests.
Verifies pipeline orchestration, Quotation/Receipt extraction, GSTIN & duplicate validation,
and explicit handling of MongoDB partial failures after PostgreSQL persistence.
"""

from __future__ import annotations

import io
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw
from starlette.datastructures import UploadFile

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.classification_service import document_classifier
from app.services.field_extraction_service import field_extraction_service
from app.services.pipeline_service import pipeline_service
from app.services.validation_service import validation_service


def test_quotation_and_receipt_extract_present_fields():
    quotation_text = (
        "PRICE QUOTATION\n"
        "Supplier: Global Electronics Supply\n"
        "Quote No: QT-2026-0911\n"
        "Date: 18-09-2026\n"
        "Valid Until: 18-10-2026\n"
        "USB 3.0 Hub 4-Port  50  pcs  700.00  35000.00\n"
        "Estimated Total: 35000.00"
    )
    q_cls = document_classifier.classify(quotation_text, 0.94)
    assert q_cls.document_type == "quotation"
    assert q_cls.type_id == 4
    q_ext = field_extraction_service.extract(quotation_text, q_cls.document_type)
    q_map = {f.field_name: f.field_value for f in q_ext.fields}
    assert q_map.get("quotation_number") == "QT-2026-0911"
    assert q_map.get("quotation_date") == "2026-09-18"
    assert q_map.get("valid_until") == "2026-10-18"
    assert float(q_map.get("estimated_amount", 0)) == pytest.approx(35000.0)

    receipt_text = (
        "PAYMENT RECEIPT\n"
        "Receipt No: REC-TCI-2026-01\n"
        "Payment Date: 01-10-2026\n"
        "Received with thanks from Sharma Electronics Pvt Ltd\n"
        "Payment Mode: NEFT\n"
        "UTR: HDFCN26274011223\n"
        "Amount Received: 26845.00"
    )
    r_cls = document_classifier.classify(receipt_text, 0.92)
    assert r_cls.document_type == "receipt"
    assert r_cls.type_id == 5
    r_ext = field_extraction_service.extract(receipt_text, r_cls.document_type)
    r_map = {f.field_name: f.field_value for f in r_ext.fields}
    assert r_map.get("receipt_number") == "REC-TCI-2026-01"
    assert r_map.get("receipt_date") == "2026-10-01"
    assert r_map.get("payment_mode") == "NEFT"
    assert r_map.get("transaction_ref") == "HDFCN26274011223"
    assert float(r_map.get("amount_paid", 0)) == pytest.approx(26845.0)


def test_gstin_and_date_validation_flags_review():
    bad_invoice_text = (
        "TAX INVOICE\n"
        "Supplier: Demo Vendor\n"
        "GSTIN: 07INVALIDGST12\n"
        "Invoice No: INV-999\n"
        "Invoice Date: 2026-10-15\n"
        "Due Date: 2026-10-01\n"
        "Total Amount: 1000.00"
    )
    cls_res = document_classifier.classify(bad_invoice_text, 0.95)
    ext_res = field_extraction_service.extract(bad_invoice_text, cls_res.document_type)
    val_res = validation_service.validate(ext_res, cls_res, 0.95)
    codes = {w.code for w in val_res.warnings}
    assert "INVALID_GSTIN_FORMAT" in codes
    assert "DATE_ORDER_INCONSISTENT" in codes
    assert val_res.requires_human_review is True
    assert val_res.recommended_status == "pending"


def test_duplicate_upload_is_rejected_before_processing():
    from fastapi import HTTPException

    with (
        patch("app.services.pipeline_service.MongoLogRepository.find_document_ids_by_sha256", return_value=[17]),
        patch("app.services.pipeline_service.DocumentRepository.filter_active_document_ids", return_value=[17]),
        patch("app.services.pipeline_service.DocumentRepository.has_archive_columns", return_value=True),
    ):
        with pytest.raises(HTTPException) as exc:
            pipeline_service._check_duplicate_hash("same-file-hash")
    assert exc.value.status_code == 409
    assert "17" in exc.value.detail


def test_duplicate_check_fails_closed_when_mongodb_is_unavailable():
    from fastapi import HTTPException

    with patch("app.services.pipeline_service.MongoLogRepository.find_document_ids_by_sha256", side_effect=RuntimeError("offline")):
        with pytest.raises(HTTPException) as exc:
            pipeline_service._check_duplicate_hash("same-file-hash")
    assert exc.value.status_code == 503
    assert "no file was stored" in exc.value.detail


def test_mongo_sequence_avoids_count_collision():
    from unittest.mock import MagicMock
    from app.repositories.mongodb import connection as mongo_conn

    fake_counters = MagicMock()
    fake_counters.find_one.side_effect = [None, {"_id": "document_versions", "seq": 26}]
    fake_counters.find_one_and_update.side_effect = [{"seq": 26}, {"seq": 27}]
    fake_source = MagicMock()
    fake_source.find_one.return_value = {"version_id": 25}
    fake_db = {"counters": fake_counters, "document_versions": fake_source}

    with patch.object(mongo_conn, "get_mongo_db", return_value=fake_db):
        first = mongo_conn.get_next_sequence("document_versions", "document_versions", "version_id")
        second = mongo_conn.get_next_sequence("document_versions", "document_versions", "version_id")

    assert (first, second) == (26, 27)
    fake_counters.update_one.assert_called_once_with(
        {"_id": "document_versions"},
        {"$setOnInsert": {"seq": 25}},
        upsert=True,
    )


def test_process_upload_offloads_to_threadpool():
    import asyncio
    from unittest.mock import AsyncMock

    upload = UploadFile(filename="inv.pdf", file=io.BytesIO(b"%PDF-1.4\n%fake"))
    sentinel = object()
    with patch("app.services.pipeline_service.run_in_threadpool", new=AsyncMock(return_value=sentinel)) as mock_pool:
        result = asyncio.run(pipeline_service.process_upload(upload, user_id=1, business_id=1, type_id=None))

    assert result is sentinel
    mock_pool.assert_awaited_once()


def test_async_upload_and_status_tracking_completes_with_stage_timings():
    import asyncio
    from datetime import datetime, timezone
    from app.services.pipeline_service import progress_store

    upload = UploadFile(filename="inv.pdf", file=io.BytesIO(b"%PDF-1.4\n%invoice-bytes"))
    now = datetime.now(timezone.utc)
    fake_doc = {
        "document_id": 901,
        "user_id": 1,
        "type_id": None,
        "file_name": "inv.pdf",
        "file_type": "pdf",
        "upload_date": now,
        "status": "processing",
        "confidence_score": None,
        "file_path": "storage/uploads/inv.pdf",
    }

    with (
        patch("app.services.pipeline_service.validate_file", return_value="pdf"),
        patch("app.services.pipeline_service.DocumentRepository.check_duplicate_by_filename", return_value=[]),
        patch("app.services.pipeline_service.MongoLogRepository.find_document_ids_by_sha256", return_value=[]),
        patch("app.services.pipeline_service.save_upload_file", return_value=("storage/uploads/inv.pdf", "inv.pdf")),
        patch("app.services.pipeline_service.DocumentRepository.create_document", return_value=fake_doc),
        patch("app.services.pipeline_service._PIPELINE_EXECUTOR.submit") as mock_submit,
    ):
        resp = asyncio.run(pipeline_service.process_upload_async(upload, user_id=1, business_id=1, type_id=None))

    assert resp.document_id == 901
    assert resp.status == "processing"
    assert resp.stage_timings is not None
    assert "file_storage_ms" in resp.stage_timings
    mock_submit.assert_called_once()

    status_resp = pipeline_service.get_processing_status(901)
    assert status_resp.document_id == 901
    assert status_resp.stage == "file_saved"
    assert status_resp.progress == 20
    progress_store._entries.pop(901, None)


def test_background_pipeline_failure_sets_failed_status_without_hanging():
    from datetime import datetime, timezone
    from app.services.pipeline_service import progress_store

    now = datetime.now(timezone.utc)
    prep = {
        "doc": {
            "document_id": 902,
            "user_id": 1,
            "type_id": None,
            "file_name": "bad.pdf",
            "file_type": "pdf",
            "upload_date": now,
            "status": "processing",
        },
        "doc_id": 902,
        "abs_file_path": Path("bad.pdf"),
        "storage_rel_path": "storage/uploads/bad.pdf",
        "clean_orig_name": "bad.pdf",
        "ext": "pdf",
        "business_id": 1,
        "declared_type_id": None,
        "file_sha256": "abc123",
        "file_size_bytes": 100,
        "filename_dup_ids": [],
        "sha256_dup_ids": [],
        "initial_mongo_warnings": [],
        "timings": {"upload_started_at": "2026-12-31T00:00:00Z", "file_storage_ms": 1.2},
    }

    with (
        patch("app.services.pipeline_service.DocumentProcessingPipeline._run_pipeline_on_stored_document", side_effect=RuntimeError("DB timeout")),
        patch("app.services.pipeline_service.DocumentRepository.update_document") as mock_update,
        patch("app.services.pipeline_service.MongoLogRepository.create_log"),
    ):
        pipeline_service._run_background_pipeline(prep)

    mock_update.assert_called_once_with(document_id=902, status="failed", confidence_score=0.0)
    status_resp = pipeline_service.get_processing_status(902)
    assert status_resp.status == "failed"
    assert status_resp.stage == "failed"
    assert status_resp.progress == 0
    assert "DB timeout" in (status_resp.error or "")
    progress_store._entries.pop(902, None)


def test_review_and_update_extractions_preserves_line_items():
    from app.services.extraction_service import ExtractionService
    from app.schemas.extraction import ExtractionReviewRequest, ExtractedFieldUpdate

    captured_version = {}

    def fake_create_version(**kwargs):
        captured_version.update(kwargs)
        return kwargs

    with (
        patch("app.services.extraction_service.DocumentRepository.get_document_by_id", return_value={
            "document_id": 22, "type_name": "invoice", "file_path": "storage/uploads/sample.pdf",
        }),
        patch("app.services.extraction_service.ExtractionRepository.replace_extracted_fields", return_value=[
            {"field_id": 1, "document_id": 22, "field_name": "total_amount", "field_value": "93.50", "confidence_score": 1.0}
        ]),
        patch("app.services.extraction_service.DocumentRepository.update_document"),
        patch("app.services.extraction_service.MongoVersionRepository.get_latest_version", return_value={
            "ocr_text": "Invoice INV-3337",
            "extracted_json": {"line_items": [{"description": "Web Design", "quantity": 1, "unit_price": 85.0}]},
        }),
        patch("app.services.extraction_service.DocumentItemRepository.get_items_by_document", return_value=[]),
        patch("app.services.extraction_service.MongoVersionRepository.create_version", side_effect=fake_create_version),
        patch("app.services.extraction_service.MongoExtractionRepository.upsert_extraction"),
    ):
        ExtractionService.review_and_update_extractions(
            22,
            ExtractionReviewRequest(
                fields=[ExtractedFieldUpdate(field_name="total_amount", field_value="93.50", confidence_score=1.0)],
                create_new_version=True,
                comment="Verified total",
            ),
        )

    assert captured_version["extracted_json"]["line_items"] == [
        {"description": "Web Design", "quantity": 1, "unit_price": 85.0}
    ]


