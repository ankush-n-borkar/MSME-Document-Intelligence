-- Migration: Add soft-archive support to document table while preserving all
-- confirmed invoice, purchase_order, and delivery_challan relationships.

ALTER TABLE document
    ADD COLUMN IF NOT EXISTS is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_document_is_archived
    ON document (is_archived);
