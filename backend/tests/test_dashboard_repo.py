"""
Regression tests for DashboardRepository SQL parameter binding.
Verifies both business_id=None (no untyped NULL parameters) and business_id=1
across get_statistics(), get_recent_documents(), and get_analytics().
"""

from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.repositories.postgresql.dashboard_repo import DashboardRepository


class _RecordingCursor:
    def __init__(self, fetchone_seq=None, fetchall_seq=None):
        self.executed: list[tuple[str, tuple]] = []
        self._fetchone_seq = list(fetchone_seq or [{}])
        self._fetchall_seq = list(fetchall_seq or [[]])

    def execute(self, sql: str, params: tuple = ()):
        # Guard against untyped "%s IS NULL" patterns that trigger psycopg.errors.IndeterminateDatatype
        assert "%s IS NULL" not in sql.upper()
        # Validate with psycopg's actual query placeholder parser so unescaped literal '%' fails here too
        from psycopg._queries import PostgresQuery
        from psycopg.adapt import Transformer

        pg_query = PostgresQuery(Transformer())
        pg_query.convert(sql, params)
        assert len(params) == len(pg_query.params or ()), (
            f"Placeholder/param mismatch for query"
        )
        self.executed.append((sql, params))

    def fetchone(self):
        return self._fetchone_seq.pop(0) if self._fetchone_seq else {}

    def fetchall(self):
        return self._fetchall_seq.pop(0) if self._fetchall_seq else []


def _mock_cursor_ctx(cur: _RecordingCursor):
    @contextmanager
    def _ctx():
        yield cur
    return _ctx


def test_dashboard_statistics_without_business_filter():
    cur = _RecordingCursor(
        fetchone_seq=[{
            "total_documents": 20,
            "total_invoices": 6,
            "total_purchase_orders": 6,
            "total_delivery_challans": 4,
            "total_suppliers": 8,
            "total_products": 15,
            "total_invoice_spend": 299880.0,
            "avg_confidence_score": 0.9385,
        }],
        fetchall_seq=[[{"status": "completed", "count": 20}], [{"type_name": "invoice", "count": 6}], [{"status": "approved", "count": 20}]],
    )
    with patch("app.repositories.postgresql.dashboard_repo.get_db_cursor", _mock_cursor_ctx(cur)):
        result = DashboardRepository.get_statistics(business_id=None)

    assert result["total_documents"] == 20
    assert len(cur.executed) == 4
    for _, params in cur.executed:
        assert params == ()


def test_dashboard_statistics_with_business_id_1():
    cur = _RecordingCursor(
        fetchone_seq=[{"total_documents": 7, "total_invoices": 2}],
        fetchall_seq=[[], [], []],
    )
    with patch("app.repositories.postgresql.dashboard_repo.get_db_cursor", _mock_cursor_ctx(cur)):
        result = DashboardRepository.get_statistics(business_id=1)

    assert result["total_documents"] == 7
    assert cur.executed[0][1] == (1, 1, 1, 1, 1)
    assert cur.executed[1][1] == (1,)
    assert cur.executed[2][1] == (1,)
    assert cur.executed[3][1] == (1,)


def test_recent_documents_none_and_business_id_1():
    cur_none = _RecordingCursor(fetchall_seq=[[{"document_id": 1}]])
    with patch("app.repositories.postgresql.dashboard_repo.get_db_cursor", _mock_cursor_ctx(cur_none)):
        rows_none = DashboardRepository.get_recent_documents(limit=8, business_id=None)
    assert len(rows_none) == 1
    assert cur_none.executed[0][1] == (8,)

    cur_biz = _RecordingCursor(fetchall_seq=[[{"document_id": 2}]])
    with patch("app.repositories.postgresql.dashboard_repo.get_db_cursor", _mock_cursor_ctx(cur_biz)):
        rows_biz = DashboardRepository.get_recent_documents(limit=8, business_id=1)
    assert len(rows_biz) == 1
    assert cur_biz.executed[0][1] == (1, 8)


def test_dashboard_analytics_none_and_business_id_1():
    base_totals = {
        "total_documents": 20,
        "completed_documents": 18,
        "success_rate": 90.0,
        "total_invoice_spend": 250000.0,
        "invoice_count": 6,
        "average_confidence_score": 0.94,
        "supplier_count": 8,
        "business_count": 3,
    }
    cur_none = _RecordingCursor(fetchone_seq=[base_totals], fetchall_seq=[[], [], [], []])
    with patch("app.repositories.postgresql.dashboard_repo.get_db_cursor", _mock_cursor_ctx(cur_none)):
        res_none = DashboardRepository.get_analytics(business_id=None)
    assert res_none["total_documents"] == 20
    assert len(cur_none.executed) == 5
    for _, params in cur_none.executed:
        assert params == ()

    cur_biz = _RecordingCursor(fetchone_seq=[base_totals], fetchall_seq=[[], [], [], []])
    with patch("app.repositories.postgresql.dashboard_repo.get_db_cursor", _mock_cursor_ctx(cur_biz)):
        res_biz = DashboardRepository.get_analytics(business_id=1)
    assert res_biz["invoice_count"] == 6
    assert cur_biz.executed[0][1] == (1, 1, 1, 1, 1)
    for _, params in cur_biz.executed[1:]:
        assert params == (1,)
