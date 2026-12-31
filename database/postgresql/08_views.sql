-- ============================================================
-- 08_views.sql
-- Database Views simplifying reporting and document intelligence.
--
-- Creates:
-- 1. v_document_summary: Document overview with business & uploader
-- 2. v_invoice_details: Complete invoice breakdown with verification totals
-- 3. v_business_supplier_spend: Spend analytics by business and vendor
-- 4. v_unprocessed_documents: Backlog view of pending/processing documents
-- ============================================================

-- ── 1. Document Overview View ────────────────────────────────
CREATE OR REPLACE VIEW v_document_summary AS
SELECT 
    d.document_id,
    d.file_name,
    d.file_type,
    dt.type_name AS document_type,
    d.status,
    d.confidence_score,
    d.upload_date,
    u.name AS uploaded_by,
    b.business_id,
    b.business_name
FROM document d
LEFT JOIN document_type dt ON d.type_id = dt.type_id
INNER JOIN app_user u ON d.user_id = u.user_id
INNER JOIN business b ON u.business_id = b.business_id;

COMMENT ON VIEW v_document_summary 
    IS 'Unified view connecting documents to their classified type, uploader, and business entity.';


-- ── 2. Invoice Details with Calculated vs Stored Total ────────
CREATE OR REPLACE VIEW v_invoice_details AS
SELECT 
    i.invoice_id,
    i.invoice_number,
    i.invoice_date,
    i.due_date,
    i.status,
    i.total_amount AS recorded_total,
    b.business_name,
    s.supplier_name,
    s.gstin AS supplier_gstin,
    COUNT(ii.invoice_item_id) AS total_items,
    COALESCE(SUM((ii.quantity * ii.unit_price) + ii.tax_amount - ii.discount), 0.00) AS computed_total,
    ABS(i.total_amount - COALESCE(SUM((ii.quantity * ii.unit_price) + ii.tax_amount - ii.discount), 0.00)) AS discrepancy
FROM invoice i
INNER JOIN business b ON i.business_id = b.business_id
LEFT JOIN supplier s ON i.supplier_id = s.supplier_id
LEFT JOIN invoice_item ii ON i.invoice_id = ii.invoice_id
GROUP BY i.invoice_id, i.invoice_number, i.invoice_date, i.due_date, 
         i.status, i.total_amount, b.business_name, s.supplier_name, s.gstin;

COMMENT ON VIEW v_invoice_details 
    IS 'Detailed invoice breakdown with calculated total validation for consistency checking.';


-- ── 3. Business Supplier Spend Summary ───────────────────────
CREATE OR REPLACE VIEW v_business_supplier_spend AS
SELECT 
    b.business_name,
    s.supplier_name,
    COUNT(i.invoice_id) AS invoice_count,
    COALESCE(SUM(i.total_amount), 0.00) AS total_spend,
    MAX(i.invoice_date) AS last_invoice_date
FROM business b
INNER JOIN supplier s ON b.business_id = s.business_id
LEFT JOIN invoice i ON s.supplier_id = i.supplier_id AND b.business_id = i.business_id
GROUP BY b.business_name, s.supplier_name;

COMMENT ON VIEW v_business_supplier_spend 
    IS 'Aggregated expenditure per business vendor for management reporting.';


-- ── 4. Unprocessed / Low Confidence Documents View ───────────
CREATE OR REPLACE VIEW v_unprocessed_documents AS
SELECT 
    d.document_id,
    d.file_name,
    d.status,
    d.confidence_score,
    d.upload_date,
    u.name AS uploaded_by,
    b.business_name
FROM document d
INNER JOIN app_user u ON d.user_id = u.user_id
INNER JOIN business b ON u.business_id = b.business_id
WHERE d.status IN ('pending', 'processing') OR (d.confidence_score IS NOT NULL AND d.confidence_score < 0.90);

COMMENT ON VIEW v_unprocessed_documents 
    IS 'Flags documents awaiting review or requiring manual validation due to low OCR confidence.';


-- ── Demonstration Queries Using Views ────────────────────────
-- Query 1: Retrieve top invoices from the view
SELECT invoice_number, business_name, supplier_name, recorded_total, computed_total, discrepancy
FROM v_invoice_details
WHERE discrepancy > 0.01; -- Should return 0 rows for valid sample data

-- Query 2: Review business spend summary
SELECT business_name, supplier_name, invoice_count, total_spend
FROM v_business_supplier_spend
ORDER BY business_name, total_spend DESC;
