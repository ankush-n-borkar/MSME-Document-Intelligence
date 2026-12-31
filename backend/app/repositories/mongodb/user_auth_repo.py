from datetime import datetime, timezone
from typing import Any
from app.repositories.mongodb.connection import get_collection


class MongoUserAuthRepository:
    """
    Stores extended RBAC metadata (manager/reviewer role overrides when SQL CHECK is un-migrated,
    account active status, last login timestamp) and revoked JWT IDs for logout.
    """

    PROFILE_COLLECTION = "user_auth_profiles"
    REVOKED_COLLECTION = "revoked_tokens"

    @classmethod
    def get_profile(cls, user_id: int) -> dict[str, Any] | None:
        coll = get_collection(cls.PROFILE_COLLECTION)
        return coll.find_one({"user_id": user_id}, {"_id": 0})

    @classmethod
    def get_all_profiles(cls) -> dict[int, dict[str, Any]]:
        coll = get_collection(cls.PROFILE_COLLECTION)
        return {
            int(doc["user_id"]): doc
            for doc in coll.find({}, {"_id": 0})
            if "user_id" in doc
        }

    @classmethod
    def upsert_profile(
        cls,
        user_id: int,
        *,
        effective_role: str | None = None,
        is_active: bool | None = None,
        last_login_at: datetime | None = None,
    ) -> dict[str, Any]:
        coll = get_collection(cls.PROFILE_COLLECTION)
        updates: dict[str, Any] = {"updated_at": datetime.now(timezone.utc)}
        if effective_role is not None:
            updates["effective_role"] = effective_role
        if is_active is not None:
            updates["is_active"] = is_active
        if last_login_at is not None:
            updates["last_login_at"] = last_login_at
        coll.update_one(
            {"user_id": user_id},
            {"$set": updates, "$setOnInsert": {"user_id": user_id}},
            upsert=True,
        )
        return coll.find_one({"user_id": user_id}, {"_id": 0}) or {"user_id": user_id, **updates}

    @classmethod
    def revoke_token(cls, jti: str, exp_ts: int) -> None:
        coll = get_collection(cls.REVOKED_COLLECTION)
        coll.update_one(
            {"jti": jti},
            {"$set": {"jti": jti, "exp": exp_ts, "revoked_at": datetime.now(timezone.utc)}},
            upsert=True,
        )

    @classmethod
    def is_token_revoked(cls, jti: str) -> bool:
        coll = get_collection(cls.REVOKED_COLLECTION)
        return coll.find_one({"jti": jti}, {"_id": 1}) is not None
