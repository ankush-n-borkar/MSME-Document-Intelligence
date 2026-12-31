from unittest.mock import patch, MagicMock
import pytest
from fastapi import HTTPException
from app.main import app, root, health_check
from app.api.v1.endpoints.business import create_business, list_businesses, get_business
from app.repositories.postgresql.business_repo import BusinessRepository, DuplicateBusinessError
from app.schemas.business import BusinessCreate
from app.api.v1.endpoints.suppliers import list_suppliers, get_supplier
from app.api.v1.endpoints.products import list_products
from app.api.v1.endpoints.documents import (
    list_documents,
    get_document,
    update_document,
    delete_document,
    get_document_versions,
    get_document_processing_logs
)
from app.api.v1.endpoints.extractions import (
    get_document_extractions,
    update_document_extractions,
    approve_document,
    reject_document
)
from app.api.v1.endpoints.dashboard import get_dashboard_analytics, get_dashboard_statistics, get_recent_documents
from app.api.v1.endpoints.documents import count_documents
from app.api.v1.endpoints.users import list_users
from app.schemas.document import DocumentUpdate
from app.schemas.extraction import ExtractionReviewRequest, ExtractedFieldUpdate, DocumentDecisionRequest


def test_root_endpoint():
    res = root()
    assert res["version"] == "1.0.0"
    assert res["docs_url"] == "/docs"


def test_health_check_healthy():
    with patch("app.main.check_postgres_health", return_value=True), \
         patch("app.main.check_mongo_health", return_value=True):
        res = health_check()
        assert res["status"] == "healthy"
        assert res["databases"]["postgresql"] == "connected"
        assert res["databases"]["mongodb"] == "connected"


def test_health_check_degraded():
    with patch("app.main.check_postgres_health", return_value=False), \
         patch("app.main.check_mongo_health", return_value=False):
        res = health_check()
        assert res["status"] == "degraded"
        assert res["databases"]["postgresql"] == "unreachable"
        assert res["databases"]["mongodb"] == "unreachable"


def test_openapi_schema_generation():
    schema = app.openapi()
    paths = schema["paths"]
    assert "/api/v1/businesses" in paths
    assert "/api/v1/businesses/{business_id}" in paths
    assert "/api/v1/suppliers" in paths
    assert "/api/v1/suppliers/{supplier_id}" in paths
    assert "/api/v1/products" in paths
    assert "/api/v1/documents" in paths
    assert "/api/v1/documents/count" in paths
    assert "/api/v1/documents/upload" in paths
    assert "/api/v1/documents/{document_id}" in paths
    assert "/api/v1/documents/{document_id}/extractions" in paths
    assert "/api/v1/documents/{document_id}/approve" in paths
    assert "/api/v1/documents/{document_id}/reject" in paths
    assert "/api/v1/dashboard/statistics" in paths
    assert "/api/v1/dashboard/recent-documents" in paths
    assert "/api/v1/dashboard/analytics" in paths
    assert "/api/v1/users" in paths


def test_list_businesses():
    fake_data = [
        {"business_id": 1, "business_name": "Sharma Electronics", "gstin": "07AABCS1234F1Z5", "created_at": None}
    ]
    with patch("app.repositories.postgresql.business_repo.BusinessRepository.list_businesses", return_value=fake_data):
        res = list_businesses()
        assert len(res) == 1
        assert res[0].business_name == "Sharma Electronics"


def test_get_business_found_and_not_found():
    fake = {"business_id": 1, "business_name": "Sharma Electronics", "gstin": "07AABCS1234F1Z5", "created_at": None}
    with patch("app.repositories.postgresql.business_repo.BusinessRepository.get_business_by_id", return_value=fake):
        b = get_business(1)
        assert b.business_id == 1

    with patch("app.repositories.postgresql.business_repo.BusinessRepository.get_business_by_id", return_value=None):
        with pytest.raises(HTTPException) as exc:
            get_business(9999)
        assert exc.value.status_code == 404


def test_create_business_validation_and_persistence():
    from contextlib import contextmanager
    from pydantic import ValidationError

    # Invalid GSTIN rejected
    with pytest.raises(ValidationError):
        BusinessCreate(
            business_name="Apex Engineering",
            industry_type="Manufacturing",
            gstin="INVALIDGSTIN123",
            address="Plot 10",
            city="Bengaluru",
            state="Karnataka",
            pin_code="560058",
            phone="+91-80-23456789",
            email="admin@apex.in",
        )

    # Empty business name rejected
    with pytest.raises(ValidationError):
        BusinessCreate(
            business_name="   ",
            industry_type="Manufacturing",
            gstin="29AABCA1234F1Z5",
            address="Plot 10",
            city="Bengaluru",
            state="Karnataka",
            pin_code="560058",
            phone="+91-80-23456789",
            email="admin@apex.in",
        )

    payload = BusinessCreate(
        business_name="Apex Precision Engineering",
        industry_type="Manufacturing",
        gstin="29aabca1234f1z5",
        address="Plot 10, Peenya",
        city="Bengaluru",
        state="Karnataka",
        pin_code="560058",
        phone="+91-80-23456789",
        email="ADMIN@APEX.IN",
    )
    assert payload.gstin == "29AABCA1234F1Z5"
    assert payload.email == "admin@apex.in"

    # Verify BusinessRepository.create_business inserts both business and default app_user
    executed = []

    class _FakeBizCur:
        def execute(self, sql, params=()):
            executed.append((sql, params))
            self._sql = " ".join(sql.split()).lower()

        def fetchone(self):
            if "insert into business" in self._sql:
                return {
                    "business_id": 4,
                    "business_name": "Apex Precision Engineering",
                    "gstin": "29AABCA1234F1Z5",
                    "industry_type": "Manufacturing",
                    "phone": "+91-80-23456789",
                    "address": "Plot 10, Peenya, Bengaluru, Karnataka - 560058",
                    "created_at": None,
                }
            return None

    @contextmanager
    def _ctx():
        yield _FakeBizCur()

    with patch("app.repositories.postgresql.business_repo.get_db_cursor", _ctx):
        created = create_business(payload)

    assert created.business_id == 4
    assert created.gstin == "29AABCA1234F1Z5"
    assert any("insert into app_user" in " ".join(sql.split()).lower() for sql, _ in executed)

    # Duplicate GSTIN returns HTTP 409
    with patch("app.repositories.postgresql.business_repo.BusinessRepository.create_business", side_effect=DuplicateBusinessError("duplicate GSTIN")):
        with pytest.raises(HTTPException) as exc:
            create_business(payload)
        assert exc.value.status_code == 409


def test_list_and_get_suppliers():
    fake = {"supplier_id": 1, "business_id": 1, "supplier_name": "Tech Comp", "created_at": None}
    with patch("app.repositories.postgresql.supplier_repo.SupplierRepository.list_suppliers", return_value=[fake]), \
         patch("app.repositories.postgresql.supplier_repo.SupplierRepository.get_supplier_by_id", return_value=fake):
        s_list = list_suppliers(business_id=1)
        assert len(s_list) == 1
        s = get_supplier(1)
        assert s.supplier_name == "Tech Comp"


def test_list_products():
    fake = [{"product_id": 1, "product_name": "LED Module", "created_at": None}]
    with patch("app.repositories.postgresql.product_repo.ProductRepository.list_products", return_value=fake):
        prods = list_products(category="Electronics")
        assert len(prods) == 1
        assert prods[0].product_name == "LED Module"


def test_document_not_found_raises_404():
    with patch("app.repositories.postgresql.document_repo.DocumentRepository.get_document_by_id", return_value=None):
        with pytest.raises(HTTPException) as exc:
            get_document(99999)
        assert exc.value.status_code == 404
        assert "not found" in exc.value.detail.lower()


def test_document_update_and_delete():
    fake_doc = {
        "document_id": 1,
        "user_id": 1,
        "type_id": 1,
        "file_name": "test.pdf",
        "file_type": "pdf",
        "upload_date": "2026-11-21T10:00:00",
        "status": "completed",
        "confidence_score": 0.95
    }
    with patch("app.repositories.postgresql.document_repo.DocumentRepository.get_document_by_id", return_value=fake_doc), \
         patch("app.repositories.postgresql.document_repo.DocumentRepository.update_document", return_value=fake_doc), \
         patch("app.repositories.postgresql.document_repo.DocumentRepository.get_confirmed_linked_records", return_value=[]), \
         patch("app.repositories.postgresql.document_repo.DocumentRepository.delete_document", return_value=True), \
         patch("app.repositories.mongodb.ocr_repo.MongoOCRRepository.delete_by_document", return_value=1), \
         patch("app.repositories.mongodb.extraction_repo.MongoExtractionRepository.delete_by_document", return_value=1), \
         patch("app.repositories.mongodb.version_repo.MongoVersionRepository.delete_by_document", return_value=1), \
         patch("app.repositories.mongodb.log_repo.MongoLogRepository.delete_by_document", return_value=2), \
         patch("app.repositories.mongodb.archive_repo.MongoArchiveRepository.delete_by_document", return_value=0):

        updated = update_document(1, DocumentUpdate(status="completed", confidence_score=0.95))
        assert updated.status == "completed"

        deleted = delete_document(1)
        assert deleted["success"] is True


def test_delete_confirmed_document_returns_409():
    fake_doc = {"document_id": 1, "file_name": "inv.pdf", "file_path": "storage/uploads/2026/08/inv.pdf"}
    with patch("app.repositories.postgresql.document_repo.DocumentRepository.get_document_by_id", return_value=fake_doc), \
         patch("app.repositories.postgresql.document_repo.DocumentRepository.get_confirmed_linked_records", return_value=["invoice"]):
        with pytest.raises(HTTPException) as exc:
            delete_document(1)
        assert exc.value.status_code == 409
        assert "confirmed" in exc.value.detail.lower()


def test_document_update_rejects_invalid_status():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        DocumentUpdate(status="rejected")
    assert DocumentUpdate(status="failed").status == "failed"


def test_approve_document_maps_constraint_errors():
    import psycopg
    fake_doc = {"document_id": 5, "business_id": 1, "type_name": "invoice", "status": "pending"}
    with patch("app.repositories.postgresql.document_repo.DocumentRepository.get_document_by_id", return_value=fake_doc), \
         patch("app.repositories.postgresql.extraction_repo.ExtractionRepository.get_fields_by_document", return_value=[]), \
         patch("app.repositories.postgresql.document_item_repo.DocumentItemRepository.get_items_by_document", return_value=[]), \
         patch("app.repositories.postgresql.typed_document_repo.TypedDocumentRepository.promote_approved_document", side_effect=psycopg.errors.UniqueViolation("duplicate")):
        with pytest.raises(HTTPException) as exc:
            approve_document(5, DocumentDecisionRequest(comment="approve"))
        assert exc.value.status_code == 409

    with patch("app.repositories.postgresql.document_repo.DocumentRepository.get_document_by_id", return_value=fake_doc), \
         patch("app.repositories.postgresql.extraction_repo.ExtractionRepository.get_fields_by_document", return_value=[]), \
         patch("app.repositories.postgresql.document_item_repo.DocumentItemRepository.get_items_by_document", return_value=[]), \
         patch("app.repositories.postgresql.typed_document_repo.TypedDocumentRepository.promote_approved_document", side_effect=psycopg.errors.CheckViolation("bad check")):
        with pytest.raises(HTTPException) as exc:
            approve_document(5, DocumentDecisionRequest(comment="approve"))
        assert exc.value.status_code == 422


def test_extractions_get_and_review():
    fake_doc = {"document_id": 1, "file_name": "inv.pdf", "file_path": "path"}
    fake_fields = [{"field_id": 1, "document_id": 1, "field_name": "total_amount", "field_value": "15000", "confidence_score": 0.95}]

    with patch("app.repositories.postgresql.document_repo.DocumentRepository.get_document_by_id", return_value=fake_doc), \
         patch("app.repositories.postgresql.extraction_repo.ExtractionRepository.get_fields_by_document", return_value=fake_fields), \
         patch("app.repositories.postgresql.document_item_repo.DocumentItemRepository.get_items_by_document", return_value=[]), \
         patch("app.repositories.postgresql.extraction_repo.ExtractionRepository.replace_extracted_fields", return_value=fake_fields), \
         patch("app.repositories.postgresql.document_repo.DocumentRepository.update_document", return_value=fake_doc), \
         patch("app.services.extraction_service.MongoVersionRepository.get_latest_version", return_value=None), \
         patch("app.services.extraction_service.MongoExtractionRepository.get_by_document", return_value=None):

        ext = get_document_extractions(1)
        assert ext.document_id == 1
        assert len(ext.fields) == 1

        review_req = ExtractionReviewRequest(
            fields=[ExtractedFieldUpdate(field_name="total_amount", field_value="15000", confidence_score=1.0)],
            create_new_version=False
        )
        reviewed = update_document_extractions(1, review_req)
        assert len(reviewed.fields) == 1


def test_approve_and_reject_document():
    fake_doc = {"document_id": 1, "status": "completed"}
    with patch("app.repositories.postgresql.document_repo.DocumentRepository.get_document_by_id", return_value=fake_doc), \
         patch("app.repositories.postgresql.document_repo.DocumentRepository.update_document", return_value=fake_doc), \
         patch("app.services.extraction_service.MongoLogRepository.create_log", return_value={"log_id": 1}):

        app_res = approve_document(1, DocumentDecisionRequest(comment="Looks good"))
        assert app_res["status"] == "completed"

        rej_res = reject_document(1, DocumentDecisionRequest(reason="Blurry photo"))
        assert rej_res["status"] == "failed"


def test_dashboard_statistics_and_recent():
    fake_stats = {
        "total_documents": 20,
        "total_invoices": 6,
        "total_purchase_orders": 6,
        "total_delivery_challans": 4,
        "total_suppliers": 8,
        "total_products": 15,
        "total_invoice_spend": 299880.0,
        "avg_confidence_score": 0.9385,
        "documents_by_status": [{"status": "completed", "count": 20}],
        "documents_by_type": [{"type_name": "invoice", "count": 6}],
        "documents_by_review_status": [{"status": "approved", "count": 20}],
    }
    with patch("app.repositories.postgresql.dashboard_repo.DashboardRepository.get_statistics", return_value=fake_stats), \
         patch("app.repositories.postgresql.dashboard_repo.DashboardRepository.get_recent_documents", return_value=[]):

        stats = get_dashboard_statistics()
        assert stats.total_documents == 20
        assert stats.total_invoices == 6

        recent = get_recent_documents(limit=5)
        assert isinstance(recent, list)


def test_dashboard_analytics_uses_sql_aggregates():
    fake_analytics = {
        "success_rate": 90.0,
        "completed_documents": 9,
        "total_documents": 10,
        "total_invoice_spend": 12500.0,
        "invoice_count": 2,
        "average_confidence_score": 0.91,
        "supplier_count": 3,
        "business_count": 1,
        "monthly_activity": [{"month": "Nov 2026", "total_documents": 1, "invoices": 1, "purchase_orders": 0}],
        "supplier_spend": [{"supplier_name": "Vendor A", "spend": 12500.0, "invoice_count": 2}],
        "business_summary": [{"business_id": 1, "business_name": "Business A", "document_count": 10, "invoice_spend": 12500.0}],
        "confidence_distribution": [{"range": "95% - 100%", "count": 1}],
    }
    with patch("app.repositories.postgresql.dashboard_repo.DashboardRepository.get_analytics", return_value=fake_analytics):
        result = get_dashboard_analytics()
    assert result.success_rate == 90.0
    assert result.monthly_activity[0].total_documents == 1


def test_document_count_endpoint():
    with (
        patch("app.repositories.postgresql.document_repo.DocumentRepository.has_archive_columns", return_value=True),
        patch("app.repositories.postgresql.document_repo.DocumentRepository.count_documents", return_value=4) as count,
    ):
        result = count_documents(status="pending", type_name="invoice", business_id=2, search="Acme", archived=False)
    assert result == {"total": 4}
    count.assert_called_once_with(
        status="pending", type_id=None, type_name="invoice", business_id=2, search="Acme", is_archived=False
    )


def test_users_endpoint_excludes_password_hash():
    row = {
        "user_id": 1, "business_id": 1, "name": "Example User", "email": "user@example.test",
        "role": "staff", "phone": None, "business_name": "Example Business", "created_at": None,
    }
    with patch("app.repositories.postgresql.user_repo.UserRepository.list_users", return_value=[row]):
        result = list_users()
    assert result[0].business_name == "Example Business"
    assert not hasattr(result[0], "password_hash")


def test_delete_confirmed_document_returns_clear_409_message():
    from app.services.document_service import DocumentService
    from fastapi import HTTPException

    with (
        patch("app.services.document_service.DocumentRepository.get_document_by_id", return_value={"document_id": 29}),
        patch("app.services.document_service.DocumentRepository.get_confirmed_linked_records", return_value=["invoice"]),
    ):
        with pytest.raises(HTTPException) as exc:
            DocumentService.delete_document(29)

    assert exc.value.status_code == 409
    assert "Deletion restricted" in exc.value.detail
    assert "reprocess or archive it instead" in exc.value.detail


def test_delete_unconfirmed_document_cleans_up_pg_and_mongo():
    from app.services.document_service import DocumentService

    with (
        patch("app.services.document_service.DocumentRepository.get_document_by_id", return_value={"document_id": 99, "file_path": ""}),
        patch("app.services.document_service.DocumentRepository.get_confirmed_linked_records", return_value=[]),
        patch("app.services.document_service.DocumentRepository.delete_document", return_value=True) as mock_del,
        patch("app.services.document_service.MongoOCRRepository.delete_by_document") as m_ocr,
        patch("app.services.document_service.MongoExtractionRepository.delete_by_document") as m_ext,
        patch("app.services.document_service.MongoVersionRepository.delete_by_document") as m_ver,
        patch("app.services.document_service.MongoLogRepository.delete_by_document") as m_log,
        patch("app.services.document_service.MongoArchiveRepository.delete_by_document") as m_arch,
    ):
        res = DocumentService.delete_document(99)

    assert res["success"] is True
    mock_del.assert_called_once_with(99)
    m_ocr.assert_called_once_with(99)
    m_ext.assert_called_once_with(99)
    m_ver.assert_called_once_with(99)
    m_log.assert_called_once_with(99)
    m_arch.assert_called_once_with(99)


def test_archive_and_restore_document():
    from datetime import datetime, timezone
    from app.services.document_service import DocumentService

    now = datetime.now(timezone.utc)
    base_doc = {
        "document_id": 29,
        "user_id": 1,
        "type_id": 1,
        "file_name": "inv.pdf",
        "file_type": "pdf",
        "upload_date": now,
        "status": "completed",
        "confidence_score": 0.95,
        "file_path": "storage/uploads/inv.pdf",
        "is_archived": False,
        "archived_at": None,
    }
    with (
        patch("app.services.document_service.DocumentRepository.get_document_by_id", return_value=base_doc),
        patch("app.services.document_service.DocumentRepository.has_archive_columns", return_value=False),
        patch("app.services.document_service.DocumentRepository.set_archived_state", return_value=base_doc),
        patch("app.services.document_service.MongoArchiveRepository.set_archived", return_value={"document_id": 29, "is_archived": True, "archived_at": now}),
        patch("app.services.document_service.MongoLogRepository.create_log"),
    ):
        archived = DocumentService.archive_document(29)
        restored = DocumentService.restore_document(29)

    assert archived.is_archived is True
    assert restored.is_archived is False


def test_duplicate_hash_ignores_archived_or_deleted_documents():
    from app.services.pipeline_service import pipeline_service

    with (
        patch("app.services.pipeline_service.MongoLogRepository.find_document_ids_by_sha256", return_value=[99, 29]),
        patch("app.services.pipeline_service.DocumentRepository.filter_active_document_ids", return_value=[29]),
        patch("app.services.pipeline_service.DocumentRepository.has_archive_columns", return_value=False),
        patch("app.services.pipeline_service.MongoArchiveRepository.get_archived_ids", return_value={29}),
    ):
        # Should NOT raise 409 because 99 was deleted and 29 is archived
        pipeline_service._check_duplicate_hash("hash-abc")
