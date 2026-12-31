from datetime import datetime, timezone
from app.repositories.mongodb.connection import get_collection


class MongoArchiveRepository:
    """Tracks soft-archived document IDs in MongoDB when SQL archive columns are not yet migrated."""

    COLLECTION_NAME = "document_archives"

    @classmethod
    def set_archived(cls, document_id: int, archived: bool) -> dict:
        coll = get_collection(cls.COLLECTION_NAME)
        now = datetime.now(timezone.utc)
        if archived:
            coll.update_one(
                {"document_id": document_id},
                {"$set": {"document_id": document_id, "is_archived": True, "archived_at": now}},
                upsert=True,
            )
            return {"document_id": document_id, "is_archived": True, "archived_at": now}
        coll.delete_one({"document_id": document_id})
        return {"document_id": document_id, "is_archived": False, "archived_at": None}

    @classmethod
    def get_archived_map(cls) -> dict[int, datetime | None]:
        coll = get_collection(cls.COLLECTION_NAME)
        cursor = coll.find({"is_archived": True}, {"_id": 0, "document_id": 1, "archived_at": 1})
        return {int(doc["document_id"]): doc.get("archived_at") for doc in cursor if "document_id" in doc}

    @classmethod
    def get_archived_ids(cls) -> set[int]:
        return set(cls.get_archived_map().keys())

    @classmethod
    def delete_by_document(cls, document_id: int) -> int:
        coll = get_collection(cls.COLLECTION_NAME)
        return int(coll.delete_many({"document_id": document_id}).deleted_count)
