from datetime import datetime, timezone
from typing import Any

from app.core.security import ROLE_PERMISSIONS
from app.repositories.mongodb.user_auth_repo import MongoUserAuthRepository
from app.repositories.postgresql.connection import get_db_cursor


class UserRepository:
    _extended_cols_cached: bool | None = None

    @classmethod
    def has_extended_auth_columns(cls) -> bool:
        if cls._extended_cols_cached is None:
            try:
                with get_db_cursor() as cur:
                    cur.execute(
                        """
                        SELECT COUNT(*)::int AS cnt
                        FROM information_schema.columns
                        WHERE table_name = 'app_user'
                          AND column_name IN ('is_active', 'last_login_at');
                        """
                    )
                    row = cur.fetchone()
                    cls._extended_cols_cached = bool(row and row.get("cnt", 0) == 2)
            except Exception:
                cls._extended_cols_cached = False
        return cls._extended_cols_cached

    @staticmethod
    def _enrich_user_row(row: dict[str, Any], profile: dict[str, Any] | None = None) -> dict[str, Any]:
        item = dict(row)
        if profile:
            if profile.get("effective_role"):
                item["role"] = profile["effective_role"]
            if "is_active" in profile and not UserRepository.has_extended_auth_columns():
                item["is_active"] = bool(profile["is_active"])
            if profile.get("last_login_at") and not item.get("last_login_at"):
                item["last_login_at"] = profile["last_login_at"]
        item.setdefault("is_active", True)
        item["permissions"] = ROLE_PERMISSIONS.get(item.get("role", "staff"), ROLE_PERMISSIONS["staff"])
        return item

    @staticmethod
    def list_users(business_id: int | None = None) -> list[dict[str, Any]]:
        ext_cols = (
            ", u.is_active, u.last_login_at"
            if UserRepository.has_extended_auth_columns()
            else ", TRUE AS is_active, NULL::timestamptz AS last_login_at"
        )
        query = f"""
            SELECT u.user_id, u.business_id, u.name, u.email, u.role, u.phone,
                   u.created_at, b.business_name{ext_cols}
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
            rows = cur.fetchall()

        profiles: dict[int, dict[str, Any]] = {}
        try:
            profiles = MongoUserAuthRepository.get_all_profiles()
        except Exception:
            pass
        return [UserRepository._enrich_user_row(r, profiles.get(int(r["user_id"]))) for r in rows]

    @staticmethod
    def get_user_by_id(user_id: int, include_password_hash: bool = False) -> dict[str, Any] | None:
        ext_cols = (
            ", u.is_active, u.last_login_at"
            if UserRepository.has_extended_auth_columns()
            else ", TRUE AS is_active, NULL::timestamptz AS last_login_at"
        )
        pwd_col = ", u.password_hash" if include_password_hash else ""
        query = f"""
            SELECT u.user_id, u.business_id, u.name, u.email, u.role, u.phone,
                   u.created_at, b.business_name{ext_cols}{pwd_col}
            FROM app_user u
            JOIN business b ON b.business_id = u.business_id
            WHERE u.user_id = %s;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (user_id,))
            row = cur.fetchone()
        if not row:
            return None
        profile = None
        try:
            profile = MongoUserAuthRepository.get_profile(user_id)
        except Exception:
            pass
        return UserRepository._enrich_user_row(row, profile)

    @staticmethod
    def get_user_by_email(email: str, include_password_hash: bool = True) -> dict[str, Any] | None:
        ext_cols = (
            ", u.is_active, u.last_login_at"
            if UserRepository.has_extended_auth_columns()
            else ", TRUE AS is_active, NULL::timestamptz AS last_login_at"
        )
        pwd_col = ", u.password_hash" if include_password_hash else ""
        query = f"""
            SELECT u.user_id, u.business_id, u.name, u.email, u.role, u.phone,
                   u.created_at, b.business_name{ext_cols}{pwd_col}
            FROM app_user u
            JOIN business b ON b.business_id = u.business_id
            WHERE LOWER(u.email) = LOWER(%s)
            LIMIT 1;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (email.strip(),))
            row = cur.fetchone()
        if not row:
            return None
        profile = None
        try:
            profile = MongoUserAuthRepository.get_profile(int(row["user_id"]))
        except Exception:
            pass
        return UserRepository._enrich_user_row(row, profile)

    @staticmethod
    def has_configured_admin() -> bool:
        """Return True when at least one non-system admin account has a real scrypt password hash."""
        query = """
            SELECT EXISTS (
                SELECT 1
                FROM app_user
                WHERE role = 'admin'
                  AND email NOT LIKE '%%@documind.local'
                  AND password_hash LIKE 'scrypt$%%'
            ) AS configured;
        """
        with get_db_cursor() as cur:
            cur.execute(query)
            row = cur.fetchone()
            return bool(row and row.get("configured"))

    @staticmethod
    def create_user(
        *,
        business_id: int,
        name: str,
        email: str,
        password_hash: str,
        role: str = "staff",
        phone: str | None = None,
    ) -> dict[str, Any]:
        sql_role = role if UserRepository.has_extended_auth_columns() or role in ("admin", "staff") else "staff"
        query = """
            INSERT INTO app_user (business_id, name, email, password_hash, role, phone)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING user_id;
        """
        with get_db_cursor() as cur:
            cur.execute(query, (business_id, name.strip(), email.strip().lower(), password_hash, sql_role, phone))
            new_id = int(cur.fetchone()["user_id"])

        try:
            MongoUserAuthRepository.upsert_profile(new_id, effective_role=role, is_active=True)
        except Exception:
            pass
        return UserRepository.get_user_by_id(new_id)  # type: ignore[return-value]

    @staticmethod
    def update_user(
        user_id: int,
        *,
        business_id: int | None = None,
        name: str | None = None,
        email: str | None = None,
        role: str | None = None,
        phone: str | None = None,
        is_active: bool | None = None,
    ) -> dict[str, Any] | None:
        fields: list[str] = []
        params: list[Any] = []
        if business_id is not None:
            fields.append("business_id = %s")
            params.append(business_id)
        if name is not None:
            fields.append("name = %s")
            params.append(name.strip())
        if email is not None:
            fields.append("email = %s")
            params.append(email.strip().lower())
        if role is not None and (UserRepository.has_extended_auth_columns() or role in ("admin", "staff")):
            fields.append("role = %s")
            params.append(role)
        elif role is not None:
            fields.append("role = %s")
            params.append("staff")
        if phone is not None:
            fields.append("phone = %s")
            params.append(phone.strip() or None)
        if is_active is not None and UserRepository.has_extended_auth_columns():
            fields.append("is_active = %s")
            params.append(is_active)

        if fields:
            params.append(user_id)
            with get_db_cursor() as cur:
                cur.execute(
                    f"UPDATE app_user SET {', '.join(fields)} WHERE user_id = %s;",
                    tuple(params),
                )

        if role is not None or is_active is not None:
            try:
                MongoUserAuthRepository.upsert_profile(
                    user_id,
                    effective_role=role,
                    is_active=is_active,
                )
            except Exception:
                pass
        return UserRepository.get_user_by_id(user_id)

    @staticmethod
    def update_password(user_id: int, new_password_hash: str) -> None:
        with get_db_cursor() as cur:
            cur.execute(
                "UPDATE app_user SET password_hash = %s WHERE user_id = %s;",
                (new_password_hash, user_id),
            )

    @staticmethod
    def record_login(user_id: int) -> None:
        now = datetime.now(timezone.utc)
        if UserRepository.has_extended_auth_columns():
            with get_db_cursor() as cur:
                cur.execute("UPDATE app_user SET last_login_at = %s WHERE user_id = %s;", (now, user_id))
        try:
            MongoUserAuthRepository.upsert_profile(user_id, last_login_at=now)
        except Exception:
            pass
