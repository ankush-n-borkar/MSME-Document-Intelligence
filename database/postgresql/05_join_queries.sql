-- ============================================================
-- 05_join_queries.sql
-- Relational JOIN queries demonstrating schema integrity:
-- INNER JOIN, LEFT JOIN, and multi-table joins.
--
-- Covers all core relationships specified in the project synopsis:
-- Business with Users, Business with Suppliers,
-- Documents with DocumentTypes, Documents with Extracted Fields,
-- Invoices with Items & Products, Purchase Orders with Items,
-- Delivery Challans with Items.
-- ============================================================

-- ── 1. Business with Users (1:M INNER JOIN) ──────────────────
-- Shows users belonging to each business enterprise
SELECT 
    b.business_id,
    b.business_name,
    b.industry_type,
    u.user_id,
    u.name AS user_name,
    u.email,
    u.role
FROM business b
INNER JOIN app_user u ON b.business_id = u.business_id
ORDER BY b.business_id, u.user_id;


-- ── 2. Business with Suppliers (1:M INNER JOIN) ──────────────
-- Lists vendor directory registered for each business
SELECT 
    b.business_name,
    s.supplier_id,
    s.supplier_name,
    s.gstin AS supplier_gstin,
    s.contact_person,
    s.phone
FROM business b
INNER JOIN supplier s ON b.business_id = s.business_id
ORDER BY b.business_name, s.supplier_name;


-- ── 3. Documents with Document Types (M:1 INNER JOIN) ────────
-- Shows document classification details
SELECT 
    d.document_id,
    d.file_name,
    dt.type_name AS classified_type,
    dt.description AS type_description,
    d.confidence_score,
    d.status,
    d.upload_date
FROM document d
INNER JOIN document_type dt ON d.type_id = dt.type_id
ORDER BY d.document_id;


-- ── 4. Documents with Extracted Fields (1:M LEFT JOIN) ───────
-- Shows reviewable key-value pairs extracted by OCR
SELECT 
    d.document_id,
    d.file_name,
    dt.type_name,
    ef.field_name,
    ef.field_value,
    ef.confidence_score AS field_confidence
FROM document d
INNER JOIN document_type dt ON d.type_id = dt.type_id
LEFT JOIN extracted_data ef ON d.document_id = ef.document_id
ORDER BY d.document_id, ef.field_id;


-- ── 5. Invoices with Items and Products (Multi-Table JOIN) ────
-- Comprehensive invoice line items with product catalog data
SELECT 
    b.business_name,
    s.supplier_name,
    i.invoice_number,
    i.invoice_date,
    p.product_name,
    p.hsn_code,
    ii.quantity,
    p.unit,
    ii.unit_price,
    ii.tax_amount,
    ii.discount,
    ((ii.quantity * ii.unit_price) + ii.tax_amount - ii.discount) AS line_total
FROM invoice i
INNER JOIN business b ON i.business_id = b.business_id
INNER JOIN supplier s ON i.supplier_id = s.supplier_id
INNER JOIN invoice_item ii ON i.invoice_id = ii.invoice_id
INNER JOIN product p ON ii.product_id = p.product_id
ORDER BY i.invoice_id, ii.invoice_item_id;


-- ── 6. Purchase Orders with Items (1:M JOIN) ─────────────────
-- Breakdown of purchase orders and item quantities
SELECT 
    po.po_number,
    po.po_date,
    po.expected_date,
    po.status AS po_status,
    s.supplier_name,
    p.product_name,
    poi.quantity,
    poi.unit_price,
    (poi.quantity * poi.unit_price) AS expected_line_total
FROM purchase_order po
INNER JOIN supplier s ON po.supplier_id = s.supplier_id
INNER JOIN purchase_order_item poi ON po.po_id = poi.po_id
INNER JOIN product p ON poi.product_id = p.product_id
ORDER BY po.po_id, poi.po_item_id;


-- ── 7. Delivery Challans with Items (1:M JOIN) ───────────────
-- Delivery dispatch note tracking with transported quantities
SELECT 
    dc.dc_number,
    dc.dc_date,
    dc.vehicle_number,
    dc.status AS delivery_status,
    s.supplier_name,
    p.product_name,
    dci.quantity AS dispatched_qty,
    p.unit
FROM delivery_challan dc
INNER JOIN supplier s ON dc.supplier_id = s.supplier_id
INNER JOIN delivery_challan_item dci ON dc.dc_id = dci.dc_id
INNER JOIN product p ON dci.product_id = p.product_id
ORDER BY dc.dc_id, dci.dc_item_id;


-- ── 8. Traceability Join: Document to Invoice & Items ─────────
-- Demonstrates full traceability from uploaded document to confirmed invoice
SELECT 
    d.document_id,
    d.file_name,
    d.confidence_score AS ocr_confidence,
    u.name AS uploaded_by,
    i.invoice_number,
    i.total_amount,
    COUNT(ii.invoice_item_id) AS total_items
FROM document d
INNER JOIN app_user u ON d.user_id = u.user_id
INNER JOIN invoice i ON d.document_id = i.document_id
LEFT JOIN invoice_item ii ON i.invoice_id = ii.invoice_id
GROUP BY d.document_id, d.file_name, d.confidence_score, u.name, i.invoice_number, i.total_amount
ORDER BY d.document_id;
