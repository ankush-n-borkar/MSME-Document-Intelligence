from typing import Any
from app.repositories.postgresql.connection import get_db_cursor


class DocumentItemRepository:
    @staticmethod
    def get_items_by_document(document_id: int) -> list[dict[str, Any]]:
        query = """
            SELECT di.document_item_id, di.document_id, di.product_id,
                   di.description, di.quantity, di.unit_price,
                   di.tax_amount, di.discount, p.product_name
            FROM document_item di
            LEFT JOIN product p ON di.product_id = p.product_id
            WHERE di.document_id = %s
            ORDER BY di.document_item_id;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (document_id,))
            return cur.fetchall()

    @staticmethod
    def _match_product_id(cur: Any, description: str) -> int | None:
        if not description or len(description.strip()) < 3:
            return None
        cur.execute(
            """
            SELECT product_id
            FROM product
            WHERE LOWER(product_name) = LOWER(%s)
               OR LOWER(product_name) LIKE LOWER(%s)
               OR LOWER(%s) LIKE '%%' || LOWER(product_name) || '%%'
            ORDER BY product_id
            LIMIT 1;
            """,
            (description.strip(), f"%{description.strip()}%", description.strip()),
        )
        row = cur.fetchone()
        return int(row["product_id"]) if row else None

    @staticmethod
    def replace_document_items(
        document_id: int,
        items: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Replace OCR-extracted line items in PostgreSQL document_item for a document."""
        delete_query = "DELETE FROM document_item WHERE document_id = %s;"
        insert_query = """
            INSERT INTO document_item (
                document_id, product_id, description,
                quantity, unit_price, tax_amount, discount
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING document_item_id, document_id, product_id,
                      description, quantity, unit_price, tax_amount, discount;
        """
        inserted: list[dict[str, Any]] = []
        with get_db_cursor() as cur:
            cur.execute(delete_query, (document_id,))
            for item in items:
                desc = str(item.get("description") or "").strip()
                product_id = item.get("product_id")
                if product_id is None and desc:
                    product_id = DocumentItemRepository._match_product_id(cur, desc)
                cur.execute(
                    insert_query,
                    (
                        document_id,
                        product_id,
                        desc,
                        item.get("quantity"),
                        item.get("unit_price"),
                        item.get("tax_amount") or 0.0,
                        item.get("discount") or 0.0,
                    ),
                )
                row = cur.fetchone()
                if row:
                    inserted.append(row)
        return inserted
