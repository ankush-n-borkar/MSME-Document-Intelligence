from typing import Any
from app.repositories.postgresql.connection import get_db_cursor


class DocumentRepository:
    _archive_cols_cached: bool | None = None

    @classmethod
    def has_archive_columns(cls) -> bool:
        """Check whether is_archived/archived_at columns exist on the document table."""
        if cls._archive_cols_cached is None:
            try:
                with get_db_cursor() as cur:
                    cur.execute(
                        """
                        SELECT COUNT(*)::int AS cnt
                        FROM information_schema.columns
                        WHERE table_name = 'document'
                          AND column_name IN ('is_archived', 'archived_at');
                        """
                    )
                    row = cur.fetchone()
                    cls._archive_cols_cached = bool(row and row.get("cnt", 0) == 2)
            except Exception:
                cls._archive_cols_cached = False
        return cls._archive_cols_cached

    @staticmethod
    def _filters(
        status: str | None = None,
        type_id: int | None = None,
        type_name: str | None = None,
        business_id: int | None = None,
        search: str | None = None,
        is_archived: bool | None = None,
    ) -> tuple[str, list[Any]]:
        conditions: list[str] = []
        params: list[Any] = []
        if status:
            conditions.append("d.status = %s")
            params.append(status)
        if type_id is not None:
            conditions.append("d.type_id = %s")
            params.append(type_id)
        if type_name:
            conditions.append("LOWER(dt.type_name) = LOWER(%s)")
            params.append(type_name)
        if business_id is not None:
            conditions.append("b.business_id = %s")
            params.append(business_id)
        if is_archived is not None and DocumentRepository.has_archive_columns():
            conditions.append("d.is_archived = %s")
            params.append(is_archived)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            conditions.append("""(
                d.file_name ILIKE %s OR d.document_id::text ILIKE %s
                OR COALESCE(dt.type_name, '') ILIKE %s
                OR b.business_name ILIKE %s OR u.name ILIKE %s
                OR COALESCE(i.invoice_number, '') ILIKE %s
                OR COALESCE(s.supplier_name, '') ILIKE %s
            )""")
            params.extend([pattern] * 7)
        return (f"WHERE {' AND '.join(conditions)}" if conditions else "", params)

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
        is_archived: bool | None = None,
    ) -> list[dict[str, Any]]:
        where_clause, params = DocumentRepository._filters(
            status, type_id, type_name, business_id, search, is_archived=is_archived
        )
        sort_columns = {
            "id": "d.document_id",
            "date": "d.upload_date",
            "confidence": "d.confidence_score",
            "name": "d.file_name",
        }
        order = "ASC" if sort_order.lower() == "asc" else "DESC"
        order_column = sort_columns.get(sort_by, "d.upload_date")
        archive_cols = (
            ", d.is_archived, d.archived_at"
            if DocumentRepository.has_archive_columns()
            else ", FALSE AS is_archived, NULL::timestamptz AS archived_at"
        )
        query = f"""
            SELECT d.document_id, d.user_id, d.type_id, d.file_name,
                   d.file_type, d.upload_date, d.status, d.confidence_score,
                   d.file_path, dt.type_name, u.name AS uploaded_by,
                   b.business_id, b.business_name, i.total_amount{archive_cols}
            FROM document d
            LEFT JOIN document_type dt ON d.type_id = dt.type_id
            INNER JOIN app_user u ON d.user_id = u.user_id
            INNER JOIN business b ON u.business_id = b.business_id
            LEFT JOIN invoice i ON i.document_id = d.document_id
            LEFT JOIN supplier s ON s.supplier_id = i.supplier_id
            {where_clause}
            ORDER BY {order_column} {order} NULLS LAST, d.document_id DESC
            LIMIT %s OFFSET %s;
        """
        params.extend([limit, offset])

        with get_db_cursor() as cur:
            cur.execute(query, tuple(params))
            return cur.fetchall()

    @staticmethod
    def count_documents(
        status: str | None = None,
        type_id: int | None = None,
        type_name: str | None = None,
        business_id: int | None = None,
        search: str | None = None,
        is_archived: bool | None = None,
    ) -> int:
        where_clause, params = DocumentRepository._filters(
            status, type_id, type_name, business_id, search, is_archived=is_archived
        )
        query = f"""
            SELECT COUNT(DISTINCT d.document_id)::int AS total
            FROM document d
            LEFT JOIN document_type dt ON d.type_id = dt.type_id
            JOIN app_user u ON d.user_id = u.user_id
            JOIN business b ON u.business_id = b.business_id
            LEFT JOIN invoice i ON i.document_id = d.document_id
            LEFT JOIN supplier s ON s.supplier_id = i.supplier_id
            {where_clause};
        """
        with get_db_cursor() as cur:
            cur.execute(query, tuple(params))
            return int((cur.fetchone() or {}).get("total", 0))

    @staticmethod
    def get_document_by_id(document_id: int) -> dict[str, Any] | None:
        archive_cols = (
            ", d.is_archived, d.archived_at"
            if DocumentRepository.has_archive_columns()
            else ", FALSE AS is_archived, NULL::timestamptz AS archived_at"
        )
        query = f"""
            SELECT d.document_id, d.user_id, d.type_id, d.file_name,
                   d.file_type, d.upload_date, d.status, d.confidence_score,
                   d.file_path, dt.type_name, u.name AS uploaded_by,
                   b.business_id, b.business_name, i.total_amount{archive_cols}
            FROM document d
            LEFT JOIN document_type dt ON d.type_id = dt.type_id
            INNER JOIN app_user u ON d.user_id = u.user_id
            INNER JOIN business b ON u.business_id = b.business_id
            LEFT JOIN invoice i ON i.document_id = d.document_id
            WHERE d.document_id = %s;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (document_id,))
            return cur.fetchone()

    @staticmethod
    def create_document(
        user_id: int,
        type_id: int | None,
        file_name: str,
        file_type: str,
        file_path: str,
        status: str = "pending",
        confidence_score: float | None = None
    ) -> dict[str, Any]:
        query = """
            INSERT INTO document (
                user_id, type_id, file_name, file_type,
                file_path, status, confidence_score, upload_date
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
            RETURNING document_id, user_id, type_id, file_name,
                      file_type, upload_date, status, confidence_score, file_path;
        """
        with get_db_cursor() as cur:
            cur.execute(
                query,
                (user_id, type_id, file_name, file_type, file_path, status, confidence_score)
            )
            return cur.fetchone()

    @staticmethod
    def update_document(
        document_id: int,
        type_id: int | None = None,
        status: str | None = None,
        confidence_score: float | None = None
    ) -> dict[str, Any] | None:
        fields = []
        params: list[Any] = []

        if type_id is not None:
            fields.append("type_id = %s")
            params.append(type_id)

        if status is not None:
            fields.append("status = %s")
            params.append(status)

        if confidence_score is not None:
            fields.append("confidence_score = %s")
            params.append(confidence_score)

        if not fields:
            return DocumentRepository.get_document_by_id(document_id)

        params.append(document_id)
        query = f"""
            UPDATE document
            SET {', '.join(fields)}
            WHERE document_id = %s
            RETURNING document_id, user_id, type_id, file_name,
                      file_type, upload_date, status, confidence_score, file_path;
        """
        with get_db_cursor() as cur:
            cur.execute(query, tuple(params))
            return cur.fetchone()

    @staticmethod
    def get_confirmed_linked_records(document_id: int) -> list[str]:
        """Return names of confirmed business tables referencing this document."""
        query = """
            SELECT 'invoice' AS tbl FROM invoice WHERE document_id = %s
            UNION ALL
            SELECT 'purchase_order' AS tbl FROM purchase_order WHERE document_id = %s
            UNION ALL
            SELECT 'delivery_challan' AS tbl FROM delivery_challan WHERE document_id = %s;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (document_id, document_id, document_id))
            return sorted({str(row["tbl"]) for row in cur.fetchall() if row.get("tbl")})

    @staticmethod
    def has_confirmed_typed_records(document_id: int) -> bool:
        """Check whether this document is linked to a confirmed invoice, purchase_order, or delivery_challan."""
        return len(DocumentRepository.get_confirmed_linked_records(document_id)) > 0

    @staticmethod
    def filter_active_document_ids(document_ids: list[int]) -> list[int]:
        """Return only IDs that exist in PostgreSQL and are not archived."""
        if not document_ids:
            return []
        archive_filter = "AND is_archived = FALSE" if DocumentRepository.has_archive_columns() else ""
        query = f"""
            SELECT document_id
            FROM document
            WHERE document_id = ANY(%s) {archive_filter}
            ORDER BY document_id;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (document_ids,))
            return [int(row["document_id"]) for row in cur.fetchall()]

    @staticmethod
    def set_archived_state(document_id: int, archived: bool) -> dict[str, Any] | None:
        if not DocumentRepository.has_archive_columns():
            return DocumentRepository.get_document_by_id(document_id)
        query = """
            UPDATE document
            SET is_archived = %s,
                archived_at = CASE WHEN %s THEN NOW() ELSE NULL END
            WHERE document_id = %s
            RETURNING document_id;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (archived, archived, document_id))
            if not cur.fetchone():
                return None
        return DocumentRepository.get_document_by_id(document_id)

    @staticmethod
    def delete_document(document_id: int) -> bool:
        """Delete an unconfirmed document inside a single PostgreSQL transaction."""
        with get_db_cursor() as cur:
            cur.execute("DELETE FROM extracted_data WHERE document_id = %s;", (document_id,))
            cur.execute("DELETE FROM document_item WHERE document_id = %s;", (document_id,))
            cur.execute("DELETE FROM document WHERE document_id = %s RETURNING document_id;", (document_id,))
            return bool(cur.fetchone())

    @staticmethod
    def check_duplicate_by_filename(business_id: int, file_name: str) -> list[int]:
        """Check if identical filename was already uploaded as an active document for this business."""
        archive_filter = "AND d.is_archived = FALSE" if DocumentRepository.has_archive_columns() else ""
        query = f"""
            SELECT d.document_id
            FROM document d
            INNER JOIN app_user u ON d.user_id = u.user_id
            WHERE u.business_id = %s AND LOWER(d.file_name) = LOWER(%s) {archive_filter};
        """
        with get_db_cursor() as cur:
            cur.execute(query, (business_id, file_name))
            rows = cur.fetchall()
            return [r["document_id"] for r in rows]
