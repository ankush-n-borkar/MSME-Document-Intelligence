-- ============================================================
-- 04_basic_queries.sql
-- Basic SQL operations for demonstration and faculty evaluation:
-- SELECT, WHERE, DISTINCT, ORDER BY, BETWEEN, LIKE/ILIKE,
-- INSERT, UPDATE, DELETE.
--
-- Can be executed directly in pgAdmin or psql.
-- ============================================================

-- ── 1. SELECT and WHERE ──────────────────────────────────────
-- Select active electronics suppliers located in Delhi
SELECT supplier_id, supplier_name, gstin, contact_person, phone, email
FROM supplier
WHERE business_id = 1 AND address ILIKE '%Delhi%';


-- ── 2. DISTINCT ──────────────────────────────────────────────
-- Find unique product categories available across suppliers
SELECT DISTINCT category
FROM product
WHERE category IS NOT NULL
ORDER BY category;


-- ── 3. ORDER BY ──────────────────────────────────────────────
-- List completed documents ordered by highest confidence score first
SELECT document_id, file_name, file_type, confidence_score, upload_date
FROM document
WHERE status = 'completed'
ORDER BY confidence_score DESC, upload_date ASC;


-- ── 4. BETWEEN ───────────────────────────────────────────────
-- List all invoices issued between August 1, 2026 and August 25, 2026
SELECT invoice_id, invoice_number, invoice_date, total_amount, status
FROM invoice
WHERE invoice_date BETWEEN '2026-08-01' AND '2026-08-25'
ORDER BY invoice_date;


-- ── 5. LIKE and ILIKE (Pattern Matching) ─────────────────────
-- Find documents whose filename starts with 'INV' (case-insensitive)
SELECT document_id, file_name, file_type, status, upload_date
FROM document
WHERE file_name ILIKE 'INV%'
ORDER BY document_id;


-- ── 6. SAFE DEMONSTRATION OF INSERT ──────────────────────────
-- Insert a temporary document for demonstration purposes
INSERT INTO document (
    document_id, user_id, type_id, file_name, file_type,
    upload_date, status, confidence_score, file_path
) VALUES (
    999, 1, 1, 'DEMO_TEMP_INVOICE.pdf', 'pdf',
    NOW(), 'pending', 0.8500, 'storage/uploads/demo/temp_invoice.pdf'
);

-- Verify the inserted demo record
SELECT document_id, file_name, status, upload_date
FROM document
WHERE document_id = 999;


-- ── 7. SAFE DEMONSTRATION OF UPDATE ──────────────────────────
-- Update status and confidence score of the temporary demo document
UPDATE document
SET status = 'completed',
    confidence_score = 0.9850
WHERE document_id = 999;

-- Verify update
SELECT document_id, file_name, status, confidence_score
FROM document
WHERE document_id = 999;


-- ── 8. SAFE DEMONSTRATION OF DELETE ──────────────────────────
-- Remove the temporary demo document without affecting sample datasets
DELETE FROM document
WHERE document_id = 999;

-- Confirm deletion
SELECT COUNT(*) AS remaining_demo_records
FROM document
WHERE document_id = 999;
