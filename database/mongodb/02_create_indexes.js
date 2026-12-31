/**
 * 02_create_indexes.js
 * Index Creation for MongoDB Collections
 * Database: msme_document_intelligence_nosql
 *
 * Establishes optimized indexes on foreign reference fields (document_id, model_id),
 * timestamps, and status flags to support high-performance lookup and aggregation.
 */

db = db.getSiblingDB("msme_document_intelligence_nosql");

print("======================================================");
print("Creating indexes on MongoDB collections...");
print("======================================================");

// ── 1. document_versions indexes ─────────────────────────────
// Unique compound index on (document_id, version_no) to prevent duplicate version numbers
db.document_versions.createIndex(
  { document_id: 1, version_no: 1 },
  { unique: true, name: "idx_docversion_doc_ver_unique" }
);

// Fast lookup by document_id sorted by newest version
db.document_versions.createIndex(
  { document_id: 1, version_no: -1 },
  { name: "idx_docversion_latest" }
);

// Unique index on version_id
db.document_versions.createIndex(
  { version_id: 1 },
  { unique: true, name: "idx_docversion_version_id_unique" }
);

print("✓ document_versions indexes created");


// ── 2. processing_logs indexes ───────────────────────────────
// Primary search path: finding all processing logs for a specific document
db.processing_logs.createIndex(
  { document_id: 1, created_at: -1 },
  { name: "idx_proclog_doc_created" }
);

// Filtering logs by execution status (e.g. finding failures)
db.processing_logs.createIndex(
  { status: 1 },
  { name: "idx_proclog_status" }
);

// Grouping and reporting by model
db.processing_logs.createIndex(
  { model_id: 1, status: 1 },
  { name: "idx_proclog_model_status" }
);

// Unique index on log_id
db.processing_logs.createIndex(
  { log_id: 1 },
  { unique: true, name: "idx_proclog_log_id_unique" }
);

print("✓ processing_logs indexes created");


// ── 3. extraction_results indexes ────────────────────────────
// Quick retrieval of extraction results by PostgreSQL document ID
db.extraction_results.createIndex(
  { document_id: 1 },
  { unique: true, name: "idx_extract_doc_id_unique" }
);

// Index on document type for classification lookups
db.extraction_results.createIndex(
  { document_type: 1 },
  { name: "idx_extract_type" }
);

print("✓ extraction_results indexes created");


// ── 4. ocr_results indexes ───────────────────────────────────
// Retrieval of OCR text blocks by PostgreSQL document ID
db.ocr_results.createIndex(
  { document_id: 1 },
  { unique: true, name: "idx_ocr_doc_id_unique" }
);

print("✓ ocr_results indexes created");

print("======================================================");
print("Index creation complete. Current indexes summary:");
print("------------------------------------------------------");
print("document_versions: ");
printjson(db.document_versions.getIndexes());
print("processing_logs: ");
printjson(db.processing_logs.getIndexes());
print("======================================================");
