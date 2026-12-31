-- ============================================================
-- 10_functions.sql
-- Stored Procedures and User-Defined Functions for PostgreSQL.
--
-- Implements:
-- 1. fn_calculate_invoice_total: Computes sum of line items for an invoice
-- 2. fn_get_business_document_count: Counts documents by type for a business
-- 3. fn_detect_duplicate_invoice: Validates invoice uniqueness per business
-- ============================================================

-- ── 1. Function: Compute Invoice Total from Line Items ────────
CREATE OR REPLACE FUNCTION fn_calculate_invoice_total(p_invoice_id INTEGER)
RETURNS NUMERIC AS $$
DECLARE
    v_total NUMERIC(16,4);
BEGIN
    SELECT COALESCE(SUM((quantity * unit_price) + tax_amount - discount), 0.0000)
    INTO v_total
    FROM invoice_item
    WHERE invoice_id = p_invoice_id;

    RETURN v_total;
END;
$$ LANGUAGE plpgsql STABLE;

COMMENT ON FUNCTION fn_calculate_invoice_total(INTEGER) 
    IS 'Computes the sum total of all line items for a given invoice id including taxes and discounts.';


-- ── 2. Function: Get Document Count by Business and Type ─────
CREATE OR REPLACE FUNCTION fn_get_business_document_count(
    p_business_id INTEGER,
    p_type_name   VARCHAR
)
RETURNS INTEGER AS $$
DECLARE
    v_count INTEGER;
BEGIN
    SELECT COUNT(d.document_id)
    INTO v_count
    FROM document d
    INNER JOIN app_user u ON d.user_id = u.user_id
    INNER JOIN document_type dt ON d.type_id = dt.type_id
    WHERE u.business_id = p_business_id
      AND LOWER(dt.type_name) = LOWER(p_type_name);

    RETURN v_count;
END;
$$ LANGUAGE plpgsql STABLE;

COMMENT ON FUNCTION fn_get_business_document_count(INTEGER, VARCHAR) 
    IS 'Returns the total number of documents uploaded under a business for a specific document category.';


-- ── 3. Function: Duplicate Invoice Detector ──────────────────
CREATE OR REPLACE FUNCTION fn_detect_duplicate_invoice(
    p_business_id    INTEGER,
    p_invoice_number VARCHAR
)
RETURNS BOOLEAN AS $$
DECLARE
    v_exists BOOLEAN;
BEGIN
    SELECT EXISTS (
        SELECT 1 
        FROM invoice 
        WHERE business_id = p_business_id 
          AND LOWER(TRIM(invoice_number)) = LOWER(TRIM(p_invoice_number))
    ) INTO v_exists;

    RETURN v_exists;
END;
$$ LANGUAGE plpgsql STABLE;

COMMENT ON FUNCTION fn_detect_duplicate_invoice(INTEGER, VARCHAR) 
    IS 'Returns true if an invoice number already exists for the given business entity (prevents duplicate entry).';


-- ── Demonstration of Functions ───────────────────────────────
-- Test 1: Calculate total for Invoice #1 (Expected: 26845.0000)
SELECT 
    invoice_id, 
    invoice_number, 
    total_amount AS recorded_total,
    fn_calculate_invoice_total(invoice_id) AS computed_function_total
FROM invoice
WHERE invoice_id = 1;

-- Test 2: Check invoice count for Business #1 (Sharma Electronics)
SELECT fn_get_business_document_count(1, 'invoice') AS business_1_invoices;

-- Test 3: Check for duplicate invoice detection
SELECT 
    fn_detect_duplicate_invoice(1, 'TCI/2026-27/1047') AS existing_invoice_is_detected,
    fn_detect_duplicate_invoice(1, 'NON-EXISTENT-INV-001') AS new_invoice_is_detected;
