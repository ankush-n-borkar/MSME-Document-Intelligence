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

    with patch("app.services.pipeline_service.MongoLogRepository.find_document_ids_by_sha256", return_value=[17]):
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


