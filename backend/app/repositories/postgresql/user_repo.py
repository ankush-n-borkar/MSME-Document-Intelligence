from typing import Any

from app.repositories.postgresql.connection import get_db_cursor


class UserRepository:
    @staticmethod
    def list_users(business_id: int | None = None) -> list[dict[str, Any]]:
        query = """
            SELECT u.user_id, u.business_id, u.name, u.email, u.role, u.phone,
                   u.created_at, b.business_name
            FROM app_user u
            JOIN business b ON b.business_id = u.business_id
        """
        params: list[Any] = []
        if business_id is not None:
            query += " WHERE u.business_id = %s"
            params.append(business_id)
        query += " ORDER BY u.user_id"
        with get_db_cursor() as cur:
            cur.execute(query, tuple(params))
            return cur.fetchall()
