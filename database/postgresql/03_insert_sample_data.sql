-- ============================================================
-- 03_insert_sample_data.sql
-- Realistic, internally consistent demonstration data.
-- All records are labelled demonstration data.
--
-- Minimum counts:
--   3 businesses, 6 users, 8 suppliers, 15 products,
--   20 documents, 30+ line-item records,
--   6 invoices, 6 purchase orders, 4 delivery challans,
--   16+ extracted-data records, 3 model records.
--
-- Run after 02_constraints_and_indexes.sql:
--   psql -U postgres -d msme_document_intelligence -f 03_insert_sample_data.sql
-- ============================================================


-- ── 1. business ─────────────────────────────────────────────
INSERT INTO business (business_id, business_name, gstin, industry_type, phone, address) VALUES
(1, 'Sharma Electronics Pvt Ltd',  '07AABCS1234F1Z5', 'Electronics', '+91-11-23456789', 'B-12, Nehru Place, New Delhi - 110019'),
(2, 'Patel Textiles LLP',          '24AABCP5678G2Z6', 'Textiles',    '+91-79-26543210', '301, Ring Road, Ahmedabad - 380005'),
(3, 'Kumar Auto Parts Ltd',        '27AABCK9012H3Z7', 'Automotive',  '+91-20-45678901', 'Plot 45, Bhosari MIDC, Pune - 411026');


-- ── 2. document_type ────────────────────────────────────────
INSERT INTO document_type (type_id, type_name, description) VALUES
(1, 'invoice',         'Tax invoice issued by a supplier for goods or services rendered'),
(2, 'purchase_order',  'Order issued by the business to procure goods from a supplier'),
(3, 'delivery_challan','Document accompanying goods during delivery or dispatch'),
(4, 'quotation',       'Price quotation from a supplier before purchase commitment'),
(5, 'receipt',         'Payment or delivery acknowledgment receipt');


-- ── 3. app_user (password_hash values are demo-only placeholders) ─
INSERT INTO app_user (user_id, business_id, name, email, password_hash, role, phone) VALUES
(1, 1, 'Rajesh Sharma',  'rajesh@sharmaelectronics.com',  '$2b$12$demoHashAAAAAAAAAAAAA1', 'admin', '+91-9811223344'),
(2, 1, 'Priya Sharma',   'priya@sharmaelectronics.com',   '$2b$12$demoHashAAAAAAAAAAAAA2', 'staff', '+91-9811223355'),
(3, 2, 'Amit Patel',     'amit@pateltextiles.com',        '$2b$12$demoHashAAAAAAAAAAAAA3', 'admin', '+91-9924456677'),
(4, 2, 'Meera Patel',    'meera@pateltextiles.com',       '$2b$12$demoHashAAAAAAAAAAAAA4', 'staff', '+91-9924456688'),
(5, 3, 'Suresh Kumar',   'suresh@kumarauto.com',          '$2b$12$demoHashAAAAAAAAAAAAA5', 'admin', '+91-9823344556'),
(6, 3, 'Anita Kumar',    'anita@kumarauto.com',           '$2b$12$demoHashAAAAAAAAAAAAA6', 'staff', '+91-9823344567');


-- ── 4. model ────────────────────────────────────────────────
INSERT INTO model (model_id, model_name, model_version, task_type, created_at) VALUES
(1, 'PaddleOCR',           '2.7.0', 'ocr',            '2026-01-15 09:00:00+05:30'),
(2, 'DocumentClassifier',  '1.0.0', 'classification',  '2026-01-15 09:00:00+05:30'),
(3, 'FieldExtractor',      '1.2.0', 'extraction',      '2026-02-01 10:00:00+05:30');


-- ── 5. supplier ─────────────────────────────────────────────
INSERT INTO supplier (supplier_id, business_id, supplier_name, gstin, contact_person, phone, email, address) VALUES
(1, 1, 'Tech Components India Pvt Ltd', '07AABCT9876A1Z8', 'Vikram Singh',   '+91-11-45678901', 'vikram@techcomp.in',    'A-45, Okhla Industrial Area, Delhi - 110020'),
(2, 1, 'Global Electronics Supply',    '07AABCG2345B2Z9', 'Neeraj Verma',   '+91-11-56789012', 'neeraj@globelec.in',    'C-23, Mayapuri, Delhi - 110064'),
(3, 2, 'Ahmedabad Yarn Mills',         '24AABCA3456C3Z0', 'Bhavesh Shah',   '+91-79-34567890', 'bhavesh@aymills.in',    'Mill Road, Naroda, Ahmedabad - 382330'),
(4, 2, 'Surat Fabric House',           '24AABCS7890D4Z1', 'Kishor Desai',   '+91-261-2345678', 'kishor@suratfab.in',    '12, Ring Road, Surat - 395002'),
(5, 3, 'Mumbai Auto Components',       '27AABCM1234E5Z2', 'Ravi Deshmukh',  '+91-22-23456789', 'ravi@mumbaiautoc.in',   '56, Dharavi, Mumbai - 400017'),
(6, 3, 'Chennai Parts Depot',          '33AABCC5678F6Z3', 'Arvind Kumar',   '+91-44-45678901', 'arvind@chennaip.in',    '78, Anna Salai, Chennai - 600002'),
(7, 1, 'Delhi Wire Industries',        '07AABCD6789G7Z4', 'Mohan Gupta',    '+91-11-67890123', 'mohan@delhiwire.in',    'F-12, Wazirpur, Delhi - 110052'),
(8, 2, 'Rajkot Thread Works',          '24AABCR8901H8Z5', 'Nilesh Mehta',   '+91-281-3456789', 'nilesh@rajkotth.in',    'Plot 34, Metoda, Rajkot - 360021');


-- ── 6. product (15 items) ───────────────────────────────────
INSERT INTO product (product_id, supplier_id, product_name, hsn_code, unit, category) VALUES
-- Supplier 1 (Tech Components India)
( 1, 1, 'LED Display Module 7-inch',     '8531200000', 'piece',  'Electronics'),
( 2, 1, 'PCB Circuit Board FR4',         '8534000000', 'piece',  'Electronics'),
( 3, 1, 'Capacitor Assortment Kit 100pc','8532100000', 'kit',    'Electronics'),
-- Supplier 2 (Global Electronics Supply)
( 4, 2, 'HDMI Cable 2m',                 '8544420000', 'piece',  'Electronics'),
( 5, 2, 'USB 3.0 Hub 4-Port',            '8473300000', 'piece',  'Electronics'),
( 6, 2, 'Power Adapter 12V 2A',          '8504400000', 'piece',  'Electronics'),
-- Supplier 3 (Ahmedabad Yarn Mills)
( 7, 3, 'Cotton Yarn 40s Combed',        '5205110000', 'kg',     'Textiles'),
( 8, 3, 'Polyester Yarn 60s',            '5402330000', 'kg',     'Textiles'),
-- Supplier 4 (Surat Fabric House)
( 9, 4, 'Georgette Fabric 44 inch',      '5407410000', 'metre',  'Textiles'),
(10, 4, 'Chiffon Fabric 60 inch',        '5407420000', 'metre',  'Textiles'),
(11, 4, 'Silk Fabric 36 inch',           '5007200000', 'metre',  'Textiles'),
-- Supplier 5 (Mumbai Auto Components)
(12, 5, 'Engine Oil Filter - Standard',  '8421230000', 'piece',  'Automotive'),
(13, 5, 'Ceramic Brake Pad Set',         '8708300000', 'set',    'Automotive'),
-- Supplier 6 (Chennai Parts Depot)
(14, 6, 'Clutch Cable Assembly',         '8708940000', 'piece',  'Automotive'),
-- Supplier 7 (Delhi Wire Industries)
(15, 7, 'Copper Wire 1.5mm 90m Coil',   '8544110000', 'coil',   'Electronics');


-- ── 7. document (20 records) ────────────────────────────────
-- Business 1 (Sharma Electronics): docs 1-7
-- Business 2 (Patel Textiles): docs 8-14
-- Business 3 (Kumar Auto): docs 15-20

INSERT INTO document (document_id, user_id, type_id, file_name, file_type, upload_date, status, confidence_score, file_path) VALUES
-- Business 1
( 1, 1, 1, 'INV_TCI_2026_001.pdf',   'pdf', '2026-08-05 10:30:00+05:30', 'completed', 0.9450, 'storage/uploads/2026/08/INV_TCI_2026_001.pdf'),
( 2, 1, 1, 'INV_GES_2026_002.pdf',   'pdf', '2026-08-12 11:15:00+05:30', 'completed', 0.9120, 'storage/uploads/2026/08/INV_GES_2026_002.pdf'),
( 3, 2, 2, 'PO_TCI_2026_001.pdf',    'pdf', '2026-08-20 09:45:00+05:30', 'completed', 0.9780, 'storage/uploads/2026/08/PO_TCI_2026_001.pdf'),
( 4, 2, 2, 'PO_DWI_2026_001.pdf',    'pdf', '2026-09-02 14:00:00+05:30', 'completed', 0.9630, 'storage/uploads/2026/09/PO_DWI_2026_001.pdf'),
( 5, 1, 3, 'DC_TCI_2026_001.pdf',    'pdf', '2026-09-10 10:00:00+05:30', 'completed', 0.9300, 'storage/uploads/2026/09/DC_TCI_2026_001.pdf'),
( 6, 2, 4, 'QT_GES_2026_001.pdf',    'pdf', '2026-09-18 15:30:00+05:30', 'completed', 0.8950, 'storage/uploads/2026/09/QT_GES_2026_001.pdf'),
( 7, 1, 5, 'REC_TCI_2026_001.pdf',   'pdf', '2026-10-01 09:00:00+05:30', 'completed', 0.9100, 'storage/uploads/2026/10/REC_TCI_2026_001.pdf'),
-- Business 2
( 8, 3, 1, 'INV_AYM_2026_001.pdf',   'pdf', '2026-08-08 10:00:00+05:30', 'completed', 0.9560, 'storage/uploads/2026/08/INV_AYM_2026_001.pdf'),
( 9, 3, 1, 'INV_SFH_2026_001.pdf',   'pdf', '2026-08-15 11:30:00+05:30', 'completed', 0.9240, 'storage/uploads/2026/08/INV_SFH_2026_001.pdf'),
(10, 4, 2, 'PO_AYM_2026_001.pdf',    'pdf', '2026-09-05 09:00:00+05:30', 'completed', 0.9820, 'storage/uploads/2026/09/PO_AYM_2026_001.pdf'),
(11, 4, 2, 'PO_SFH_2026_001.pdf',    'pdf', '2026-09-12 10:30:00+05:30', 'completed', 0.9710, 'storage/uploads/2026/09/PO_SFH_2026_001.pdf'),
(12, 3, 3, 'DC_AYM_2026_001.pdf',    'pdf', '2026-09-20 14:00:00+05:30', 'completed', 0.9410, 'storage/uploads/2026/09/DC_AYM_2026_001.pdf'),
(13, 4, 3, 'DC_SFH_2026_001.pdf',    'pdf', '2026-10-05 10:15:00+05:30', 'completed', 0.9150, 'storage/uploads/2026/10/DC_SFH_2026_001.pdf'),
(14, 3, 4, 'QT_AYM_2026_001.pdf',    'pdf', '2026-10-10 11:00:00+05:30', 'completed', 0.8800, 'storage/uploads/2026/10/QT_AYM_2026_001.pdf'),
-- Business 3
(15, 5, 1, 'INV_MAC_2026_001.pdf',   'pdf', '2026-08-22 10:45:00+05:30', 'completed', 0.9380, 'storage/uploads/2026/08/INV_MAC_2026_001.pdf'),
(16, 5, 1, 'INV_CPD_2026_001.pdf',   'pdf', '2026-09-01 09:30:00+05:30', 'completed', 0.9510, 'storage/uploads/2026/09/INV_CPD_2026_001.pdf'),
(17, 6, 2, 'PO_MAC_2026_001.pdf',    'pdf', '2026-09-15 11:00:00+05:30', 'completed', 0.9690, 'storage/uploads/2026/09/PO_MAC_2026_001.pdf'),
(18, 6, 2, 'PO_CPD_2026_001.pdf',    'pdf', '2026-10-02 14:30:00+05:30', 'completed', 0.9550, 'storage/uploads/2026/10/PO_CPD_2026_001.pdf'),
(19, 5, 3, 'DC_MAC_2026_001.pdf',    'pdf', '2026-10-08 10:00:00+05:30', 'completed', 0.9270, 'storage/uploads/2026/10/DC_MAC_2026_001.pdf'),
(20, 6, 5, 'REC_CPD_2026_001.pdf',   'pdf', '2026-10-15 15:00:00+05:30', 'completed', 0.9000, 'storage/uploads/2026/10/REC_CPD_2026_001.pdf');


-- ── 8. extracted_data (normalised fields per document) ───────
INSERT INTO extracted_data (document_id, field_name, field_value, confidence_score) VALUES
-- Doc 1 (Invoice, Business 1)
(1, 'invoice_number', 'TCI/2026-27/1047',   0.9800),
(1, 'invoice_date',   '2026-08-03',          0.9650),
(1, 'total_amount',   '26845.00',            0.9200),
(1, 'supplier_name',  'Tech Components India Pvt Ltd', 0.9700),
(1, 'gstin_supplier', '07AABCT9876A1Z8',     0.9500),
-- Doc 2 (Invoice, Business 1)
(2, 'invoice_number', 'GES/INV/2026/0523',   0.9550),
(2, 'invoice_date',   '2026-08-10',          0.9400),
(2, 'total_amount',   '41440.00',            0.9100),
(2, 'due_date',       '2026-09-10',          0.9300),
-- Doc 3 (PO, Business 1)
(3, 'po_number',      'SE/PO/2026/0021',     0.9850),
(3, 'po_date',        '2026-08-18',          0.9700),
(3, 'total_amount',   '24200.00',            0.9600),
-- Doc 8 (Invoice, Business 2)
(8, 'invoice_number', 'AYM/TAX/26-27/0312', 0.9750),
(8, 'invoice_date',   '2026-08-05',          0.9600),
(8, 'total_amount',   '29425.00',            0.9350),
(8, 'supplier_gstin', '24AABCA3456C3Z0',     0.9500),
-- Doc 15 (Invoice, Business 3)
(15, 'invoice_number','MAC/INV/2026/0089',   0.9400),
(15, 'invoice_date',  '2026-08-20',          0.9300),
(15, 'total_amount',  '89325.00',            0.9100),
-- Doc 16 (Invoice, Business 3)
(16, 'invoice_number','CPD/2026/0415',       0.9600),
(16, 'invoice_date',  '2026-08-28',          0.9450),
(16, 'total_amount',  '42480.00',            0.9250);


-- ── 9. invoice (6 records) ──────────────────────────────────
INSERT INTO invoice (invoice_id, document_id, business_id, supplier_id, invoice_number, invoice_date, due_date, total_amount, status) VALUES
(1, 1,  1, 1, 'TCI/2026-27/1047',   '2026-08-03', '2026-09-02', 26845.0000, 'paid'),
(2, 2,  1, 2, 'GES/INV/2026/0523',  '2026-08-10', '2026-09-10', 41440.0000, 'confirmed'),
(3, 8,  2, 3, 'AYM/TAX/26-27/0312', '2026-08-05', '2026-09-04', 29425.0000, 'paid'),
(4, 9,  2, 4, 'SFH/2026/INV/0198',  '2026-08-13', '2026-09-12', 70365.0000, 'confirmed'),
(5, 15, 3, 5, 'MAC/INV/2026/0089',  '2026-08-20', '2026-09-19', 89325.0000, 'paid'),
(6, 16, 3, 6, 'CPD/2026/0415',      '2026-08-28', '2026-09-27', 42480.0000, 'confirmed');


-- ── 10. invoice_item (14 records) ───────────────────────────
-- total_amount for each invoice = SUM((qty * unit_price) + tax_amount - discount)
INSERT INTO invoice_item (invoice_id, product_id, quantity, unit_price, tax_amount, discount) VALUES
-- Invoice 1 (supplier 1, Electronics): total 26845.00
(1, 1,  10.0000, 1200.0000, 2160.0000,    0.0000),  -- LED Module:    12000+2160=14160
(1, 2,  20.0000,  450.0000, 1620.0000,    0.0000),  -- PCB Board:      9000+1620=10620
(1, 3,   5.0000,  350.0000,  315.0000,    0.0000),  -- Capacitor Kit:  1750+315 =2065
-- Invoice 2 (supplier 2, Electronics): total 41440.00
(2, 4,  50.0000,  180.0000, 1620.0000,  450.0000),  -- HDMI Cable:    9000+1620-450=10170
(2, 5,  30.0000,  650.0000, 3510.0000,    0.0000),  -- USB Hub:      19500+3510=23010
(2, 6,  25.0000,  280.0000, 1260.0000,    0.0000),  -- Power Adapter: 7000+1260=8260
-- Invoice 3 (supplier 3, Textiles): total 29425.00
(3, 7, 100.0000,  185.0000, 1850.0000,    0.0000),  -- Cotton Yarn:  18500+1850=20350
(3, 8,  50.0000,  165.0000,  825.0000,    0.0000),  -- Polyester:     8250+825 =9075
-- Invoice 4 (supplier 4, Textiles): total 70365.00
(4, 9, 200.0000,  125.0000, 3000.0000, 1250.0000),  -- Georgette:    25000+3000-1250=26750
(4,10, 150.0000,  110.0000, 2475.0000,    0.0000),  -- Chiffon:      16500+2475=18975
(4,11, 100.0000,  220.0000, 2640.0000,    0.0000),  -- Silk:         22000+2640=24640
-- Invoice 5 (supplier 5, Automotive): total 89325.00
(5,12, 100.0000,  350.0000, 6300.0000,    0.0000),  -- Oil Filter:   35000+6300=41300
(5,13,  50.0000,  850.0000, 7650.0000, 2125.0000),  -- Brake Pad:    42500+7650-2125=48025
-- Invoice 6 (supplier 6, Automotive): total 42480.00
(6,14,  75.0000,  480.0000, 6480.0000,    0.0000);  -- Clutch Cable: 36000+6480=42480


-- ── 11. purchase_order (6 records) ──────────────────────────
INSERT INTO purchase_order (po_id, document_id, business_id, supplier_id, po_number, po_date, expected_date, status, total_amount) VALUES
(1,  3, 1, 1, 'SE/PO/2026/0021',  '2026-08-18', '2026-09-05', 'received',  24200.0000),
(2,  4, 1, 7, 'SE/PO/2026/0022',  '2026-09-01', '2026-09-20', 'received',  17000.0000),
(3, 10, 2, 3, 'PT/PO/2026/0015',  '2026-09-03', '2026-09-25', 'received',  50500.0000),
(4, 11, 2, 4, 'PT/PO/2026/0016',  '2026-09-10', '2026-09-30', 'sent',      54500.0000),
(5, 17, 3, 5, 'KA/PO/2026/0031',  '2026-09-13', '2026-10-05', 'received', 109500.0000),
(6, 18, 3, 6, 'KA/PO/2026/0032',  '2026-10-01', '2026-10-25', 'sent',      45000.0000);


-- ── 12. purchase_order_item (11 records) ────────────────────
INSERT INTO purchase_order_item (po_id, product_id, quantity, unit_price) VALUES
-- PO 1 (supplier 1): total 24200
(1, 2,  50.0000, 420.0000),   -- PCB Board:     50 × 420 = 21000
(1, 3,  10.0000, 320.0000),   -- Capacitor Kit: 10 × 320 = 3200
-- PO 2 (supplier 7): total 17000
(2, 15, 20.0000, 850.0000),   -- Copper Wire:   20 × 850 = 17000
-- PO 3 (supplier 3): total 50500
(3, 7, 200.0000, 175.0000),   -- Cotton Yarn:  200 × 175 = 35000
(3, 8, 100.0000, 155.0000),   -- Polyester:    100 × 155 = 15500
-- PO 4 (supplier 4): total 54500
(4, 9, 300.0000, 115.0000),   -- Georgette:    300 × 115 = 34500
(4,10, 200.0000, 100.0000),   -- Chiffon:      200 × 100 = 20000
-- PO 5 (supplier 5): total 109500
(5,12, 150.0000, 330.0000),   -- Oil Filter:   150 × 330 = 49500
(5,13,  75.0000, 800.0000),   -- Brake Pad:     75 × 800 = 60000
-- PO 6 (supplier 6): total 45000
(6,14, 100.0000, 450.0000);   -- Clutch Cable: 100 × 450 = 45000


-- ── 13. delivery_challan (4 records) ────────────────────────
INSERT INTO delivery_challan (dc_id, document_id, business_id, supplier_id, dc_number, dc_date, vehicle_number, status) VALUES
(1,  5, 1, 1, 'TCI/DC/2026/0310', '2026-09-08', 'DL 01 AB 1234', 'delivered'),
(2, 12, 2, 3, 'AYM/DC/2026/0215', '2026-09-18', 'GJ 01 CD 5678', 'delivered'),
(3, 13, 2, 4, 'SFH/DC/2026/0122', '2026-10-03', 'GJ 05 EF 9012', 'dispatched'),
(4, 19, 3, 5, 'MAC/DC/2026/0097', '2026-10-06', 'MH 12 GH 3456', 'delivered');


-- ── 14. delivery_challan_item (6 records) ───────────────────
INSERT INTO delivery_challan_item (dc_id, product_id, quantity) VALUES
-- DC 1 (supplier 1)
(1, 1, 10.0000),   -- LED Module
(1, 2, 20.0000),   -- PCB Board
-- DC 2 (supplier 3)
(2, 7, 100.0000),  -- Cotton Yarn
(2, 8,  50.0000),  -- Polyester Yarn
-- DC 3 (supplier 4)
(3, 9, 200.0000),  -- Georgette Fabric
-- DC 4 (supplier 5)
(4,12, 100.0000);  -- Engine Oil Filter


-- ── 15. document_item (raw extracted items — 10 records) ────
-- These represent the raw OCR extraction layer for 4 documents.
INSERT INTO document_item (document_id, product_id, description, quantity, unit_price, tax_amount, discount) VALUES
-- Doc 1 (invoice from TCI)
(1, 1, 'LED Display Module 7 inch',   10.0000, 1200.0000, 2160.0000,    0.0000),
(1, 2, 'PCB Circuit Board FR4',       20.0000,  450.0000, 1620.0000,    0.0000),
(1, 3, 'Capacitor Kit 100 pc',         5.0000,  350.0000,  315.0000,    0.0000),
-- Doc 3 (PO to TCI)
(3, 2, 'PCB Boards - Bulk Order',     50.0000,  420.0000,    0.0000,    0.0000),
(3, 3, 'Capacitor Kits',              10.0000,  320.0000,    0.0000,    0.0000),
-- Doc 8 (invoice from AYM)
(8, 7, 'Cotton Yarn 40s Combed',     100.0000,  185.0000, 1850.0000,    0.0000),
(8, 8, 'Polyester Yarn 60s',          50.0000,  165.0000,  825.0000,    0.0000),
-- Doc 15 (invoice from MAC)
(15,12,'Engine Oil Filter Standard', 100.0000,  350.0000, 6300.0000,    0.0000),
(15,13,'Ceramic Brake Pad Set',       50.0000,  850.0000, 7650.0000, 2125.0000),
-- Doc 17 (PO to MAC)
(17,12,'Oil Filter - Bulk 150 pcs',  150.0000,  330.0000,    0.0000,    0.0000);

-- Explicit demonstration IDs do not advance GENERATED identity sequences.
-- Move each affected sequence to its seeded maximum so new application inserts
-- receive IDs beyond the demonstration records.
DO $$
DECLARE
    item RECORD;
    max_id BIGINT;
    sequence_name TEXT;
BEGIN
    FOR item IN
        SELECT * FROM (VALUES
            ('business', 'business_id'),
            ('document_type', 'type_id'),
            ('app_user', 'user_id'),
            ('model', 'model_id'),
            ('supplier', 'supplier_id'),
            ('product', 'product_id'),
            ('document', 'document_id'),
            ('invoice', 'invoice_id'),
            ('purchase_order', 'po_id'),
            ('delivery_challan', 'dc_id')
        ) AS sequence_targets(table_name, column_name)
    LOOP
        EXECUTE format('SELECT MAX(%I) FROM %I', item.column_name, item.table_name)
            INTO max_id;
        sequence_name := pg_get_serial_sequence(
            format('%I.%I', 'public', item.table_name),
            item.column_name
        );
        IF sequence_name IS NOT NULL THEN
            PERFORM setval(sequence_name, GREATEST(COALESCE(max_id, 1), 1), max_id IS NOT NULL);
        END IF;
    END LOOP;
END
$$;
