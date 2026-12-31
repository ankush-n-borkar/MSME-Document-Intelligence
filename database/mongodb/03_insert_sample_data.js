/**
 * 03_insert_sample_data.js
 * Demonstration Data Insertion for MongoDB Collections
 * Database: msme_document_intelligence_nosql
 *
 * All document_id and model_id references strictly correlate to existing
 * records in the PostgreSQL seed data (documents 1 to 20, models 1 to 3).
 *
 * To run:
 *   mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" 03_insert_sample_data.js
 */

db = db.getSiblingDB("msme_document_intelligence_nosql");

print("======================================================");
print("Inserting sample records into MongoDB collections...");
print("======================================================");

// Clear existing sample collections before re-populating
db.document_versions.deleteMany({});
db.processing_logs.deleteMany({});
db.extraction_results.deleteMany({});
db.ocr_results.deleteMany({});

// ── 1. document_versions ──────────────────────────────────────
// Demonstrates versioning: Document 1 has two versions (v1 initial OCR, v2 user-reviewed/corrected)
db.document_versions.insertMany([
  {
    version_id: NumberInt(1),
    document_id: NumberInt(1), // Links to PostgreSQL document_id: 1 (Invoice TCI)
    version_no: NumberInt(1),
    file_path: "storage/uploads/2026/08/INV_TCI_2026_001.pdf",
    ocr_text: "TAX INVOICE\nTech Components India Pvt Ltd\nGSTIN: 07AABCT9876A1Z8\nInvoice No: TCI/2026-27/1047\nDate: 03-08-2026\nItem 1: LED Display Module 7-inch Qty 10 Rate 1200\nItem 2: PCB Circuit Board FR4 Qty 20 Rate 450\nItem 3: Capacitor Kit Qty 5 Rate 350\nTotal Amount: 26,845.00",
    extracted_json: {
      invoice_number: "TCI/2026-27/1047",
      invoice_date: "2026-08-03",
      supplier_name: "Tech Components India Pvt Ltd",
      supplier_gstin: "07AABCT9876A1Z8",
      total_amount: 26845.0,
      line_items: [
        { description: "LED Display Module 7-inch", quantity: 10, unit_price: 1200, tax_rate: 18 },
        { description: "PCB Circuit Board FR4", quantity: 20, unit_price: 450, tax_rate: 18 },
        { description: "Capacitor Kit", quantity: 5, unit_price: 350, tax_rate: 18 }
      ]
    },
    created_at: new Date("2026-08-05T10:31:00Z")
  },
  {
    version_id: NumberInt(2),
    document_id: NumberInt(1), // Document 1 Version 2 (Revised after manual correction of supplier spelling)
    version_no: NumberInt(2),
    file_path: "storage/uploads/2026/08/INV_TCI_2026_001.pdf",
    ocr_text: "TAX INVOICE\nTech Components India Pvt Ltd\nGSTIN: 07AABCT9876A1Z8\nInvoice No: TCI/2026-27/1047\nDate: 03-08-2026\nItem 1: LED Display Module 7-inch Qty 10 Rate 1200 Tax 2160\nItem 2: PCB Circuit Board FR4 Qty 20 Rate 450 Tax 1620\nItem 3: Capacitor Kit 100pc Qty 5 Rate 350 Tax 315\nTotal Amount: 26,845.00",
    extracted_json: {
      invoice_number: "TCI/2026-27/1047",
      invoice_date: "2026-08-03",
      supplier_name: "Tech Components India Pvt Ltd",
      supplier_gstin: "07AABCT9876A1Z8",
      total_amount: 26845.0,
      line_items: [
        { description: "LED Display Module 7-inch", quantity: 10, unit_price: 1200, tax_amount: 2160, discount: 0 },
        { description: "PCB Circuit Board FR4", quantity: 20, unit_price: 450, tax_amount: 1620, discount: 0 },
        { description: "Capacitor Assortment Kit 100pc", quantity: 5, unit_price: 350, tax_amount: 315, discount: 0 }
      ],
      user_verified: true
    },
    created_at: new Date("2026-08-05T11:05:00Z")
  },
  {
    version_id: NumberInt(3),
    document_id: NumberInt(2), // Document 2 (Invoice GES)
    version_no: NumberInt(1),
    file_path: "storage/uploads/2026/08/INV_GES_2026_002.pdf",
    ocr_text: "GLOBAL ELECTRONICS SUPPLY\nInvoice No: GES/INV/2026/0523\nDate: 10-08-2026 Due: 10-09-2026\nHDMI Cable 2m Qty 50\nUSB 3.0 Hub 4-Port Qty 30\nPower Adapter 12V 2A Qty 25\nTotal: INR 41,440.00",
    extracted_json: {
      invoice_number: "GES/INV/2026/0523",
      invoice_date: "2026-08-10",
      due_date: "2026-09-10",
      total_amount: 41440.0,
      line_items: [
        { description: "HDMI Cable 2m", quantity: 50, unit_price: 180, discount: 450 },
        { description: "USB 3.0 Hub 4-Port", quantity: 30, unit_price: 650 },
        { description: "Power Adapter 12V 2A", quantity: 25, unit_price: 280 }
      ]
    },
    created_at: new Date("2026-08-12T11:16:00Z")
  },
  {
    version_id: NumberInt(4),
    document_id: NumberInt(3), // Document 3 (Purchase Order TCI)
    version_no: NumberInt(1),
    file_path: "storage/uploads/2026/08/PO_TCI_2026_001.pdf",
    ocr_text: "PURCHASE ORDER\nOrder No: SE/PO/2026/0021\nDate: 18-08-2026 Delivery Date: 05-09-2026\nVendor: Tech Components India Pvt Ltd\nItem: PCB Board Qty 50 Rate 420\nItem: Capacitor Kit Qty 10 Rate 320\nOrder Total: 24,200.00",
    extracted_json: {
      po_number: "SE/PO/2026/0021",
      po_date: "2026-08-18",
      expected_date: "2026-09-05",
      supplier_name: "Tech Components India Pvt Ltd",
      total_amount: 24200.0
    },
    created_at: new Date("2026-08-20T09:46:00Z")
  },
  {
    version_id: NumberInt(5),
    document_id: NumberInt(6), // Document 6 (Quotation GES - Low confidence scan)
    version_no: NumberInt(1),
    file_path: "storage/uploads/2026/09/QT_GES_2026_001.pdf",
    ocr_text: "QUOTATION ESTIMATE\nGlobal Electronics Supply\nRef: QT-2026-0911\nDate: 18-09-2026\nEstimated Total: 35,000.00 approx\nTerms: 30 days validity",
    extracted_json: {
      quotation_number: "QT-2026-0911",
      quotation_date: "2026-09-18",
      supplier_name: "Global Electronics Supply",
      estimated_amount: 35000.0,
      note: "Low resolution scan; text partially degraded"
    },
    created_at: new Date("2026-09-18T15:32:00Z")
  },
  {
    version_id: NumberInt(6),
    document_id: NumberInt(8), // Document 8 (Invoice AYM - Textiles)
    version_no: NumberInt(1),
    file_path: "storage/uploads/2026/08/INV_AYM_2026_001.pdf",
    ocr_text: "AHMEDABAD YARN MILLS\nGSTIN: 24AABCA3456C3Z0\nInvoice: AYM/TAX/26-27/0312\nDate: 05-08-2026\nCotton Yarn 40s Combed 100 kg @ 185.00\nPolyester Yarn 60s 50 kg @ 165.00\nTotal Amount: Rs. 29,425.00",
    extracted_json: {
      invoice_number: "AYM/TAX/26-27/0312",
      invoice_date: "2026-08-05",
      supplier_gstin: "24AABCA3456C3Z0",
      total_amount: 29425.0
    },
    created_at: new Date("2026-08-08T10:02:00Z")
  }
]);
print("✓ Inserted 6 records into document_versions");


// ── 2. processing_logs ────────────────────────────────────────
// Corresponds to ER entity ProcessingLog. Tracks model runs, execution times,
// and failure states (e.g. document 20 OCR failure).
db.processing_logs.insertMany([
  // Pipeline for Document 1 (Invoice TCI): OCR -> Classification -> Extraction
  {
    log_id: NumberInt(101),
    document_id: NumberInt(1),
    model_id: NumberInt(1), // PaddleOCR
    status: "completed",
    processing_time: 3250.5,
    error_message: null,
    created_at: new Date("2026-08-05T10:30:15Z"),
    metadata: { pages: 1, words_detected: 284, mean_confidence: 0.948 }
  },
  {
    log_id: NumberInt(102),
    document_id: NumberInt(1),
    model_id: NumberInt(2), // DocumentClassifier
    status: "completed",
    processing_time: 420.0,
    error_message: null,
    created_at: new Date("2026-08-05T10:30:16Z"),
    metadata: { predicted_class: "invoice", class_probability: 0.992 }
  },
  {
    log_id: NumberInt(103),
    document_id: NumberInt(1),
    model_id: NumberInt(3), // FieldExtractor
    status: "completed",
    processing_time: 1140.2,
    error_message: null,
    created_at: new Date("2026-08-05T10:30:18Z"),
    metadata: { extracted_fields_count: 5, schema_validated: true }
  },

  // Pipeline for Document 2 (Invoice GES)
  {
    log_id: NumberInt(104),
    document_id: NumberInt(2),
    model_id: NumberInt(1),
    status: "completed",
    processing_time: 2980.0,
    error_message: null,
    created_at: new Date("2026-08-12T11:15:20Z"),
    metadata: { pages: 1, words_detected: 195, mean_confidence: 0.912 }
  },
  {
    log_id: NumberInt(105),
    document_id: NumberInt(2),
    model_id: NumberInt(3),
    status: "completed",
    processing_time: 980.0,
    error_message: null,
    created_at: new Date("2026-08-12T11:15:23Z"),
    metadata: { extracted_fields_count: 4, schema_validated: true }
  },

  // Pipeline for Document 3 (PO TCI)
  {
    log_id: NumberInt(106),
    document_id: NumberInt(3),
    model_id: NumberInt(1),
    status: "completed",
    processing_time: 3120.0,
    error_message: null,
    created_at: new Date("2026-08-20T09:45:20Z"),
    metadata: { pages: 1, words_detected: 220, mean_confidence: 0.978 }
  },

  // Pipeline for Document 6 (Quotation GES - partial / low confidence)
  {
    log_id: NumberInt(107),
    document_id: NumberInt(6),
    model_id: NumberInt(1),
    status: "completed",
    processing_time: 4150.0,
    error_message: null,
    created_at: new Date("2026-09-18T15:30:25Z"),
    metadata: { pages: 1, words_detected: 145, mean_confidence: 0.895 }
  },
  {
    log_id: NumberInt(108),
    document_id: NumberInt(6),
    model_id: NumberInt(3),
    status: "partial",
    processing_time: 1420.0,
    error_message: "Low confidence on GSTIN and line items; flagged for human verification",
    created_at: new Date("2026-09-18T15:30:28Z"),
    metadata: { extracted_fields_count: 3, requires_review: true }
  },

  // Pipeline for Document 14 (Quotation AYM - partial)
  {
    log_id: NumberInt(109),
    document_id: NumberInt(14),
    model_id: NumberInt(1),
    status: "completed",
    processing_time: 3850.0,
    error_message: null,
    created_at: new Date("2026-10-10T11:00:20Z"),
    metadata: { pages: 1, words_detected: 160, mean_confidence: 0.880 }
  },

  // Simulated Failed Processing Task (Document 20 OCR failure scenario)
  {
    log_id: NumberInt(110),
    document_id: NumberInt(20),
    model_id: NumberInt(1),
    status: "failed",
    processing_time: 1200.0,
    error_message: "OCR processing failed: unreadable low-resolution scan or corrupted PDF stream",
    created_at: new Date("2026-10-15T15:00:20Z"),
    metadata: { pages: 0, error_code: "OCR_ERR_EMPTY_TOKEN_STREAM" }
  }
]);
print("✓ Inserted 10 records into processing_logs");


// ── 3. extraction_results ─────────────────────────────────────
// Preserves raw JSON candidate tokens and field confidence scores
db.extraction_results.insertMany([
  {
    document_id: NumberInt(1),
    model_id: NumberInt(3),
    document_type: "invoice",
    fields: {
      invoice_number: { value: "TCI/2026-27/1047", confidence: 0.980, bbox: [120, 45, 280, 65] },
      invoice_date:   { value: "2026-08-03",        confidence: 0.965, bbox: [450, 45, 550, 65] },
      total_amount:   { value: 26845.0,            confidence: 0.920, bbox: [460, 480, 560, 505] },
      supplier_name:  { value: "Tech Components India Pvt Ltd", confidence: 0.970, bbox: [50, 80, 320, 105] },
      supplier_gstin: { value: "07AABCT9876A1Z8",  confidence: 0.950, bbox: [50, 110, 220, 130] }
    },
    created_at: new Date("2026-08-05T10:30:18Z")
  },
  {
    document_id: NumberInt(2),
    model_id: NumberInt(3),
    document_type: "invoice",
    fields: {
      invoice_number: { value: "GES/INV/2026/0523", confidence: 0.955, bbox: [100, 40, 260, 60] },
      invoice_date:   { value: "2026-08-10",        confidence: 0.940, bbox: [400, 40, 500, 60] },
      due_date:       { value: "2026-09-10",        confidence: 0.930, bbox: [400, 65, 500, 85] },
      total_amount:   { value: 41440.0,            confidence: 0.910, bbox: [450, 450, 550, 475] }
    },
    created_at: new Date("2026-08-12T11:15:23Z")
  },
  {
    document_id: NumberInt(6), // Low-confidence extraction (< 0.90)
    model_id: NumberInt(3),
    document_type: "quotation",
    fields: {
      quotation_number: { value: "QT-2026-0911",  confidence: 0.895, bbox: [110, 50, 240, 70] },
      quotation_date:   { value: "2026-09-18",    confidence: 0.880, bbox: [380, 50, 480, 70] },
      estimated_amount: { value: 35000.0,         confidence: 0.840, bbox: [400, 380, 500, 405] }
    },
    created_at: new Date("2026-09-18T15:30:28Z")
  },
  {
    document_id: NumberInt(14), // Low-confidence extraction (< 0.90)
    model_id: NumberInt(3),
    document_type: "quotation",
    fields: {
      quotation_number: { value: "QT-AYM-041",    confidence: 0.880, bbox: [100, 50, 230, 70] },
      estimated_amount: { value: 42000.0,         confidence: 0.825, bbox: [410, 390, 510, 415] }
    },
    created_at: new Date("2026-10-10T11:00:25Z")
  }
]);
print("✓ Inserted 4 records into extraction_results");


// ── 4. ocr_results ────────────────────────────────────────────
// Stores word-level bounding boxes and polygon transcriptions from PaddleOCR
db.ocr_results.insertMany([
  {
    document_id: NumberInt(1),
    pages: [
      {
        page_number: 1,
        page_dimensions: { width: 595, height: 842 }, // Standard A4 points
        text_blocks: [
          { text: "TAX INVOICE", confidence: 0.995, bbox: [[50, 30], [200, 30], [200, 55], [50, 55]] },
          { text: "Tech Components India Pvt Ltd", confidence: 0.978, bbox: [[50, 65], [350, 65], [350, 90], [50, 90]] },
          { text: "Invoice No: TCI/2026-27/1047", confidence: 0.985, bbox: [[50, 100], [280, 100], [280, 125], [50, 125]] },
          { text: "Total Amount: 26,845.00", confidence: 0.942, bbox: [[380, 700], [540, 700], [540, 730], [380, 730]] }
        ]
      }
    ],
    created_at: new Date("2026-08-05T10:30:15Z")
  },
  {
    document_id: NumberInt(2),
    pages: [
      {
        page_number: 1,
        page_dimensions: { width: 595, height: 842 },
        text_blocks: [
          { text: "GLOBAL ELECTRONICS SUPPLY", confidence: 0.988, bbox: [[50, 30], [320, 30], [320, 55], [50, 55]] },
          { text: "Invoice No: GES/INV/2026/0523", confidence: 0.962, bbox: [[50, 80], [270, 80], [270, 105], [50, 105]] },
          { text: "Total: INR 41,440.00", confidence: 0.925, bbox: [[390, 680], [530, 680], [530, 710], [390, 710]] }
        ]
      }
    ],
    created_at: new Date("2026-08-12T11:15:20Z")
  }
]);
print("✓ Inserted 2 records into ocr_results");

print("======================================================");
print("Sample data insertion completed successfully.");
print("======================================================");
