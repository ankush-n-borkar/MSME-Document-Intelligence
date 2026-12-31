"""Initialize and verify the documented MongoDB demo mapping via PyMongo.

This is a local fallback for environments where MongoDB Server is installed
without mongosh. It refuses to seed non-empty collections.
"""

from __future__ import annotations

from datetime import datetime, timezone
import sys
from pathlib import Path

import psycopg
from pymongo import MongoClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings


def dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def validators() -> dict[str, dict]:
    def schema(required: list[str], properties: dict) -> dict:
        return {
            "validator": {
                "$jsonSchema": {
                    "bsonType": "object",
                    "required": required,
                    "properties": properties,
                }
            },
            "validationLevel": "moderate",
            "validationAction": "warn",
        }

    return {
        "document_versions": schema(
            ["version_id", "document_id", "version_no", "file_path", "ocr_text", "extracted_json", "created_at"],
            {
                "version_id": {"bsonType": "int"},
                "document_id": {"bsonType": "int"},
                "version_no": {"bsonType": "int", "minimum": 1},
                "file_path": {"bsonType": "string"},
                "ocr_text": {"bsonType": "string"},
                "extracted_json": {"bsonType": "object"},
                "created_at": {"bsonType": "date"},
            },
        ),
        "processing_logs": schema(
            ["log_id", "document_id", "model_id", "status", "processing_time", "created_at"],
            {
                "log_id": {"bsonType": "int"},
                "document_id": {"bsonType": "int"},
                "model_id": {"bsonType": "int"},
                "status": {"bsonType": "string", "enum": ["started", "completed", "failed", "partial"]},
                "processing_time": {"bsonType": ["double", "int", "long"], "minimum": 0},
                "error_message": {"bsonType": ["string", "null"]},
                "created_at": {"bsonType": "date"},
                "metadata": {"bsonType": "object"},
            },
        ),
        "extraction_results": schema(
            ["document_id", "model_id", "document_type", "fields", "created_at"],
            {
                "document_id": {"bsonType": "int"},
                "model_id": {"bsonType": "int"},
                "document_type": {"bsonType": "string"},
                "fields": {"bsonType": "object"},
                "created_at": {"bsonType": "date"},
            },
        ),
        "ocr_results": schema(
            ["document_id", "pages", "created_at"],
            {
                "document_id": {"bsonType": "int"},
                "pages": {"bsonType": "array"},
                "created_at": {"bsonType": "date"},
            },
        ),
    }


def sample_documents() -> dict[str, list[dict]]:
    stamp = datetime(2026, 8, 5, 10, 30, tzinfo=timezone.utc)
    versions = [
        {
            "version_id": 1, "document_id": 1, "version_no": 1,
            "file_path": "storage/uploads/2026/08/INV_TCI_2026_001.pdf",
            "ocr_text": "TAX INVOICE\nTech Components India Pvt Ltd\nInvoice No: TCI/2026-27/1047\nTotal Amount: 26,845.00",
            "extracted_json": {"invoice_number": "TCI/2026-27/1047", "total_amount": 26845.0},
            "created_at": stamp,
        },
        {
            "version_id": 2, "document_id": 1, "version_no": 2,
            "file_path": "storage/uploads/2026/08/INV_TCI_2026_001.pdf",
            "ocr_text": "TAX INVOICE\nTech Components India Pvt Ltd\nInvoice No: TCI/2026-27/1047\nTotal Amount: 26,845.00",
            "extracted_json": {"invoice_number": "TCI/2026-27/1047", "total_amount": 26845.0, "user_verified": True},
            "created_at": dt("2026-08-05T11:05:00Z"),
        },
        {
            "version_id": 3, "document_id": 2, "version_no": 1,
            "file_path": "storage/uploads/2026/08/INV_GES_2026_002.pdf",
            "ocr_text": "GLOBAL ELECTRONICS SUPPLY\nInvoice No: GES/INV/2026/0523\nTotal: INR 41,440.00",
            "extracted_json": {"invoice_number": "GES/INV/2026/0523", "total_amount": 41440.0},
            "created_at": dt("2026-08-12T11:16:00Z"),
        },
        {
            "version_id": 4, "document_id": 3, "version_no": 1,
            "file_path": "storage/uploads/2026/08/PO_TCI_2026_001.pdf",
            "ocr_text": "PURCHASE ORDER\nOrder No: SE/PO/2026/0021\nOrder Total: 24,200.00",
            "extracted_json": {"po_number": "SE/PO/2026/0021", "total_amount": 24200.0},
            "created_at": dt("2026-08-20T09:46:00Z"),
        },
        {
            "version_id": 5, "document_id": 6, "version_no": 1,
            "file_path": "storage/uploads/2026/09/QT_GES_2026_001.pdf",
            "ocr_text": "QUOTATION ESTIMATE\nRef: QT-2026-0911\nEstimated Total: 35,000.00",
            "extracted_json": {"quotation_number": "QT-2026-0911", "estimated_amount": 35000.0},
            "created_at": dt("2026-09-18T15:32:00Z"),
        },
        {
            "version_id": 6, "document_id": 8, "version_no": 1,
            "file_path": "storage/uploads/2026/08/INV_AYM_2026_001.pdf",
            "ocr_text": "AHMEDABAD YARN MILLS\nInvoice: AYM/TAX/26-27/0312\nTotal Amount: Rs. 29,425.00",
            "extracted_json": {"invoice_number": "AYM/TAX/26-27/0312", "total_amount": 29425.0},
            "created_at": dt("2026-08-08T10:02:00Z"),
        },
    ]
    log_rows = [
        (101, 1, 1, "completed", 3250.5, None, {"pages": 1, "words_detected": 284, "mean_confidence": 0.948}),
        (102, 1, 2, "completed", 420.0, None, {"predicted_class": "invoice", "class_probability": 0.992}),
        (103, 1, 3, "completed", 1140.2, None, {"extracted_fields_count": 5}),
        (104, 2, 1, "completed", 2980.0, None, {"pages": 1, "words_detected": 195, "mean_confidence": 0.912}),
        (105, 2, 3, "completed", 980.0, None, {"extracted_fields_count": 4}),
        (106, 3, 1, "completed", 3120.0, None, {"pages": 1, "words_detected": 220, "mean_confidence": 0.978}),
        (107, 6, 1, "completed", 4150.0, None, {"pages": 1, "words_detected": 145, "mean_confidence": 0.895}),
        (108, 6, 3, "partial", 1420.0, "Low confidence; flagged for human verification", {"extracted_fields_count": 3, "requires_review": True}),
        (109, 14, 1, "completed", 3850.0, None, {"pages": 1, "words_detected": 160, "mean_confidence": 0.880}),
        (110, 20, 1, "failed", 1200.0, "OCR processing failed: unreadable or corrupted scan", {"pages": 0, "error_code": "OCR_ERR_EMPTY_TOKEN_STREAM"}),
    ]
    logs = [
        {
            "log_id": lid, "document_id": did, "model_id": mid, "status": status,
            "processing_time": duration, "error_message": message,
            "created_at": dt(f"2026-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}Z"),
            "metadata": metadata,
        }
        for (lid, did, mid, status, duration, message, metadata), (month, day, hour, minute, second)
        in zip(log_rows, [(8, 5, 10, 30, 15), (8, 5, 10, 30, 16), (8, 5, 10, 30, 18),
                          (8, 12, 11, 15, 20), (8, 12, 11, 15, 23), (8, 20, 9, 45, 20),
                          (9, 18, 15, 30, 25), (9, 18, 15, 30, 28), (10, 10, 11, 0, 20),
                          (10, 15, 15, 0, 20)])
    ]
    extractions = [
        {"document_id": 1, "model_id": 3, "document_type": "invoice", "fields": {
            "invoice_number": {"value": "TCI/2026-27/1047", "confidence": 0.98},
            "total_amount": {"value": 26845.0, "confidence": 0.92}},
         "created_at": stamp},
        {"document_id": 2, "model_id": 3, "document_type": "invoice", "fields": {
            "invoice_number": {"value": "GES/INV/2026/0523", "confidence": 0.955},
            "total_amount": {"value": 41440.0, "confidence": 0.91}},
         "created_at": dt("2026-08-12T11:15:23Z")},
        {"document_id": 6, "model_id": 3, "document_type": "quotation", "fields": {
            "quotation_number": {"value": "QT-2026-0911", "confidence": 0.895},
            "estimated_amount": {"value": 35000.0, "confidence": 0.84}},
         "created_at": dt("2026-09-18T15:30:28Z")},
        {"document_id": 14, "model_id": 3, "document_type": "quotation", "fields": {
            "quotation_number": {"value": "QT-AYM-041", "confidence": 0.88},
            "estimated_amount": {"value": 42000.0, "confidence": 0.825}},
         "created_at": dt("2026-10-10T11:00:25Z")},
    ]
    ocr = [
        {"document_id": 1, "pages": [{"page_number": 1, "text": versions[0]["ocr_text"],
          "raw_blocks": [{"text": "TAX INVOICE", "confidence": 0.995, "bbox": [[50, 30], [200, 30], [200, 55], [50, 55]]}]}],
         "created_at": stamp},
        {"document_id": 2, "pages": [{"page_number": 1, "text": versions[2]["ocr_text"],
          "raw_blocks": [{"text": "GLOBAL ELECTRONICS SUPPLY", "confidence": 0.988, "bbox": [[50, 30], [320, 30], [320, 55], [50, 55]]}]}],
         "created_at": dt("2026-08-12T11:15:20Z")},
    ]
    return {
        "document_versions": versions,
        "processing_logs": logs,
        "extraction_results": extractions,
        "ocr_results": ocr,
    }


def main() -> None:
    with psycopg.connect(settings.postgres_conn_str) as conn:
        ids = {row[0] for row in conn.execute("SELECT document_id FROM document")}

    client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    database = client[settings.MONGO_DB]
    validators_by_collection = validators()
    for name, options in validators_by_collection.items():
        if name not in database.list_collection_names():
            database.create_collection(name, **options)

    indexes = {
        "document_versions": [
            ([('document_id', 1), ('version_no', 1)], {"unique": True, "name": "idx_docversion_doc_ver_unique"}),
            ([('document_id', 1), ('version_no', -1)], {"name": "idx_docversion_latest"}),
            ([('version_id', 1)], {"unique": True, "name": "idx_docversion_version_id_unique"}),
        ],
        "processing_logs": [
            ([('document_id', 1), ('created_at', -1)], {"name": "idx_proclog_doc_created"}),
            ([('status', 1)], {"name": "idx_proclog_status"}),
            ([('model_id', 1), ('status', 1)], {"name": "idx_proclog_model_status"}),
            ([('log_id', 1)], {"unique": True, "name": "idx_proclog_log_id_unique"}),
        ],
        "extraction_results": [
            ([('document_id', 1)], {"unique": True, "name": "idx_extract_doc_id_unique"}),
            ([('document_type', 1)], {"name": "idx_extract_type"}),
        ],
        "ocr_results": [
            ([('document_id', 1)], {"unique": True, "name": "idx_ocr_doc_id_unique"}),
        ],
    }
    for name, definitions in indexes.items():
        for keys, options in definitions:
            database[name].create_index(keys, **options)

    fixtures = sample_documents()
    references = {
        int(row["document_id"])
        for records in fixtures.values()
        for row in records
    }
    missing = sorted(references - ids)
    if missing:
        raise RuntimeError(f"Mongo fixtures reference absent PostgreSQL documents: {missing}")

    for name, records in fixtures.items():
        collection = database[name]
        if collection.count_documents({}) == 0:
            collection.insert_many(records)
        else:
            raise RuntimeError(f"Refusing to duplicate seed data in non-empty collection {name}")

    for name in validators_by_collection:
        print(f"{name}: documents={database[name].count_documents({})}; indexes={len(database[name].index_information())}")
    print("MongoDB ping: PASS")
    print(f"PostgreSQL document IDs referenced by seeds: {sorted(references)}")
    print("Processing log aggregation:")
    for row in database.processing_logs.aggregate([
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ]):
        print(row)
    client.close()


if __name__ == "__main__":
    main()
