-- ============================================================
-- 07_subqueries.sql
-- Subquery demonstrations for faculty evaluation:
-- - Scalar subquery (above-average invoices)
-- - Subquery in FROM / HAVING (businesses exceeding avg document count)
-- - EXISTS (suppliers with confirmed business transactions)
-- - NOT EXISTS (products never invoiced or suppliers with no PO)
-- - Correlated subqueries
-- ============================================================

-- ── 1. Invoices Above Average Invoice Total (Scalar Subquery) 
SELECT 
    invoice_number,
    invoice_date,
    total_amount,
    status
FROM invoice
WHERE total_amount > (
    SELECT AVG(total_amount) 
    FROM invoice
)
ORDER BY total_amount DESC;


-- ── 2. Businesses With More Than the Average Number of Documents
SELECT 
    b.business_name,
    COUNT(d.document_id) AS total_docs
FROM business b
INNER JOIN app_user u ON b.business_id = u.business_id
INNER JOIN document d ON u.user_id = d.user_id
GROUP BY b.business_name
HAVING COUNT(d.document_id) > (
    -- Subquery computing average documents per business
    SELECT AVG(doc_count)
    FROM (
        SELECT COUNT(d2.document_id) AS doc_count
        FROM business b2
        INNER JOIN app_user u2 ON b2.business_id = u2.business_id
        INNER JOIN document d2 ON u2.user_id = d2.user_id
        GROUP BY b2.business_id
    ) AS business_doc_counts
);


-- ── 3. EXISTS: Active Suppliers with Invoices in the System ────
SELECT 
    s.supplier_id,
    s.supplier_name,
    s.phone,
    s.email
FROM supplier s
WHERE EXISTS (
    SELECT 1 
    FROM invoice i 
    WHERE i.supplier_id = s.supplier_id
)
ORDER BY s.supplier_name;


-- ── 4. NOT EXISTS: Suppliers Who Have Never Received a PO ─────
SELECT 
    s.supplier_id,
    s.supplier_name,
    s.contact_person
FROM supplier s
WHERE NOT EXISTS (
    SELECT 1 
    FROM purchase_order po 
    WHERE po.supplier_id = s.supplier_id
)
ORDER BY s.supplier_name;


-- ── 5. Correlated Subquery: Product with Its Highest Unit Price Invoiced
SELECT 
    p.product_id,
    p.product_name,
    p.category,
    (
        SELECT MAX(ii.unit_price)
        FROM invoice_item ii
        WHERE ii.product_id = p.product_id
    ) AS highest_billed_unit_price
FROM product p
ORDER BY p.product_id;
