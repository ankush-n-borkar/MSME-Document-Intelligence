# Schema Mapping — AI-Powered Document Intelligence for MSMEs

This document is the authoritative reference for all database decisions in the project.
Every entity from the ER diagram is listed with its storage location, attributes, keys,
relationships, and reasoning.

---

## 1. Storage Decision Summary

| ER Entity | Storage | Table / Collection |
|---|---|---|
| Business | PostgreSQL | `business` |
| User | PostgreSQL | `app_user` (ER-facing name: User) |
| DocumentType | PostgreSQL | `document_type` |
| Document | PostgreSQL | `document` |
| ExtractedField | PostgreSQL | `extracted_data` (ER-facing name: ExtractedField) |
| AIModel (Model) | PostgreSQL | `model` |
| Supplier | PostgreSQL | `supplier` |
| Product | PostgreSQL | `product` |
| DocumentItem | PostgreSQL | `document_item` |
| Invoice | PostgreSQL | `invoice` |
| InvoiceItem | PostgreSQL | `invoice_item` |
| PurchaseOrder | PostgreSQL | `purchase_order` |
| PurchaseOrderItem | PostgreSQL | `purchase_order_item` |
| DeliveryChallan | PostgreSQL | `delivery_challan` |
| DeliveryChallanItem | PostgreSQL | `delivery_challan_item` |
| DocumentVersion | MongoDB | `document_versions` |
| ProcessingLog | MongoDB | `processing_logs` |
| Raw OCR Output | MongoDB | `ocr_results` |
| AI Extraction JSON | MongoDB | `extraction_results` |

---

## 2. PostgreSQL Tables

### 2.1 `business`

Represents an MSME organisation using the system.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| business_id | SERIAL | PRIMARY KEY | Auto-increment |
| business_name | VARCHAR(200) | NOT NULL | |
| gstin | VARCHAR(15) | UNIQUE | GST Identification Number |
| industry_type | VARCHAR(100) | | |
| phone | VARCHAR(20) | | |
| address | TEXT | | |

**Relationships:**
- `business` 1 → M `app_user` (a business has many users)
- `business` 1 → M `supplier` (a business has many suppliers)

---

### 2.2 `app_user` (ER entity: User)

System users who belong to a business and upload documents.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| user_id | SERIAL | PRIMARY KEY | |
| business_id | INTEGER | FK → business.business_id, NOT NULL | |
| name | VARCHAR(150) | NOT NULL | |
| email | VARCHAR(200) | UNIQUE, NOT NULL | |
| password_hash | VARCHAR(255) | NOT NULL | Scrypt hash — never plaintext |
| role | VARCHAR(50) | NOT NULL | e.g. admin, staff |
| phone | VARCHAR(20) | | |

**Relationships:**
- `app_user` M → 1 `business`
- `app_user` 1 → M `document`

---

### 2.3 `document_type`

Lookup table classifying document categories.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| type_id | SERIAL | PRIMARY KEY | |
| type_name | VARCHAR(100) | UNIQUE, NOT NULL | invoice, purchase_order, quotation, receipt, delivery_challan |
| description | TEXT | | |

> **Quotation and Receipt:** These document types do not have dedicated entity tables in the
> ER diagram. They are represented entirely through `document_type` classification combined
> with the generic `document` and `document_item` tables. This is the approved approach.

---

### 2.4 `document`

Central record for every uploaded file. Created immediately on upload.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| document_id | SERIAL | PRIMARY KEY | |
| user_id | INTEGER | FK → app_user.user_id, NOT NULL | Uploader |
| type_id | INTEGER | FK → document_type.type_id | Resolved after classification |
| file_name | VARCHAR(255) | NOT NULL | Original filename |
| file_type | VARCHAR(20) | NOT NULL | pdf, jpg, png, etc. |
| upload_date | TIMESTAMP | NOT NULL, DEFAULT NOW() | |
| status | VARCHAR(50) | NOT NULL, DEFAULT 'pending' | pending, processing, completed, failed |
| confidence_score | NUMERIC(5,4) | CHECK (0 ≤ x ≤ 1) | Overall AI confidence |

**Relationships:**
- `document` M → 1 `app_user`
- `document` M → 1 `document_type`
- `document` 1 → M `document_item`
- `document` 1 → M `extracted_data`
- `document` 1 → 0..1 `invoice` *(interpretation — see §4.1)*
- `document` 1 → 0..1 `purchase_order` *(interpretation — see §4.1)*
- `document` 1 → 0..1 `delivery_challan` *(interpretation — see §4.1)*
- MongoDB: 1 → M `document_versions`, 1 → M `processing_logs`, 1 → 1 `ocr_results`

---

### 2.5 `extracted_data` (ER entity: ExtractedField)

Normalised, reviewable key-value pairs extracted from a document by the AI pipeline.
Stored in PostgreSQL so the faculty can query, JOIN, and validate them using SQL.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| field_id | SERIAL | PRIMARY KEY | |
| document_id | INTEGER | FK → document.document_id, NOT NULL | |
| field_name | VARCHAR(100) | NOT NULL | e.g. invoice_number, total_amount |
| field_value | TEXT | | Extracted value as text |
| confidence_score | NUMERIC(5,4) | CHECK (0 ≤ x ≤ 1) | Per-field confidence |

**Relationships:**
- `extracted_data` M → 1 `document`

> **Why PostgreSQL?** These are the structured, reviewable results a user confirms or corrects.
> The raw, full-JSON extraction output is kept in MongoDB (`extraction_results`).

---

### 2.6 `model` (ER entity: Model)

Registry of AI models used for OCR and extraction. Allows tracing which model processed a document.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| model_id | SERIAL | PRIMARY KEY | |
| model_name | VARCHAR(100) | NOT NULL | e.g. PaddleOCR |
| model_version | VARCHAR(50) | NOT NULL | e.g. 2.7.0 |
| task_type | VARCHAR(50) | NOT NULL | ocr, classification, extraction |
| created_at | TIMESTAMP | DEFAULT NOW() | |

**Relationships:**
- `model` 1 → M MongoDB `processing_logs` (via model_id reference)

---

### 2.7 `supplier`

Supplier master data maintained per business.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| supplier_id | SERIAL | PRIMARY KEY | |
| business_id | INTEGER | FK → business.business_id, NOT NULL | |
| supplier_name | VARCHAR(200) | NOT NULL | |
| gstin | VARCHAR(15) | | |
| contact_person | VARCHAR(150) | | |
| phone | VARCHAR(20) | | |
| email | VARCHAR(200) | | |
| address | TEXT | | |

**Relationships:**
- `supplier` M → 1 `business`
- `supplier` 1 → M `product`

---

### 2.8 `product`

Product / item master data, associated with a supplier.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| product_id | SERIAL | PRIMARY KEY | |
| supplier_id | INTEGER | FK → supplier.supplier_id | Nullable — product may be unlinked |
| product_name | VARCHAR(200) | NOT NULL | |
| hsn_code | VARCHAR(20) | | HSN/SAC code for GST |
| unit | VARCHAR(50) | | e.g. kg, pcs, litre |
| category | VARCHAR(100) | | |

**Relationships:**
- `product` M → 1 `supplier`
- `product` 1 → M `document_item`
- `product` 1 → M `invoice_item`
- `product` 1 → M `purchase_order_item`
- `product` 1 → M `delivery_challan_item`

> **Ambiguity §4.2:** The ER diagram shows Supplier "provides" M Products (1:M) but the
> Product entity does not display `supplier_id` as an attribute. `supplier_id` is added as
> an FK based on the relationship cardinality in the diagram.

---

### 2.9 `document_item`

Generic line items extracted from any document during OCR processing. Represents the raw
extracted row before it is confirmed and assigned to a typed document (Invoice, PO, etc.).

| Column | Type | Constraint | Notes |
|---|---|---|---|
| document_item_id | SERIAL | PRIMARY KEY | |
| document_id | INTEGER | FK → document.document_id, NOT NULL | Source document |
| product_id | INTEGER | FK → product.product_id | May be NULL until matched |
| description | TEXT | | Raw description text from OCR |
| quantity | NUMERIC(12,4) | | |
| unit_price | NUMERIC(14,4) | | |
| tax_amount | NUMERIC(14,4) | | |
| discount | NUMERIC(14,4) | | |

**Relationships:**
- `document_item` M → 1 `document`
- `document_item` M → 1 `product`

> **See §4.3 for the DocumentItem vs InvoiceItem/POItem/DCItem relationship analysis.**

---

### 2.10 `invoice`

Structured invoice record, confirmed and validated after OCR processing.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| invoice_id | SERIAL | PRIMARY KEY | |
| document_id | INTEGER | FK → document.document_id, UNIQUE | Source document (1:1) |
| supplier_id | INTEGER | FK → supplier.supplier_id | Issuing supplier |
| invoice_number | VARCHAR(100) | NOT NULL | |
| invoice_date | DATE | | |
| due_date | DATE | | |
| total_amount | NUMERIC(16,4) | | |
| status | VARCHAR(50) | DEFAULT 'draft' | draft, confirmed, paid |

**Relationships:**
- `invoice` M → 1 `document`
- `invoice` 1 → M `invoice_item`

---

### 2.11 `invoice_item`

Line items belonging to a confirmed invoice.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| invoice_item_id | SERIAL | PRIMARY KEY | |
| invoice_id | INTEGER | FK → invoice.invoice_id, NOT NULL | |
| product_id | INTEGER | FK → product.product_id | |
| quantity | NUMERIC(12,4) | NOT NULL | |
| unit_price | NUMERIC(14,4) | NOT NULL | |
| tax_amount | NUMERIC(14,4) | DEFAULT 0 | |
| discount | NUMERIC(14,4) | DEFAULT 0 | |

**Relationships:**
- `invoice_item` M → 1 `invoice`
- `invoice_item` M → 1 `product`

---

### 2.12 `purchase_order`

Confirmed purchase order record.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| po_id | SERIAL | PRIMARY KEY | |
| document_id | INTEGER | FK → document.document_id, UNIQUE | Source document |
| supplier_id | INTEGER | FK → supplier.supplier_id | |
| po_number | VARCHAR(100) | NOT NULL | |
| po_date | DATE | | |
| expected_date | DATE | | |
| status | VARCHAR(50) | DEFAULT 'draft' | draft, sent, received, cancelled |
| total_amount | NUMERIC(16,4) | | |

**Relationships:**
- `purchase_order` M → 1 `document`
- `purchase_order` 1 → M `purchase_order_item`

---

### 2.13 `purchase_order_item`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| po_item_id | SERIAL | PRIMARY KEY | |
| po_id | INTEGER | FK → purchase_order.po_id, NOT NULL | |
| product_id | INTEGER | FK → product.product_id | |
| quantity | NUMERIC(12,4) | NOT NULL | |
| unit_price | NUMERIC(14,4) | NOT NULL | |

**Relationships:**
- `purchase_order_item` M → 1 `purchase_order`
- `purchase_order_item` M → 1 `product`

---

### 2.14 `delivery_challan`

Confirmed delivery challan record.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| dc_id | SERIAL | PRIMARY KEY | |
| document_id | INTEGER | FK → document.document_id, UNIQUE | Source document |
| supplier_id | INTEGER | FK → supplier.supplier_id | |
| dc_number | VARCHAR(100) | NOT NULL | |
| dc_date | DATE | | |
| vehicle_number | VARCHAR(50) | | |
| status | VARCHAR(50) | DEFAULT 'draft' | draft, dispatched, delivered |

**Relationships:**
- `delivery_challan` M → 1 `document`
- `delivery_challan` 1 → M `delivery_challan_item`

---

### 2.15 `delivery_challan_item`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| dc_item_id | SERIAL | PRIMARY KEY | |
| dc_id | INTEGER | FK → delivery_challan.dc_id, NOT NULL | |
| product_id | INTEGER | FK → product.product_id | |
| quantity | NUMERIC(12,4) | NOT NULL | |

**Relationships:**
- `delivery_challan_item` M → 1 `delivery_challan`
- `delivery_challan_item` M → 1 `product`

---

## 3. MongoDB Collections

### 3.1 `document_versions`

Corresponds to the ER entity **DocumentVersion**. Stores per-version snapshots of OCR text
and extracted JSON. Flexible schema because layout and fields vary per document type.

```json
{
  "_id": "ObjectId",
  "document_id": 42,
  "version_no": 1,
  "file_path": "storage/uploads/2026/11/abc123.pdf",
  "ocr_text": "INVOICE\nDate: 2026-10-01\n...",
  "extracted_json": {
    "invoice_number": "INV-2026-001",
    "total_amount": "15000.00",
    "line_items": [...]
  },
  "created_at": "2026-11-21T10:00:00Z"
}
```

**References PostgreSQL:** `document.document_id`

---

### 3.2 `processing_logs`

Corresponds to the ER entity **ProcessingLog**. Stores full per-run processing details.
Schema varies by model type and error scenario — unsuitable for rigid SQL columns.

```json
{
  "_id": "ObjectId",
  "document_id": 42,
  "model_id": 1,
  "model_name": "PaddleOCR",
  "model_version": "2.7.0",
  "status": "completed",
  "processing_time_ms": 3240,
  "error_message": null,
  "created_at": "2026-11-21T10:00:03Z",
  "details": {
    "ocr_pages": 1,
    "words_detected": 312
  }
}
```

**References PostgreSQL:** `document.document_id`, `model.model_id`

---

### 3.3 `ocr_results`

Raw OCR output per document page. Structure depends on PaddleOCR output format.

```json
{
  "_id": "ObjectId",
  "document_id": 42,
  "page": 1,
  "raw_blocks": [
    {
      "text": "INVOICE",
      "confidence": 0.998,
      "bbox": [[10, 5], [150, 5], [150, 25], [10, 25]]
    }
  ],
  "created_at": "2026-11-21T10:00:01Z"
}
```

---

### 3.4 `extraction_results`

Full AI extraction JSON output before normalisation into `extracted_data`. Preserves the
complete model response for audit and reprocessing.

```json
{
  "_id": "ObjectId",
  "document_id": 42,
  "model_id": 1,
  "document_type": "invoice",
  "fields": {
    "invoice_number": {"value": "INV-001", "confidence": 0.95},
    "invoice_date":   {"value": "2026-10-01", "confidence": 0.91},
    "total_amount":   {"value": "15000.00", "confidence": 0.88}
  },
  "created_at": "2026-11-21T10:00:02Z"
}
```

---

## 4. Ambiguities and Interpretations

### 4.1 Document → Invoice / PurchaseOrder / DeliveryChallan Link

**Ambiguity:** The ER diagram does not show an explicit FK from `Invoice`, `PurchaseOrder`,
or `DeliveryChallan` back to `Document`.

**Interpretation:** Each specialised document (Invoice, PO, DC) is extracted from exactly one
source `Document`. A `document_id` FK is added to each of these tables with a UNIQUE constraint
(1:1 relationship). This preserves traceability from the structured record back to the raw upload.

---

### 4.2 Supplier → Product FK

**Ambiguity:** The ER diagram shows Supplier "provides" M Products (1:M cardinality) but the
Product attributes do not list `supplier_id`.

**Interpretation:** `supplier_id` is added as a nullable FK in `product`. Nullable because a product
may be created from an extraction before a supplier is matched.

---

### 4.3 DocumentItem vs InvoiceItem / PurchaseOrderItem / DeliveryChallanItem

**Ambiguity:** The ER diagram shows a "used_in" M:M relationship from DocumentItem to Invoice,
PurchaseOrder and DeliveryChallan, which appears to overlap with the specialised item tables.

**Interpretation:**

- **`document_item`** = raw line items extracted by OCR from any uploaded document, regardless
  of type. Created automatically during processing. May have NULL `product_id` before matching.
- **`invoice_item` / `purchase_order_item` / `delivery_challan_item`** = validated, confirmed
  line items belonging to the finalised typed record. Created when the document is reviewed and
  confirmed by the user.

The "used_in" M:M in the ER diagram is interpreted as a conceptual relationship indicating that
the products captured in `document_item` are the same products that end up in the specialised
item tables — connected through the shared `product_id`. A direct FK from the specialised item
tables back to `document_item` is **not** implemented because:

1. It creates tight coupling between extraction and validation layers.
2. The ER diagram does not explicitly define a junction table for this M:M.
3. It is not needed for the demonstration queries required by the faculty.

Both layers are preserved as required. Neither is merged or removed.

---

### 4.4 Quotation and Receipt Entities

**Ambiguity:** The synopsis lists five document types (invoices, purchase orders, quotations,
delivery challans, receipts) but the ER diagram only defines specialised entity tables for
Invoice, PurchaseOrder and DeliveryChallan.

**Decision (from task instructions):** Quotations and Receipts are handled via the
`document_type` lookup and the generic `document` + `document_item` structure. No separate
entity tables are created.

---

### 4.5 Business → Document Link

**Ambiguity:** The ER diagram does not show a direct relationship between `Business` and
`Document`.

**Interpretation:** Business context is derived through the join chain:
`document` → `app_user` → `business`. No direct FK is added.

---

## 5. Relationship Cardinality Reference

| From | Relationship | To | Cardinality |
|---|---|---|---|
| business | has | app_user (User) | 1 : M |
| business | for | supplier | 1 : M |
| app_user (User) | uploads | document | 1 : M |
| document_type | classifies | document | 1 : M |
| document | contains | document_item | 1 : M |
| document | extracts | extracted_data (ExtractedField) | 1 : M |
| document | source_of | invoice | 1 : 0..1 |
| document | source_of | purchase_order | 1 : 0..1 |
| document | source_of | delivery_challan | 1 : 0..1 |
| supplier | provides | product | 1 : M |
| product | appears_in | document_item | 1 : M |
| product | referenced_in | invoice_item | 1 : M |
| product | referenced_in | purchase_order_item | 1 : M |
| product | referenced_in | delivery_challan_item | 1 : M |
| invoice | has | invoice_item | 1 : M |
| purchase_order | has | purchase_order_item | 1 : M |
| delivery_challan | has | delivery_challan_item | 1 : M |
| model (Model) | processes | processing_logs (MongoDB) | 1 : M |
| document | versioned_in | document_versions (MongoDB) | 1 : M |
| document | logged_in | processing_logs (MongoDB) | 1 : M |
