-- ============================================================
-- 02_constraints_and_indexes.sql
-- Additional indexes for query performance.
-- All PK / FK / CHECK / UNIQUE / DEFAULT constraints are
-- defined inline in 01_create_tables.sql.
--
-- Run after 01_create_tables.sql:
--   psql -U postgres -d msme_document_intelligence -f 02_constraints_and_indexes.sql
-- ============================================================


-- ── business ────────────────────────────────────────────────
CREATE INDEX idx_business_gstin        ON business(gstin);
CREATE INDEX idx_business_industry     ON business(industry_type);


-- ── app_user ────────────────────────────────────────────────
CREATE INDEX idx_user_business_id      ON app_user(business_id);
CREATE INDEX idx_user_role             ON app_user(role);


-- ── supplier ────────────────────────────────────────────────
CREATE INDEX idx_supplier_business_id  ON supplier(business_id);
CREATE INDEX idx_supplier_gstin        ON supplier(gstin);
CREATE INDEX idx_supplier_name         ON supplier(supplier_name);


-- ── product ─────────────────────────────────────────────────
CREATE INDEX idx_product_supplier_id   ON product(supplier_id);
CREATE INDEX idx_product_hsn_code      ON product(hsn_code);
CREATE INDEX idx_product_category      ON product(category);


-- ── document ────────────────────────────────────────────────
CREATE INDEX idx_document_user_id      ON document(user_id);
CREATE INDEX idx_document_type_id      ON document(type_id);
CREATE INDEX idx_document_status       ON document(status);
CREATE INDEX idx_document_upload_date  ON document(upload_date DESC);


-- ── extracted_data ───────────────────────────────────────────
CREATE INDEX idx_extracted_document_id ON extracted_data(document_id);
CREATE INDEX idx_extracted_field_name  ON extracted_data(field_name);


-- ── document_item ───────────────────────────────────────────
CREATE INDEX idx_docitem_document_id   ON document_item(document_id);
CREATE INDEX idx_docitem_product_id    ON document_item(product_id);


-- ── invoice ─────────────────────────────────────────────────
-- (invoice_number, business_id) UNIQUE index is created by the
-- UNIQUE constraint in 01_create_tables.sql.
CREATE INDEX idx_invoice_business_id   ON invoice(business_id);
CREATE INDEX idx_invoice_supplier_id   ON invoice(supplier_id);
CREATE INDEX idx_invoice_status        ON invoice(status);
CREATE INDEX idx_invoice_date          ON invoice(invoice_date DESC);


-- ── invoice_item ─────────────────────────────────────────────
CREATE INDEX idx_invitem_invoice_id    ON invoice_item(invoice_id);
CREATE INDEX idx_invitem_product_id    ON invoice_item(product_id);


-- ── purchase_order ──────────────────────────────────────────
CREATE INDEX idx_po_business_id        ON purchase_order(business_id);
CREATE INDEX idx_po_supplier_id        ON purchase_order(supplier_id);
CREATE INDEX idx_po_status             ON purchase_order(status);
CREATE INDEX idx_po_date               ON purchase_order(po_date DESC);


-- ── purchase_order_item ─────────────────────────────────────
CREATE INDEX idx_poitem_po_id          ON purchase_order_item(po_id);
CREATE INDEX idx_poitem_product_id     ON purchase_order_item(product_id);


-- ── delivery_challan ────────────────────────────────────────
CREATE INDEX idx_dc_business_id        ON delivery_challan(business_id);
CREATE INDEX idx_dc_supplier_id        ON delivery_challan(supplier_id);
CREATE INDEX idx_dc_status             ON delivery_challan(status);
CREATE INDEX idx_dc_date               ON delivery_challan(dc_date DESC);


-- ── delivery_challan_item ───────────────────────────────────
CREATE INDEX idx_dcitem_dc_id          ON delivery_challan_item(dc_id);
CREATE INDEX idx_dcitem_product_id     ON delivery_challan_item(product_id);
