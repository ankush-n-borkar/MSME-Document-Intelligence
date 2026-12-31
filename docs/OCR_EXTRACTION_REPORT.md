# Phase 6 OCR & Field Extraction Report

This report documents the OCR, classification, extraction, and validation behaviour observed on real pretrained PaddleOCR (`PP-OCRv5_server_det`, `en_PP-OCRv5_mobile_rec`, `PP-LCNet_x1_0_textline_ori`) runs against the sample MSME documents in `backend/tests/sample_docs/`.

## 1. Sample Documents & Observed Results

| Sample Document | Format | Classification | Observed Extracted Fields | Items / Validation Notes |
|---|---|---|---|---|
| `sample_invoice_tabular.png` | PNG (Tabular GST Invoice) | `invoice` (type_id=1) | `invoice_number`, `invoice_date`, `due_date`, `gstin_supplier`, `tax_amount`, `total_amount` | `test_real_ocr_invoice_tabular_png` **PASSED**. Extracted >= 2 line items and overall validation confidence > 0.75. |
| `sample_invoice_inline.pdf` | PDF (Inline Layout Invoice) | `invoice` (type_id=1) | `invoice_number`, `invoice_date`, `total_amount` | `test_real_ocr_invoice_inline_pdf_detects_mismatch_for_review` **PASSED**. Correctly detected intentional item-sum vs `total_amount` mismatch and flagged `requires_human_review=True` (`pending`). |
| `sample_purchase_order.jpg` | JPG (Purchase Order) | `purchase_order` (type_id=2) | `po_number`, `po_date`, `expected_delivery_date`, `total_amount` | `test_real_ocr_purchase_order_jpg` **PASSED**. Correctly normalized `DD/MM/YYYY` dates into ISO `YYYY-MM-DD`. |
| `sample_delivery_challan.pdf` | PDF (Delivery Challan) | `delivery_challan` (type_id=3) | `supplier_name`, `gstin_supplier`, `challan_date`, `vehicle_number` (in run); `challan_number` failed initially | Initial OCR read `Challan No` as `Cha11an No: DC-MAC-2026-09` and `vehicle_number` captured trailing `Transporter`. Classifier/extractor patterns were updated for `cha[l1]{2}an`, bounded `vehicle_number`, and `DC-...` fallback. Isolated post-edit full-OCR PDF re-run was blocked by sandbox access to `C:\Users\ankus\.paddlex\official_models`. |
| `sample_unsupported_menu.png` | PNG (Cafeteria Lunch Menu) | `unknown` (type_id=None) | Conservative generic scan | `test_unsupported_document_not_confidently_classified` **PASSED**. Did not assign a confident business document type; flagged `CLASSIFICATION_UNCERTAIN` for human review. |

## 2. Fields Extracted Reliably vs. Manual Review Cases

### Extracted Automatically on Clean/Structured Layouts
- **Document Classification:** Keyword + header-context classifier (`RuleBasedDocumentClassifier`) reliably separates `invoice`, `purchase_order`, `delivery_challan`, `quotation`, and `receipt`, while rejecting non-business documents as `unknown`.
- **Identifiers & Dates:** Labeled invoice numbers (`TCI/2026/1047`, `GES-2026-882`), PO numbers (`PO/PTL/2026/301`), quotation/receipt references, and multi-format dates (`DD-MM-YYYY`, `DD/MM/YYYY`, `YYYY-MM-DD`) normalized to `YYYY-MM-DD`.
- **GSTIN & Taxes:** 15-character GSTIN tokens, `CGST` + `SGST` summation, `IGST`, and `Grand Total` / `Order Total`.
- **Line Items:** Tabular rows with quantities/rates and inline `Qty X Rate Y` rows stored into PostgreSQL `document_item`.

### Cases Flagged for Manual Correction in Human Review UI (`/review`)
- **OCR Character Confusions:** Visually similar characters (e.g., `ll` -> `11` in `Cha11an`, `0`/`O`, `1`/`I` in GSTINs) fail strict regex validation (`INVALID_GSTIN_FORMAT`) or drop field confidence below `0.85`.
- **Adjacent Column Merge:** Multi-column headers on the same baseline (e.g., `Vehicle No` and `Transporter`) require boundary-delimited patterns or manual trimming.
- **Totals & Line-Item Mismatches:** When `sum(quantity * unit_price - discount) + tax_amount` diverges from `total_amount` beyond tolerance (`max(2.0, 1%)`), `AMOUNT_CONSISTENCY_MISMATCH` forces `status='pending'` and `requires_human_review=True`.
- **Missing Required Fields / Low Scan Quality:** Unread fields (`MISSING_REQUIRED_FIELD`), blurry scans (Laplacian sharpness < 45.0), or low resolution (< 400px) surface amber validation banners in `/documents/:id` and `/review` so corrections persist to PostgreSQL (`extracted_data`) and create a new MongoDB `document_versions` snapshot.
