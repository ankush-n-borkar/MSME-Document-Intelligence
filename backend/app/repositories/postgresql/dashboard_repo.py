from typing import Any
from app.repositories.postgresql.connection import get_db_cursor


class DashboardRepository:
    @staticmethod
    def get_statistics(business_id: int | None = None) -> dict[str, Any]:
        has_biz = business_id is not None
        po_where = "WHERE po.business_id = %s::integer" if has_biz else ""
        dc_where = "WHERE dc.business_id = %s::integer" if has_biz else ""
        sup_where = "WHERE s.business_id = %s::integer" if has_biz else ""
        prod_where = "WHERE s.business_id = %s::integer" if has_biz else ""
        user_where = "WHERE u.business_id = %s::integer" if has_biz else ""

        query_totals = f"""
            SELECT
                COUNT(d.document_id)::int AS total_documents,
                COUNT(i.invoice_id)::int AS total_invoices,
                (SELECT COUNT(*)::int FROM purchase_order po {po_where}) AS total_purchase_orders,
                (SELECT COUNT(*)::int FROM delivery_challan dc {dc_where}) AS total_delivery_challans,
                (SELECT COUNT(*)::int FROM supplier s {sup_where}) AS total_suppliers,
                (SELECT COUNT(*)::int FROM product p JOIN supplier s ON s.supplier_id = p.supplier_id {prod_where}) AS total_products,
                COALESCE(SUM(i.total_amount), 0)::float AS total_invoice_spend,
                COALESCE(ROUND(AVG(d.confidence_score), 4), 0.0)::float AS avg_confidence_score
            FROM document d
            JOIN app_user u ON u.user_id = d.user_id
            LEFT JOIN invoice i ON i.document_id = d.document_id
            {user_where};
        """
        query_by_status = f"""
            SELECT status, COUNT(*) AS count
            FROM document d
            JOIN app_user u ON u.user_id = d.user_id
            {user_where}
            GROUP BY status
            ORDER BY count DESC;
        """
        query_by_type = f"""
            SELECT COALESCE(dt.type_name, 'unclassified') AS type_name, COUNT(d.document_id) AS count
            FROM document d
            JOIN app_user u ON u.user_id = d.user_id
            LEFT JOIN document_type dt ON d.type_id = dt.type_id
            {user_where}
            GROUP BY dt.type_name
            ORDER BY count DESC;
        """
        query_by_review_status = f"""
            SELECT CASE status
                       WHEN 'pending' THEN 'awaiting_review'
                       WHEN 'completed' THEN 'approved'
                       WHEN 'failed' THEN 'rejected_or_failed'
                       ELSE status
                   END AS status,
                   COUNT(*) AS count
            FROM document d
            JOIN app_user u ON u.user_id = d.user_id
            {user_where}
            GROUP BY 1
            ORDER BY count DESC;
        """

        totals_params = (business_id,) * 5 if has_biz else ()
        single_params = (business_id,) if has_biz else ()

        with get_db_cursor() as cur:
            cur.execute(query_totals, totals_params)
            totals = cur.fetchone() or {}

            cur.execute(query_by_status, single_params)
            by_status = cur.fetchall()

            cur.execute(query_by_type, single_params)
            by_type = cur.fetchall()

            cur.execute(query_by_review_status, single_params)
            by_review_status = cur.fetchall()

        return {
            "total_documents": totals.get("total_documents", 0),
            "total_invoices": totals.get("total_invoices", 0),
            "total_purchase_orders": totals.get("total_purchase_orders", 0),
            "total_delivery_challans": totals.get("total_delivery_challans", 0),
            "total_suppliers": totals.get("total_suppliers", 0),
            "total_products": totals.get("total_products", 0),
            "avg_confidence_score": float(totals.get("avg_confidence_score", 0.0)),
            "total_invoice_spend": float(totals.get("total_invoice_spend", 0.0)),
            "documents_by_status": by_status,
            "documents_by_type": by_type,
            "documents_by_review_status": by_review_status,
        }

    @staticmethod
    def get_recent_documents(limit: int = 10, business_id: int | None = None) -> list[dict[str, Any]]:
        has_biz = business_id is not None
        biz_where = "WHERE b.business_id = %s::integer" if has_biz else ""
        query = f"""
            SELECT d.document_id, d.file_name, d.file_type, dt.type_name,
                   d.status, d.confidence_score, d.upload_date,
                   u.name AS uploaded_by, b.business_name,
                   i.total_amount
            FROM document d
            LEFT JOIN document_type dt ON d.type_id = dt.type_id
            INNER JOIN app_user u ON d.user_id = u.user_id
            INNER JOIN business b ON u.business_id = b.business_id
            LEFT JOIN invoice i ON i.document_id = d.document_id
            {biz_where}
            ORDER BY d.upload_date DESC
            LIMIT %s::integer;
        """
        params: tuple[Any, ...] = (business_id, limit) if has_biz else (limit,)
        with get_db_cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()

    @staticmethod
    def get_analytics(business_id: int | None = None) -> dict[str, Any]:
        has_biz = business_id is not None
        inv_where = "WHERE i.business_id = %s::integer" if has_biz else ""
        sup_where = "WHERE s.business_id = %s::integer" if has_biz else ""
        biz_where = "WHERE b.business_id = %s::integer" if has_biz else ""
        user_where = "WHERE u.business_id = %s::integer" if has_biz else ""
        doc_user_exists = (
            "AND EXISTS (SELECT 1 FROM app_user u WHERE u.user_id = d.user_id AND u.business_id = %s::integer)"
            if has_biz
            else ""
        )

        totals_query = f"""
            SELECT COUNT(*)::int AS total_documents,
                   COUNT(*) FILTER (WHERE status = 'completed')::int AS completed_documents,
                   COALESCE(ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'completed')
                       / NULLIF(COUNT(*), 0), 1), 0)::float AS success_rate,
                   COALESCE((SELECT SUM(i.total_amount) FROM invoice i {inv_where}), 0)::float AS total_invoice_spend,
                   (SELECT COUNT(*)::int FROM invoice i {inv_where}) AS invoice_count,
                   COALESCE(AVG(d.confidence_score), 0)::float AS average_confidence_score,
                   (SELECT COUNT(*)::int FROM supplier s {sup_where}) AS supplier_count,
                   (SELECT COUNT(*)::int FROM business b {biz_where}) AS business_count
            FROM document d
            JOIN app_user u ON u.user_id = d.user_id
            {user_where};
        """
        monthly_query = f"""
            WITH months AS (
                SELECT generate_series(
                    date_trunc('month', NOW()) - INTERVAL '5 months',
                    date_trunc('month', NOW()),
                    INTERVAL '1 month'
                ) AS month_start
            )
            SELECT TO_CHAR(m.month_start, 'Mon YYYY') AS month,
                   COUNT(d.document_id)::int AS total_documents,
                   COUNT(i.invoice_id)::int AS invoices,
                   COUNT(po.po_id)::int AS purchase_orders
            FROM months m
            LEFT JOIN document d
              ON date_trunc('month', d.upload_date) = m.month_start
             {doc_user_exists}
            LEFT JOIN invoice i ON i.document_id = d.document_id
            LEFT JOIN purchase_order po ON po.document_id = d.document_id
            GROUP BY m.month_start
            ORDER BY m.month_start;
        """
        supplier_query = f"""
            SELECT COALESCE(s.supplier_name, 'Unassigned supplier') AS supplier_name,
                   COALESCE(SUM(i.total_amount), 0)::float AS spend,
                   COUNT(*)::int AS invoice_count
            FROM invoice i
            LEFT JOIN supplier s ON s.supplier_id = i.supplier_id
            {inv_where}
            GROUP BY s.supplier_id, s.supplier_name
            ORDER BY SUM(i.total_amount) DESC NULLS LAST, supplier_name
            LIMIT 10;
        """
        business_query = f"""
            WITH document_counts AS (
                SELECT u.business_id, COUNT(*)::int AS document_count
                FROM document d
                JOIN app_user u ON u.user_id = d.user_id
                GROUP BY u.business_id
            ), invoice_totals AS (
                SELECT business_id, COALESCE(SUM(total_amount), 0)::float AS invoice_spend
                FROM invoice
                GROUP BY business_id
            )
            SELECT b.business_id, b.business_name,
                   COALESCE(dc.document_count, 0)::int AS document_count,
                   COALESCE(it.invoice_spend, 0)::float AS invoice_spend
            FROM business b
            LEFT JOIN document_counts dc ON dc.business_id = b.business_id
            LEFT JOIN invoice_totals it ON it.business_id = b.business_id
            {biz_where}
            ORDER BY b.business_id;
        """
        confidence_query = f"""
            SELECT ranges.range, COUNT(d.document_id)::int AS count
            FROM (VALUES
                ('95%% - 100%%', 0.95::numeric, 1.01::numeric),
                ('90%% - 94%%', 0.90::numeric, 0.95::numeric),
                ('80%% - 89%%', 0.80::numeric, 0.90::numeric),
                ('< 80%%', 0::numeric, 0.80::numeric)
            ) AS ranges(range, lower_bound, upper_bound)
            LEFT JOIN document d
              ON d.confidence_score >= ranges.lower_bound
             AND d.confidence_score < ranges.upper_bound
             {doc_user_exists}
            GROUP BY ranges.range, ranges.lower_bound
            ORDER BY ranges.lower_bound DESC;
        """

        totals_params = (business_id,) * 5 if has_biz else ()
        single_params = (business_id,) if has_biz else ()

        with get_db_cursor() as cur:
            cur.execute(totals_query, totals_params)
            totals = cur.fetchone() or {}
            cur.execute(monthly_query, single_params)
            monthly = cur.fetchall()
            cur.execute(supplier_query, single_params)
            suppliers = cur.fetchall()
            cur.execute(business_query, single_params)
            businesses = cur.fetchall()
            cur.execute(confidence_query, single_params)
            confidence = cur.fetchall()

        return {
            **totals,
            "monthly_activity": monthly,
            "supplier_spend": suppliers,
            "business_summary": businesses,
            "confidence_distribution": confidence,
        }
