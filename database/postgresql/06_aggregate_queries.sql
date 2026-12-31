-- ============================================================
-- 06_aggregate_queries.sql
-- Aggregate operations for faculty evaluation:
-- COUNT, SUM, AVG, MIN, MAX, GROUP BY, and HAVING.
--
-- Includes monthly document counts, document totals by business,
-- and supplier invoice metrics.
-- ============================================================

-- ── 1. Document Distribution by Classification (COUNT & GROUP BY)
SELECT 
    dt.type_name,
    COUNT(d.document_id) AS total_documents,
    ROUND(AVG(d.confidence_score), 4) AS avg_confidence,
    MIN(d.confidence_score) AS min_confidence,
    MAX(d.confidence_score) AS max_confidence
FROM document_type dt
LEFT JOIN document d ON dt.type_id = d.type_id
GROUP BY dt.type_name
ORDER BY total_documents DESC;


-- ── 2. Monthly Document Upload Counts ────────────────────────
SELECT 
    TO_CHAR(d.upload_date, 'YYYY-MM') AS upload_month,
    COUNT(d.document_id) AS document_count,
    COUNT(CASE WHEN d.status = 'completed' THEN 1 END) AS completed_count
FROM document d
GROUP BY TO_CHAR(d.upload_date, 'YYYY-MM')
ORDER BY upload_month;


-- ── 3. Total Financial Volume by Business (SUM, COUNT & AVG) ─
SELECT 
    b.business_id,
    b.business_name,
    COUNT(DISTINCT i.invoice_id) AS total_invoices,
    COALESCE(SUM(i.total_amount), 0.00) AS total_invoice_amount,
    COALESCE(ROUND(AVG(i.total_amount), 2), 0.00) AS avg_invoice_amount
FROM business b
LEFT JOIN invoice i ON b.business_id = i.business_id
GROUP BY b.business_id, b.business_name
ORDER BY total_invoice_amount DESC;


-- ── 4. Invoice Totals and Item Counts by Supplier ────────────
SELECT 
    s.supplier_id,
    s.supplier_name,
    COALESCE(inv.invoices_issued, 0) AS invoices_issued,
    COALESCE(inv.total_spend, 0.00) AS total_spend,
    COALESCE(items.total_line_items_supplied, 0) AS total_line_items_supplied
FROM supplier s
LEFT JOIN (
    SELECT supplier_id, COUNT(*) AS invoices_issued, SUM(total_amount) AS total_spend
    FROM invoice
    GROUP BY supplier_id
) inv ON s.supplier_id = inv.supplier_id
LEFT JOIN (
    SELECT i.supplier_id, COUNT(ii.invoice_item_id) AS total_line_items_supplied
    FROM invoice i
    LEFT JOIN invoice_item ii ON i.invoice_id = ii.invoice_id
    GROUP BY i.supplier_id
) items ON s.supplier_id = items.supplier_id
ORDER BY total_spend DESC;


-- ── 5. High-Volume Suppliers (HAVING Filter) ─────────────────
-- Suppliers where total invoiced spend exceeds 30,000 INR
SELECT 
    s.supplier_name,
    s.gstin,
    COUNT(i.invoice_id) AS invoice_count,
    SUM(i.total_amount) AS total_invoiced
FROM supplier s
INNER JOIN invoice i ON s.supplier_id = i.supplier_id
GROUP BY s.supplier_name, s.gstin
HAVING SUM(i.total_amount) > 30000.00
ORDER BY total_invoiced DESC;


-- ── 6. Purchase Order Procurement Summary by Status ──────────
SELECT 
    status,
    COUNT(po_id) AS total_orders,
    SUM(total_amount) AS total_order_value,
    ROUND(AVG(total_amount), 2) AS avg_order_value
FROM purchase_order
GROUP BY status
ORDER BY total_order_value DESC;
