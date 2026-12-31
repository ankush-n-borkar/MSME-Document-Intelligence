from typing import Any
from app.repositories.postgresql.connection import get_db_cursor


class ProductRepository:
    @staticmethod
    def list_products(
        supplier_id: int | None = None,
        category: str | None = None,
        limit: int = 50,
        offset: int = 0
    ) -> list[dict[str, Any]]:
        conditions = []
        params: list[Any] = []

        if supplier_id is not None:
            conditions.append("p.supplier_id = %s")
            params.append(supplier_id)

        if category is not None:
            conditions.append("LOWER(p.category) = LOWER(%s)")
            params.append(category)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"""
            SELECT p.product_id, p.supplier_id, p.product_name, p.hsn_code,
                   p.unit, p.category, p.created_at, s.supplier_name
            FROM product p
            LEFT JOIN supplier s ON p.supplier_id = s.supplier_id
            {where_clause}
            ORDER BY p.product_id
            LIMIT %s OFFSET %s;
        """
        params.extend([limit, offset])

        with get_db_cursor() as cur:
            cur.execute(query, tuple(params))
            return cur.fetchall()
