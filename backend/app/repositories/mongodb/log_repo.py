from datetime import datetime
from typing import Any
from app.repositories.mongodb.connection import get_collection, get_next_sequence


class MongoLogRepository:
    COLLECTION_NAME = "processing_logs"

    @classmethod
    def get_logs_by_document(cls, document_id: int) -> list[dict[str, Any]]:
        coll = get_collection(cls.COLLECTION_NAME)
        cursor = coll.find({"document_id": document_id}, {"_id": 0}).sort("created_at", 1)
        return list(cursor)

    @classmethod
    def find_document_ids_by_sha256(cls, sha256: str) -> list[int]:
        coll = get_collection(cls.COLLECTION_NAME)
        cursor = coll.find(
            {"metadata.sha256": sha256},
            {"_id": 0, "document_id": 1},
        )
        return sorted({int(doc["document_id"]) for doc in cursor if "document_id" in doc})

    @classmethod
    def create_log(
        cls,
        document_id: int,
        model_id: int,
        status: str,
        processing_time: float,
        error_message: str | None = None,
        metadata: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        coll = get_collection(cls.COLLECTION_NAME)
        log_id = get_next_sequence(cls.COLLECTION_NAME, cls.COLLECTION_NAME, "log_id")

        record = {
            "log_id": log_id,
            "document_id": document_id,
            "model_id": model_id,
            "status": status,
            "processing_time": processing_time,
            "error_message": error_message,
            "created_at": datetime.utcnow(),
            "metadata": metadata or {}
        }
        coll.insert_one(record)
        record.pop("_id", None)
        return record

    @classmethod
    def delete_by_document(cls, document_id: int) -> int:
        coll = get_collection(cls.COLLECTION_NAME)
        return int(coll.delete_many({"document_id": document_id}).deleted_count)
