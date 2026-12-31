from typing import Any
from app.core.security import generate_secure_token, hash_password
from app.repositories.postgresql.connection import get_db_cursor


class DuplicateBusinessError(Exception):
    """Raised when a business GSTIN or primary admin email already exists."""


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

    @staticmethod
    def create_business(
        *,
        business_name: str,
        industry_type: str,
        city: str,
        state: str,
        pin_code: str,
        gstin: str | None = None,
        phone: str | None = None,
        address: str | None = None,
        email: str | None = None,
    ) -> dict[str, Any]:
        """
        Persist a new enterprise in `business` and register its primary admin user
        in `app_user` within the same PostgreSQL transaction so document uploads
        and business-scoped queries work immediately.
        """
        location_part = f"{city.strip()}, {state.strip()} - {pin_code.strip()}"
        formatted_address = f"{address.strip()}, {location_part}" if address and address.strip() else location_part
        clean_gstin = gstin.strip().upper() if gstin and gstin.strip() else None
        clean_phone = phone.strip() if phone and phone.strip() else None
        clean_email = email.strip().lower() if email and email.strip() else None
        admin_name = f"{business_name.strip()} Admin"[:150]
        placeholder_hash = hash_password(generate_secure_token(16))

        with get_db_cursor() as cur:
            if clean_gstin:
                cur.execute(
                    "SELECT business_id FROM business WHERE UPPER(gstin) = UPPER(%s) LIMIT 1;",
                    (clean_gstin,),
                )
                if cur.fetchone():
                    raise DuplicateBusinessError(f"A business with GSTIN '{clean_gstin}' is already registered.")

            if clean_email:
                cur.execute(
                    "SELECT user_id FROM app_user WHERE LOWER(email) = LOWER(%s) LIMIT 1;",
                    (clean_email,),
                )
                if cur.fetchone():
                    raise DuplicateBusinessError(f"Email '{clean_email}' is already registered to an existing user.")

            cur.execute(
                """
                INSERT INTO business (business_name, gstin, industry_type, phone, address)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING business_id, business_name, gstin, industry_type, phone, address, created_at;
                """,
                (business_name.strip(), clean_gstin, industry_type.strip(), clean_phone, formatted_address),
            )
            created_business = cur.fetchone()
            new_biz_id = int(created_business["business_id"])
            user_email = clean_email or f"system-biz-{new_biz_id}@documind.local"

            cur.execute(
                """
                INSERT INTO app_user (business_id, name, email, password_hash, role, phone)
                VALUES (%s, %s, %s, %s, 'admin', %s);
                """,
                (
                    new_biz_id,
                    admin_name,
                    user_email,
                    placeholder_hash,
                    clean_phone,
                ),
            )

            return created_business
