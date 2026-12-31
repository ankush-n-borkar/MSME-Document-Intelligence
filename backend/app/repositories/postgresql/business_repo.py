from typing import Any
from app.repositories.postgresql.connection import get_db_cursor


class BusinessRepository:
    @staticmethod
    def list_businesses(limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        query = """
            SELECT business_id, business_name, gstin, industry_type, phone, address, created_at
            FROM business
            ORDER BY business_id
            LIMIT %s OFFSET %s;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (limit, offset))
            return cur.fetchall()

    @staticmethod
    def get_business_by_id(business_id: int) -> dict[str, Any] | None:
        query = """
            SELECT business_id, business_name, gstin, industry_type, phone, address, created_at
            FROM business
            WHERE business_id = %s;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (business_id,))
            return cur.fetchone()
