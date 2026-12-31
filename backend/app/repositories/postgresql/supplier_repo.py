from typing import Any
from app.repositories.postgresql.connection import get_db_cursor


class SupplierRepository:
    @staticmethod
    def list_suppliers(
        business_id: int | None = None,
        limit: int = 50,
        offset: int = 0
    ) -> list[dict[str, Any]]:
        conditions = []
        params: list[Any] = []

        if business_id is not None:
            conditions.append("business_id = %s")
            params.append(business_id)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"""
            SELECT supplier_id, business_id, supplier_name, gstin,
                   contact_person, phone, email, address, created_at
            FROM supplier
            {where_clause}
            ORDER BY supplier_id
            LIMIT %s OFFSET %s;
        """
        params.extend([limit, offset])

        with get_db_cursor() as cur:
            cur.execute(query, tuple(params))
            return cur.fetchall()

    @staticmethod
    def get_supplier_by_id(supplier_id: int) -> dict[str, Any] | None:
        query = """
            SELECT supplier_id, business_id, supplier_name, gstin,
                   contact_person, phone, email, address, created_at
            FROM supplier
            WHERE supplier_id = %s;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (supplier_id,))
            return cur.fetchone()
