-- ============================================================
-- 11_verification_queries.sql
-- Verification and diagnostic queries for faculty demonstration.
--
-- Validates:
-- 1. All 15 tables are present in the public schema
-- 2. Row counts across all entities meet or exceed targets
-- 3. Foreign key integrity check
-- 4. Duplicate document detection
-- 5. Business health & document intelligence reporting
-- 6. Constraint enforcement validation (demonstrated safely)
-- ============================================================

-- ── 1. Table Listing & Verification ──────────────────────────
SELECT 
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema = 'public' 
  AND table_type = 'BASE TABLE'
ORDER BY table_name;


-- ── 2. Entity Row Counts ─────────────────────────────────────
SELECT 'business' AS entity, COUNT(*) AS count FROM business
UNION ALL
SELECT 'app_user', COUNT(*) FROM app_user
UNION ALL
SELECT 'document_type', COUNT(*) FROM document_type
UNION ALL
SELECT 'supplier', COUNT(*) FROM supplier
UNION ALL
SELECT 'product', COUNT(*) FROM product
UNION ALL
SELECT 'document', COUNT(*) FROM document
UNION ALL
SELECT 'extracted_data', COUNT(*) FROM extracted_data
UNION ALL
SELECT 'model', COUNT(*) FROM model
UNION ALL
SELECT 'document_item', COUNT(*) FROM document_item
UNION ALL
SELECT 'invoice', COUNT(*) FROM invoice
UNION ALL
SELECT 'invoice_item', COUNT(*) FROM invoice_item
UNION ALL
SELECT 'purchase_order', COUNT(*) FROM purchase_order
UNION ALL
SELECT 'purchase_order_item', COUNT(*) FROM purchase_order_item
UNION ALL
SELECT 'delivery_challan', COUNT(*) FROM delivery_challan
UNION ALL
SELECT 'delivery_challan_item', COUNT(*) FROM delivery_challan_item
ORDER BY count DESC;


-- ── 3. Foreign Key Integrity Audit ───────────────────────────
-- Verifies no orphaned documents exist
SELECT d.document_id, d.file_name
FROM document d
LEFT JOIN app_user u ON d.user_id = u.user_id
WHERE u.user_id IS NULL; -- Should return 0 rows

-- Verifies all invoice items link to existing products
SELECT ii.invoice_item_id, ii.product_id
FROM invoice_item ii
LEFT JOIN product p ON ii.product_id = p.product_id
WHERE p.product_id IS NULL; -- Should return 0 rows


-- ── 4. Duplicate Document Detection Query ────────────────────
-- Identifies potential duplicate documents uploaded within the same business
SELECT 
    u.business_id,
    d.file_name,
    COUNT(d.document_id) AS upload_occurrences,
    ARRAY_AGG(d.document_id) AS duplicate_doc_ids
FROM document d
INNER JOIN app_user u ON d.user_id = u.user_id
GROUP BY u.business_id, d.file_name
HAVING COUNT(d.document_id) > 1;


-- ── 5. Total Financial Summary Per Business ──────────────────
WITH document_totals AS (
    SELECT u.business_id, COUNT(d.document_id) AS total_documents
    FROM app_user u
    LEFT JOIN document d ON d.user_id = u.user_id
    GROUP BY u.business_id
),
invoice_totals AS (
    SELECT business_id, COUNT(*) AS total_invoices, SUM(total_amount) AS total_invoiced_spend
    FROM invoice
    GROUP BY business_id
),
purchase_order_totals AS (
    SELECT business_id, COUNT(*) AS total_purchase_orders, SUM(total_amount) AS total_po_commitment
    FROM purchase_order
    GROUP BY business_id
)
SELECT 
    b.business_id,
    b.business_name,
    b.gstin,
    COALESCE(d.total_documents, 0) AS total_documents,
    COALESCE(i.total_invoices, 0) AS total_invoices,
    COALESCE(i.total_invoiced_spend, 0.00) AS total_invoiced_spend,
    COALESCE(po.total_purchase_orders, 0) AS total_purchase_orders,
    COALESCE(po.total_po_commitment, 0.00) AS total_po_commitment
FROM business b
LEFT JOIN document_totals d ON b.business_id = d.business_id
LEFT JOIN invoice_totals i ON b.business_id = i.business_id
LEFT JOIN purchase_order_totals po ON b.business_id = po.business_id
ORDER BY b.business_id;


-- ── 6. Constraint Testing Demonstrations (ACID Wrapped) ──────
-- Demonstrates that the database properly rejects constraint violations:
-- A) Check constraint: Quantity must be > 0
DO $$
BEGIN
    INSERT INTO invoice_item (invoice_id, product_id, quantity, unit_price)
    VALUES (1, 1, -5.0000, 100.0000);
    RAISE EXCEPTION 'Constraint failure expected but insert succeeded!';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'SUCCESS: CHECK constraint correctly blocked negative quantity.';
END $$;

-- B) Unique constraint: Duplicate email rejected in app_user
DO $$
BEGIN
    INSERT INTO app_user (business_id, name, email, password_hash, role)
    VALUES (1, 'Duplicate Test', 'rajesh@sharmaelectronics.com', 'dummy_hash', 'staff');
    RAISE EXCEPTION 'Unique constraint failure expected but insert succeeded!';
EXCEPTION WHEN unique_violation THEN
    RAISE NOTICE 'SUCCESS: UNIQUE constraint correctly blocked duplicate email.';
END $$;
