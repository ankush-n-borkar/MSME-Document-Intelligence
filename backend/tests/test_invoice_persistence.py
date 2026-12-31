"""
Regression tests for invoice supplier extraction, table line-item extraction,
business-scoped supplier matching, idempotent approval, and invoice_item persistence.
"""

from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.repositories.postgresql.typed_document_repo import TypedDocumentRepository
from app.schemas.extraction import DocumentDecisionRequest, ExtractedFieldUpdate, ExtractionReviewRequest
from app.services.classification_service import document_classifier
from app.services.extraction_service import ExtractionService
from app.services.field_extraction_service import field_extraction_service


SAMPLE_WORDPRESS_INVOICE_TEXT = """Invoice
Payment is due within 30 days from date of invoice. Late payment is subject to fees of 5% per month.
Thanks for choosing DEMO - Sliced Invoices | admin@slicedinvoices.com
Page 1/1
From:
DEMO - Sliced Invoices
Suite 5A-1204
123 Somewhere Street
Your City AZ 12345
admin@slicedinvoices.com
Invoice Number INV-3337
Order Number 12345
Invoice Date January 25, 2016
Due Date January 31, 2016
Total Due $93.50
To:
Test Business
123 Somewhere St
Melbourne, VIC 3000
test@test.com
Hrs/Qty Service Rate/Price Adjust Sub Total
1.00 Web Design This is a sample description... $85.00 0.00% $85.00
Sub Total $85.00
Tax $8.50
Total $93.50
ANZ Bank
ACC # 1234 1234
BSB # 4321 432 Paid
"""


def test_wordpress_sample_invoice_extracts_supplier_tax_and_line_item():
    cls_res = document_classifier.classify(SAMPLE_WORDPRESS_INVOICE_TEXT, 0.96)
    assert cls_res.document_type == "invoice"
    assert cls_res.is_confident is True

    ext_res = field_extraction_service.extract(SAMPLE_WORDPRESS_INVOICE_TEXT, "invoice")
    fmap = {f.field_name: f.field_value for f in ext_res.fields}

    assert fmap.get("supplier_name") == "DEMO - Sliced Invoices"
    assert fmap.get("invoice_number") == "INV-3337"
    assert fmap.get("invoice_date") == "2016-01-25"
    assert fmap.get("due_date") == "2016-01-31"
    assert fmap.get("subtotal_amount") == "85.00"
    assert fmap.get("tax_amount") == "8.50"
    assert fmap.get("total_amount") == "93.50"

    assert len(ext_res.line_items) == 1
    item = ext_res.line_items[0]
    assert "Web Design" in item.description
    assert item.quantity == pytest.approx(1.0)
    assert item.unit_price == pytest.approx(85.0)
    assert item.line_total == pytest.approx(85.0)


class _FakePromoCursor:
    def __init__(self, suppliers, existing_invoice_id=None):
        self.suppliers = suppliers
        self.existing_invoice_id = existing_invoice_id
        self.executed: list[tuple[str, tuple]] = []
        self.inserted_items: list[tuple] = []
        self._last_fetchone = None

    def execute(self, sql: str, params: tuple = ()):
        self.executed.append((sql, params))
        norm = " ".join(sql.split()).lower()
        if "from supplier where business_id" in norm:
            self._last_fetchone = None
        elif "select supplier_id, supplier_name from supplier" in norm:
            self._last_fetchone = None
        elif "select invoice_id from invoice where document_id" in norm:
            self._last_fetchone = {"invoice_id": self.existing_invoice_id} if self.existing_invoice_id else None
        elif "insert into invoice (" in norm:
            self.existing_invoice_id = 7
            self._last_fetchone = {"invoice_id": 7}
        elif "delete from invoice_item" in norm:
            self.inserted_items.clear()
        elif "insert into invoice_item" in norm:
            self.inserted_items.append(params)

    def fetchone(self):
        return self._last_fetchone

    def fetchall(self):
        return self.suppliers


def test_promote_invoice_persists_invoice_item_and_is_idempotent():
    cur = _FakePromoCursor(
        suppliers=[{"supplier_id": 3, "supplier_name": "Ahmedabad Yarn Mills"}],
        existing_invoice_id=None,
    )

    @contextmanager
    def _ctx():
        yield cur

    fields_map = {
        "supplier_name": "DEMO - Sliced Invoices",
        "invoice_number": "INV-3337",
        "invoice_date": "2016-01-25",
        "due_date": "2016-01-31",
        "tax_amount": "8.50",
        "total_amount": "93.50",
    }
    items = [{"product_id": None, "quantity": 1.0, "unit_price": 85.0, "tax_amount": 0.0, "discount": 0.0}]

    with patch("app.repositories.postgresql.typed_document_repo.get_db_cursor", _ctx):
        first = TypedDocumentRepository.promote_approved_document(
            document_id=22,
            business_id=2,
            doc_type="invoice",
            fields_map=fields_map,
            items=items,
        )
        # Repeat approval should update existing invoice and replace (not duplicate) invoice_item
        second = TypedDocumentRepository.promote_approved_document(
            document_id=22,
            business_id=2,
            doc_type="invoice",
            fields_map=fields_map,
            items=items,
        )

    assert first == {"table": "invoice", "record_id": 7}
    assert second == {"table": "invoice", "record_id": 7}
    assert len(cur.inserted_items) == 1
    assert cur.inserted_items[0] == (7, None, 1.0, 85.0, 8.5, 0.0)


def test_resolve_supplier_id_safe_business_scoped_matching():
    class _SupCur:
        def __init__(self, rows):
            self.rows = rows

        def execute(self, sql, params=()):
            pass

        def fetchone(self):
            return None

        def fetchall(self):
            return self.rows

    cur = _SupCur([
        {"supplier_id": 1, "supplier_name": "Tech Components India Pvt Ltd"},
        {"supplier_id": 2, "supplier_name": "Global Electronics Supply"},
    ])
    # Punctuation-normalized match succeeds
    assert TypedDocumentRepository._resolve_supplier_id(cur, 1, None, "Tech Components India Pvt. Ltd.") == 1
    # Unmatched supplier returns None (never invents a supplier)
    assert TypedDocumentRepository._resolve_supplier_id(cur, 1, None, "DEMO - Sliced Invoices") is None
    # Short generic string (< 4 chars) does not false-match
    assert TypedDocumentRepository._resolve_supplier_id(cur, 1, None, "Co") is None


def test_review_corrections_reflected_on_approval():
    fake_doc = {
        "document_id": 22,
        "business_id": 2,
        "type_name": "invoice",
        "file_path": "storage/uploads/2026/12/sample.pdf",
        "status": "pending",
    }
    stored_fields = [
        {"field_id": 1, "document_id": 22, "field_name": "invoice_number", "field_value": "INV-3337-REV", "confidence_score": 1.0},
        {"field_id": 2, "document_id": 22, "field_name": "total_amount", "field_value": "100.00", "confidence_score": 1.0},
    ]
    stored_items = [{"document_item_id": 10, "product_id": None, "quantity": 1.0, "unit_price": 100.0, "tax_amount": 0.0, "discount": 0.0}]

    with patch("app.repositories.postgresql.document_repo.DocumentRepository.get_document_by_id", return_value=fake_doc), \
         patch("app.repositories.postgresql.extraction_repo.ExtractionRepository.replace_extracted_fields", return_value=stored_fields), \
         patch("app.repositories.postgresql.document_repo.DocumentRepository.update_document", return_value=fake_doc), \
         patch("app.repositories.postgresql.extraction_repo.ExtractionRepository.get_fields_by_document", return_value=stored_fields), \
         patch("app.repositories.postgresql.document_item_repo.DocumentItemRepository.get_items_by_document", return_value=stored_items), \
         patch("app.repositories.postgresql.typed_document_repo.TypedDocumentRepository.promote_approved_document", return_value={"table": "invoice", "record_id": 7}) as mock_promo, \
         patch("app.services.extraction_service.MongoLogRepository.create_log", return_value={"log_id": 1}):

        ExtractionService.review_and_update_extractions(
            22,
            ExtractionReviewRequest(
                fields=[
                    ExtractedFieldUpdate(field_name="invoice_number", field_value="INV-3337-REV"),
                    ExtractedFieldUpdate(field_name="total_amount", field_value="100.00"),
                ],
                create_new_version=False,
            ),
        )
        res = ExtractionService.approve_document(22, DocumentDecisionRequest(comment="Verified"))

    assert res["status"] == "completed"
    mock_promo.assert_called_once_with(
        document_id=22,
        business_id=2,
        doc_type="invoice",
        fields_map={"invoice_number": "INV-3337-REV", "total_amount": "100.00"},
        items=stored_items,
    )
