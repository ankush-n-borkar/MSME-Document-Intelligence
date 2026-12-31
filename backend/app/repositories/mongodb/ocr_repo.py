from datetime import datetime
from typing import Any
from app.repositories.mongodb.connection import get_collection


class MongoOCRRepository:
    COLLECTION_NAME = "ocr_results"

    @classmethod
    def get_by_document(cls, document_id: int) -> dict[str, Any] | None:
        coll = get_collection(cls.COLLECTION_NAME)
        return coll.find_one({"document_id": document_id}, {"_id": 0})

    @classmethod
    def upsert_ocr_result(
        cls,
        document_id: int,
        pages: list[dict[str, Any]],
    ) -> dict[str, Any]:
        coll = get_collection(cls.COLLECTION_NAME)
        now = datetime.utcnow()
        record = {
            "document_id": document_id,
            "pages": pages,
            "created_at": now,
        }
        coll.update_one(
            {"document_id": document_id},
            {"$set": record},
            upsert=True,
        )
        return record

    @classmethod
    def delete_by_document(cls, document_id: int) -> int:
        coll = get_collection(cls.COLLECTION_NAME)
        return int(coll.delete_many({"document_id": document_id}).deleted_count)
