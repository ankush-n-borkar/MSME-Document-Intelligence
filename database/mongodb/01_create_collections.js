/**
 * 01_create_collections.js
 * MongoDB Collection Setup with JSON Schema Validators
 * Database: msme_document_intelligence_nosql
 *
 * Can be executed via mongosh:
 *   mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" 01_create_collections.js
 * Or pasted directly into MongoDB Compass / mongosh interactive prompt.
 */

// Switch to target database
db = db.getSiblingDB("msme_document_intelligence_nosql");

print("======================================================");
print("Initializing MongoDB collections for MSME Document Intelligence...");
print("======================================================");

// ── 1. document_versions ──────────────────────────────────────
// Stores versioned snapshots of OCR text and full extracted JSON.
// References PostgreSQL document.document_id.
try {
  db.createCollection("document_versions", {
    validator: {
      $jsonSchema: {
        bsonType: "object",
        required: [
          "version_id",
          "document_id",
          "version_no",
          "file_path",
          "ocr_text",
          "extracted_json",
          "created_at"
        ],
        properties: {
          version_id: {
            bsonType: "int",
            description: "Unique integer identifier for version snapshot"
          },
          document_id: {
            bsonType: "int",
            description: "PostgreSQL document.document_id reference (required)"
          },
          version_no: {
            bsonType: "int",
            minimum: 1,
            description: "Sequential version number starting from 1"
          },
          file_path: {
            bsonType: "string",
            description: "Physical or storage path to the uploaded document file"
          },
          ocr_text: {
            bsonType: "string",
            description: "Raw unedited OCR text transcribed from the document"
          },
          extracted_json: {
            bsonType: "object",
            description: "Unstructured or semi-structured JSON returned by extraction model"
          },
          created_at: {
            bsonType: "date",
            description: "Timestamp when this version snapshot was recorded"
          }
        }
      }
    },
    validationLevel: "moderate",
    validationAction: "warn"
  });
  print("✓ Created collection: document_versions with schema validator");
} catch (e) {
  print("! Collection document_versions already exists or error: " + e.message);
}

// ── 2. processing_logs ────────────────────────────────────────
// Stores fine-grained operational logs from AI models and pipeline stages.
// References PostgreSQL document.document_id and model.model_id.
try {
  db.createCollection("processing_logs", {
    validator: {
      $jsonSchema: {
        bsonType: "object",
        required: [
          "log_id",
          "document_id",
          "model_id",
          "status",
          "processing_time",
          "created_at"
        ],
        properties: {
          log_id: {
            bsonType: "int",
            description: "Unique integer identifier for processing log record"
          },
          document_id: {
            bsonType: "int",
            description: "PostgreSQL document.document_id reference (required)"
          },
          model_id: {
            bsonType: "int",
            description: "PostgreSQL model.model_id reference (required)"
          },
          status: {
            bsonType: "string",
            enum: ["started", "completed", "failed", "partial"],
            description: "Execution status of the model task"
          },
          processing_time: {
            bsonType: ["double", "int", "long"],
            minimum: 0,
            description: "Processing duration in milliseconds"
          },
          error_message: {
            bsonType: ["string", "null"],
            description: "Error trace or explanation if task status is failed"
          },
          created_at: {
            bsonType: "date",
            description: "Timestamp of log event generation"
          },
          metadata: {
            bsonType: "object",
            description: "Optional model execution metadata (e.g. pages, word counts)"
          }
        }
      }
    },
    validationLevel: "moderate",
    validationAction: "warn"
  });
  print("✓ Created collection: processing_logs with schema validator");
} catch (e) {
  print("! Collection processing_logs already exists or error: " + e.message);
}

// ── 3. extraction_results ─────────────────────────────────────
// Approved in SCHEMA_MAPPING.md §3.4: preserves full AI model JSON output
// with bounding boxes, confidence matrices, and raw candidate tokens.
try {
  db.createCollection("extraction_results", {
    validator: {
      $jsonSchema: {
        bsonType: "object",
        required: ["document_id", "model_id", "document_type", "fields", "created_at"],
        properties: {
          document_id: {
            bsonType: "int",
            description: "PostgreSQL document.document_id reference"
          },
          model_id: {
            bsonType: "int",
            description: "PostgreSQL model.model_id reference"
          },
          document_type: {
            bsonType: "string",
            description: "Classified category (invoice, purchase_order, etc.)"
          },
          fields: {
            bsonType: "object",
            description: "Dynamic map of extracted field names, raw tokens, and scores"
          },
          created_at: {
            bsonType: "date",
            description: "Extraction timestamp"
          }
        }
      }
    },
    validationLevel: "moderate",
    validationAction: "warn"
  });
  print("✓ Created collection: extraction_results with schema validator");
} catch (e) {
  print("! Collection extraction_results already exists or error: " + e.message);
}

// ── 4. ocr_results ────────────────────────────────────────────
// Approved in SCHEMA_MAPPING.md §3.3: stores raw PaddleOCR polygon bounding
// boxes, per-word coordinates, and block confidences.
try {
  db.createCollection("ocr_results", {
    validator: {
      $jsonSchema: {
        bsonType: "object",
        required: ["document_id", "pages", "created_at"],
        properties: {
          document_id: {
            bsonType: "int",
            description: "PostgreSQL document.document_id reference"
          },
          pages: {
            bsonType: "array",
            description: "Per-page text blocks and bounding polygon arrays"
          },
          created_at: {
            bsonType: "date",
            description: "OCR run timestamp"
          }
        }
      }
    },
    validationLevel: "moderate",
    validationAction: "warn"
  });
  print("✓ Created collection: ocr_results with schema validator");
} catch (e) {
  print("! Collection ocr_results already exists or error: " + e.message);
}

print("======================================================");
print("Collection initialization complete.");
print("======================================================");
