-- ============================================================
-- 09_transactions.sql
-- Transaction management demonstrations for faculty evaluation:
-- Demonstrates ACID properties, atomic multi-table inserts,
-- explicit COMMIT, and explicit ROLLBACK.
--
-- Note: Uses distinct IDs (e.g., 901) so sample data is never corrupted.
-- ============================================================

-- ============================================================
-- SCENARIO A: Successful Multi-table Atomic Insert with COMMIT
-- Creates a new Purchase Order along with its multiple line items
-- within a single atomic transaction block.
-- ============================================================

BEGIN;

-- Step 1: Create the purchase order header
INSERT INTO purchase_order (
    po_id, document_id, business_id, supplier_id,
    po_number, po_date, expected_date, status, total_amount
) VALUES (
    901, NULL, 1, 1,
    'SE/PO/TXN/DEMO-COMMIT', '2026-11-20', '2026-12-05', 'sent', 32000.0000
);

-- Step 2: Insert first line item (LED Display Module: 10 units @ 1200)
INSERT INTO purchase_order_item (
    po_item_id, po_id, product_id, quantity, unit_price
) VALUES (
    9011, 901, 1, 10.0000, 1200.0000
);

-- Step 3: Insert second line item (PCB Circuit Board: 40 units @ 500)
INSERT INTO purchase_order_item (
    po_item_id, po_id, product_id, quantity, unit_price
) VALUES (
    9012, 901, 2, 40.0000, 500.0000
);

-- Step 4: Commit the atomic transaction
COMMIT;

-- Verify successful commit
SELECT 
    po.po_number,
    po.status,
    COUNT(poi.po_item_id) AS items_count,
    SUM(poi.quantity * poi.unit_price) AS computed_total
FROM purchase_order po
INNER JOIN purchase_order_item poi ON po.po_id = poi.po_id
WHERE po.po_id = 901
GROUP BY po.po_number, po.status;

-- Cleanup the demo committed record to preserve clean sample state
DELETE FROM purchase_order_item WHERE po_id = 901;
DELETE FROM purchase_order WHERE po_id = 901;


-- ============================================================
-- SCENARIO B: Aborted Transaction with ROLLBACK
-- Simulates an error scenario (e.g. business validation failure
-- or user cancellation) where all operations must be undone cleanly.
-- ============================================================

BEGIN;

-- Step 1: Insert provisional purchase order
INSERT INTO purchase_order (
    po_id, document_id, business_id, supplier_id,
    po_number, po_date, expected_date, status, total_amount
) VALUES (
    902, NULL, 2, 3,
    'PT/PO/TXN/DEMO-ROLLBACK', '2026-11-20', '2026-12-10', 'draft', 18500.0000
);

-- Step 2: Insert provisional line item
INSERT INTO purchase_order_item (
    po_item_id, po_id, product_id, quantity, unit_price
) VALUES (
    9021, 902, 7, 100.0000, 185.0000
);

-- Step 3: Simulating a cancellation condition or business rule violation
-- Roll back the transaction completely
ROLLBACK;

-- Verify rollback: Neither the PO nor the PO items should exist
SELECT COUNT(*) AS should_be_zero
FROM purchase_order
WHERE po_id = 902;

SELECT COUNT(*) AS should_be_zero
FROM purchase_order_item
WHERE po_id = 902;
