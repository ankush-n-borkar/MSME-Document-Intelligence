# ER Diagram — AI-Powered Document Intelligence for MSMEs

This document transcribes the visual ER diagram into a Mermaid diagram and a full
attribute reference. The Mermaid diagram represents the **approved schema mapping**
described in `SCHEMA_MAPPING.md`.

> **Source:** MSME_Document_Intelligence_ER_Diagram.pdf (extracted and read directly).
> MongoDB entities (DocumentVersion, ProcessingLog) are shown with a `[M]` prefix
> in the entity name because Mermaid erDiagram does not support mixed-database annotations.

---

## Mermaid ER Diagram

```mermaid
erDiagram
    BUSINESS {
        serial business_id PK
        varchar business_name
        varchar gstin
        varchar industry_type
        varchar phone
        text address
    }

    USERS {
        serial user_id PK
        int business_id FK
        varchar name
        varchar email
        varchar password_hash
        varchar role
        varchar phone
    }

    DOCUMENT_TYPE {
        serial type_id PK
        varchar type_name
        text description
    }

    DOCUMENT {
        serial document_id PK
        int user_id FK
        int type_id FK
        varchar file_name
        varchar file_type
        timestamp upload_date
        varchar status
        numeric confidence_score
    }

    EXTRACTED_FIELD {
        serial field_id PK
        int document_id FK
        varchar field_name
        text field_value
        numeric confidence_score
    }

    AI_MODEL {
        serial model_id PK
        varchar model_name
        varchar model_version
        varchar task_type
        timestamp created_at
    }

    SUPPLIER {
        serial supplier_id PK
        int business_id FK
        varchar supplier_name
        varchar gstin
        varchar contact_person
        varchar phone
        varchar email
        text address
    }

    PRODUCT {
        serial product_id PK
        int supplier_id FK
        varchar product_name
        varchar hsn_code
        varchar unit
        varchar category
    }

    DOCUMENT_ITEM {
        serial document_item_id PK
        int document_id FK
        int product_id FK
        text description
        numeric quantity
        numeric unit_price
        numeric tax_amount
        numeric discount
    }

    INVOICE {
        serial invoice_id PK
        int document_id FK
        int supplier_id FK
        varchar invoice_number
        date invoice_date
        date due_date
        numeric total_amount
        varchar status
    }

    INVOICE_ITEM {
        serial invoice_item_id PK
        int invoice_id FK
        int product_id FK
        numeric quantity
        numeric unit_price
        numeric tax_amount
        numeric discount
    }

    PURCHASE_ORDER {
        serial po_id PK
        int document_id FK
        int supplier_id FK
        varchar po_number
        date po_date
        date expected_date
        varchar status
        numeric total_amount
    }

    PURCHASE_ORDER_ITEM {
        serial po_item_id PK
        int po_id FK
        int product_id FK
        numeric quantity
        numeric unit_price
    }

    DELIVERY_CHALLAN {
        serial dc_id PK
        int document_id FK
        int supplier_id FK
        varchar dc_number
        date dc_date
        varchar vehicle_number
        varchar status
    }

    DELIVERY_CHALLAN_ITEM {
        serial dc_item_id PK
        int dc_id FK
        int product_id FK
        numeric quantity
    }

    BUSINESS           ||--o{ USERS              : "has"
    BUSINESS           ||--o{ SUPPLIER           : "for"
    USERS              ||--o{ DOCUMENT           : "uploads"
    DOCUMENT_TYPE      ||--o{ DOCUMENT           : "classifies"
    DOCUMENT           ||--o{ DOCUMENT_ITEM      : "contains"
    DOCUMENT           ||--o{ EXTRACTED_FIELD    : "extracts"
    DOCUMENT           ||--o| INVOICE            : "source_of"
    DOCUMENT           ||--o| PURCHASE_ORDER     : "source_of"
    DOCUMENT           ||--o| DELIVERY_CHALLAN   : "source_of"
    SUPPLIER           ||--o{ PRODUCT            : "provides"
    PRODUCT            ||--o{ DOCUMENT_ITEM      : "appears_in"
    PRODUCT            ||--o{ INVOICE_ITEM       : "referenced_in"
    PRODUCT            ||--o{ PURCHASE_ORDER_ITEM: "referenced_in"
    PRODUCT            ||--o{ DELIVERY_CHALLAN_ITEM: "referenced_in"
    INVOICE            ||--o{ INVOICE_ITEM       : "has"
    PURCHASE_ORDER     ||--o{ PURCHASE_ORDER_ITEM: "has"
    DELIVERY_CHALLAN   ||--o{ DELIVERY_CHALLAN_ITEM: "has"
```

---

## MongoDB Entities (not in Mermaid above)

These entities are stored in MongoDB. They reference PostgreSQL IDs but are not
linked via foreign key constraints — the backend application enforces referential
integrity at the application level.

### document_versions
Corresponds to ER entity: **DocumentVersion**

| Field | Type | Notes |
|---|---|---|
| _id | ObjectId | MongoDB PK |
| document_id | int | References PostgreSQL document.document_id |
| version_no | int | Sequential version number |
| file_path | string | Path to stored file |
| ocr_text | string | Full OCR text for this version |
| extracted_json | object | Full extraction output for this version |
| created_at | datetime | |

### processing_logs
Corresponds to ER entity: **ProcessingLog**

| Field | Type | Notes |
|---|---|---|
| _id | ObjectId | MongoDB PK |
| document_id | int | References PostgreSQL document.document_id |
| model_id | int | References PostgreSQL model.model_id |
| model_name | string | Denormalised for readability |
| status | string | completed, failed, partial |
| processing_time_ms | int | |
| error_message | string | null if successful |
| created_at | datetime | |
| details | object | Variable per model type |

---

## Original ER Diagram — Entity and Attribute Transcription

Transcribed directly from the visual ER diagram image.

| Entity | Type | PK | Attributes (as shown in diagram) |
|---|---|---|---|
| Business | Strong | business_id | business_name, gstin, industry_type, phone, address |
| User | Strong | user_id | name, email, password_hash, role, phone |
| Document | Strong | document_id | file_name, file_type, document_type, upload_date, status, confidence_score |
| DocumentVersion | Strong | version_id | document_id, version_no, file_path, ocr_text, extracted_json, created_at |
| DocumentType | Strong | type_id | type_name, description |
| ExtractedField | Strong | field_id | document_id, field_name, field_value, confidence_score |
| Model | Strong | model_id | model_name, model_version, task_type, created_at |
| ProcessingLog | Strong | log_id | document_id, model_id, status, processing_time, error_message, created_at |
| Supplier | Strong | supplier_id | supplier_name, gstin, contact_person, phone, email, address |
| Product | Strong | product_id | product_name, hsn_code, unit, category |
| DocumentItem | Weak/Associative | document_item_id | document_id, product_id, description, quantity, unit_price, tax_amount, discount |
| Invoice | Strong | Invoice_id | invoice_number, invoice_date, due_date, total_amount, status |
| InvoiceItem | Weak/Associative | invoice_item_id | invoice_id, product_id, quantity, unit_price, tax_amount, discount |
| PurchaseOrder | Strong | po_id | po_number, po_date, expected_date, status, total_amount |
| PurchaseOrderItem | Weak/Associative | po_item_id | po_id, product_id, quantity, unit_price |
| DeliveryChallan | Strong | dc_id | dc_number, dc_date, vehicle_number, status |
| DeliveryChallanItem | Weak/Associative | dc_item_id | dc_id, product_id, quantity |

## Original ER Diagram — Relationship Transcription

| Relationship | From Entity | To Entity | Cardinality |
|---|---|---|---|
| has | Business | User | 1 : M |
| for | Business | Supplier | 1 : M |
| uploads | User | Document | 1 : M |
| has | Document | DocumentVersion | 1 : M |
| belongs_to | Document | DocumentType | M : 1 |
| extracts | Document | ExtractedField | 1 : M |
| (implicit) | Document | ProcessingLog | 1 : M |
| processes | AIModel | ProcessingLog | 1 : M |
| provides | Supplier | Product | 1 : M |
| appears_in | Product | DocumentItem | 1 : M |
| used_in | DocumentItem | Invoice / PO / DC | M : M (interpreted — see SCHEMA_MAPPING §4.3) |
| has | Invoice | InvoiceItem | 1 : M |
| has | PurchaseOrder | PurchaseOrderItem | 1 : M |
| has | DeliveryChallan | DeliveryChallanItem | 1 : M |
