from datetime import datetime
from typing import Any
from app.repositories.mongodb.connection import get_collection


class MongoExtractionRepository:
    COLLECTION_NAME = "extraction_results"

    @classmethod
    def get_by_document(cls, document_id: int) -> dict[str, Any] | None:
        coll = get_collection(cls.COLLECTION_NAME)
        doc = coll.find_one({"document_id": document_id}, {"_id": 0})
        return doc

    @classmethod
    def upsert_extraction(
        cls,
        document_id: int,
        model_id: int,
        document_type: str,
        fields: dict[str, Any]
    ) -> dict[str, Any]:
        coll = get_collection(cls.COLLECTION_NAME)
        record = {
            "document_id": document_id,
            "model_id": model_id,
            "document_type": document_type,
            "fields": fields,
            "updated_at": datetime.utcnow()
        }
        coll.update_one(
            {"document_id": document_id},
            {"$set": record, "$setOnInsert": {"created_at": datetime.utcnow()}},
            upsert=True
        )
        return record

    @classmethod
    def delete_by_document(cls, document_id: int) -> int:
        coll = get_collection(cls.COLLECTION_NAME)
        return int(coll.delete_many({"document_id": document_id}).deleted_count)
