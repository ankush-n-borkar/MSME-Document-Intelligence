/**
 * 04_queries.js
 * MongoDB Queries and Aggregations for Faculty Demonstration
 * Database: msme_document_intelligence_nosql
 *
 * Demonstrates all required query scenarios:
 * 1. Retrieve document versions by PostgreSQL document_id
 * 2. Retrieve the latest version of a document
 * 3. Retrieve raw OCR output
 * 4. Find low-confidence extraction results (< 0.90)
 * 5. Retrieve failed or partial processing logs
 * 6. Count processed documents by AI model (Aggregation)
 * 7. Group processing logs by execution status (Aggregation)
 * 8. Retrieve complete processing history / pipeline trace of a document
 *
 * To run:
 *   mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" 04_queries.js
 */

db = db.getSiblingDB("msme_document_intelligence_nosql");

print("==================================================================");
print("FACULTY DEMONSTRATION: MONGODB QUERIES & AGGREGATIONS");
print("==================================================================");


// ── 1. Retrieve Document Versions by PostgreSQL document_id ────
print("\n[QUERY 1] Retrieve all versions for PostgreSQL document_id: 1 (Invoice TCI)");
const versionsDoc1 = db.document_versions
  .find(
    { document_id: 1 },
    { version_no: 1, file_path: 1, created_at: 1, "extracted_json.user_verified": 1 }
  )
  .sort({ version_no: 1 })
  .toArray();
printjson(versionsDoc1);


// ── 2. Retrieve the Latest Version of a Document ───────────────
print("\n[QUERY 2] Retrieve only the latest version snapshot for document_id: 1");
const latestVersion = db.document_versions
  .find({ document_id: 1 })
  .sort({ version_no: -1 })
  .limit(1)
  .toArray();
printjson(latestVersion);


// ── 3. Retrieve OCR Output ────────────────────────────────────
print("\n[QUERY 3] Retrieve raw transcribed OCR text for document_id: 2");
const ocrDoc2 = db.document_versions
  .findOne(
    { document_id: 2 },
    { version_no: 1, ocr_text: 1 }
  );
printjson(ocrDoc2);


// ── 4. Find Low-Confidence Extraction Results (< 0.90) ────────
print("\n[QUERY 4] Find extraction results with confidence < 0.90 requiring manual verification");
const lowConfidenceExtractions = db.extraction_results
  .find({
    $or: [
      { "fields.total_amount.confidence": { $lt: 0.90 } },
      { "fields.estimated_amount.confidence": { $lt: 0.90 } },
      { "fields.quotation_number.confidence": { $lt: 0.90 } }
    ]
  })
  .toArray();
printjson(lowConfidenceExtractions);


// ── 5. Retrieve Failed or Non-Completed Processing Logs ───────
print("\n[QUERY 5] Retrieve failed or partial processing logs across all models");
const failedLogs = db.processing_logs
  .find({ status: { $in: ["failed", "partial"] } })
  .sort({ created_at: -1 })
  .toArray();
printjson(failedLogs);


// ── 6. Count Processed Documents by AI Model (Aggregation) ────
print("\n[QUERY 6] Aggregation: Count of processed tasks grouped by model_id");
const modelCounts = db.processing_logs.aggregate([
  {
    $group: {
      _id: "$model_id",
      total_runs: { $sum: 1 },
      completed_runs: {
        $sum: { $cond: [{ $eq: ["$status", "completed"] }, 1, 0] }
      },
      avg_processing_time_ms: { $avg: "$processing_time" }
    }
  },
  { $sort: { _id: 1 } }
]).toArray();
printjson(modelCounts);


// ── 7. Group Processing Results by Status (Aggregation) ───────
print("\n[QUERY 7] Aggregation: Total tasks and average execution time grouped by status");
const statusGrouping = db.processing_logs.aggregate([
  {
    $group: {
      _id: "$status",
      count: { $sum: 1 },
      avg_time_ms: { $avg: "$processing_time" },
      min_time_ms: { $min: "$processing_time" },
      max_time_ms: { $max: "$processing_time" }
    }
  },
  { $sort: { count: -1 } }
]).toArray();
printjson(statusGrouping);


// ── 8. Retrieve Complete Processing History for a Document ────
print("\n[QUERY 8] Complete lifecycle history of document_id: 1 sorted by pipeline timestamp");
const pipelineTrace = db.processing_logs
  .find({ document_id: 1 })
  .sort({ created_at: 1 })
  .toArray();
printjson(pipelineTrace);

print("\n==================================================================");
print("All demonstration queries executed successfully.");
print("==================================================================");
