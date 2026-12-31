from datetime import datetime
from typing import Any
from app.repositories.mongodb.connection import get_collection, get_next_sequence


class MongoVersionRepository:
    COLLECTION_NAME = "document_versions"

    @classmethod
    def get_versions_by_document(cls, document_id: int) -> list[dict[str, Any]]:
        coll = get_collection(cls.COLLECTION_NAME)
        cursor = coll.find({"document_id": document_id}, {"_id": 0}).sort("version_no", 1)
        return list(cursor)

    @classmethod
    def get_latest_version(cls, document_id: int) -> dict[str, Any] | None:
        coll = get_collection(cls.COLLECTION_NAME)
        doc = coll.find_one({"document_id": document_id}, {"_id": 0}, sort=[("version_no", -1)])
        return doc

    @classmethod
    def create_version(
        cls,
        document_id: int,
        file_path: str,
        ocr_text: str,
        extracted_json: dict[str, Any]
    ) -> dict[str, Any]:
        coll = get_collection(cls.COLLECTION_NAME)
        # Find current highest version_no for this document
        latest = cls.get_latest_version(document_id)
        next_ver = (latest["version_no"] + 1) if latest else 1

        # Allocate atomic sequence ID so deletions/concurrency never collide
        version_id = get_next_sequence(cls.COLLECTION_NAME, cls.COLLECTION_NAME, "version_id")

        record = {
            "version_id": version_id,
            "document_id": document_id,
            "version_no": next_ver,
            "file_path": file_path,
            "ocr_text": ocr_text,
            "extracted_json": extracted_json,
            "created_at": datetime.utcnow()
        }
        coll.insert_one(record)
        record.pop("_id", None)
        return record

    @classmethod
    def delete_by_document(cls, document_id: int) -> int:
        coll = get_collection(cls.COLLECTION_NAME)
        return int(coll.delete_many({"document_id": document_id}).deleted_count)
