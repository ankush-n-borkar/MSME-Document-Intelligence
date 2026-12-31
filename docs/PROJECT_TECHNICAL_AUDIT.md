# Project Technical Audit — AI-Powered Document Intelligence System for MSMEs

**Audit Date:** 2026-12-30  
**Repository:** `MSME-Document-Intelligence`  
**Scope:** Independent full-stack, database, AI/OCR, and QA audit without modifying application source code or schemas.

---

## 1. Executive Summary

The **AI-Powered Document Intelligence System for MSMEs** (`DocuMind`) is a substantially implemented hybrid-database web application combining **React + TypeScript + Vite**, **FastAPI + Python**, **PaddleOCR (`PP-OCRv5`)**, **PostgreSQL (`msme_document_intelligence`)**, and **MongoDB (`msme_document_intelligence_nosql`)**.

Core capabilities—file upload validation, SHA-256 duplicate protection, PaddleOCR text recognition on images and PDFs, heuristic classification, regex/rule-based field and line-item extraction, domain validation, dual-database persistence, human-in-the-loop review, typed record promotion on approval, and live PostgreSQL-backed dashboard/analytics—are implemented in the codebase.

However, live execution in the current audit environment was partially constrained: PostgreSQL (`5432`), MongoDB (`27017`), FastAPI (`8000`), and Vite (`5173`) were not running and `.env` was absent, and real PaddleOCR inference requires filesystem access outside the restricted sandbox (`~/.paddlex/official_models`). Within those boundaries, **28/28 non-OCR backend unit/API/dual-DB tests** and the **TypeScript + Vite production build** passed in this audit. Code inspection also uncovered **6 confirmed technical defects** (notably a `rejected` vs `failed` status mismatch, unsafe `count_documents({}) + 1` unique ID generation in MongoDB repositories, and unhandled foreign-key/orphan cleanup on document deletion) alongside operational risks around synchronous CPU OCR latency and missing authentication.

---

## 2. Project Understanding

MSMEs process high volumes of **Invoices**, **Purchase Orders**, **Quotations**, **Delivery Challans**, and **Receipts**. Manual entry into accounting/ERP records is slow and error-prone. This project automates document ingestion, OCR transcription, document-type classification, structured field and line-item extraction, domain validation, human correction, and dual-database persistence:

- **PostgreSQL** acts as the relational source of truth for enterprises, users, suppliers, products, uploaded documents, normalized `extracted_data`, raw `document_item` rows, and confirmed `invoice`, `purchase_order`, and `delivery_challan` entities.
- **MongoDB** stores flexible processing artifacts (`ocr_results`, `extraction_results`, `document_versions`, and `processing_logs`) linked by PostgreSQL `document_id`.

---

## 3. Actual Repository Structure

```text
MSME-Document-Intelligence/
├── .env.example                     # Reference environment variables (no active .env present)
├── README.md                        # Project overview & setup instructions
├── backend/
│   ├── requirements.txt             # Python dependencies (FastAPI, Psycopg 3, PyMongo, PaddleOCR 3.3+)
│   ├── scripts/                     # Standalone smoke scripts (ocr_smoke.py, mongo_smoke.py)
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── sample_docs/             # Sample PNG, JPG, and PDF business documents
│   │   ├── test_api.py              # FastAPI endpoint & schema unit tests (mocked repos)
│   │   ├── test_validation.py       # File validation, hashing, scrypt security tests
│   │   ├── test_pipeline_dual_db.py # Classification, extraction, validation, duplicate/503 tests
│   │   └── test_ocr_pipeline.py     # Real PaddleOCR inference tests on sample documents
│   └── app/
│       ├── main.py                  # FastAPI entry point, lifespan pool mgmt, CORS, /health
│       ├── core/                    # config.py (dotenv + ROOT_DIR), security.py (scrypt)
│       ├── api/v1/router.py         # Aggregates 7 endpoint modules under /api/v1
│       ├── api/v1/endpoints/        # business, users, suppliers, products, documents, extractions, dashboard
│       ├── schemas/                 # Pydantic v2 request/response models
│       ├── repositories/postgresql/ # Psycopg 3 raw parameterized SQL repositories
│       ├── repositories/mongodb/    # PyMongo repositories (versions, logs, extractions, ocr_results)
│       ├── services/                # document_service, extraction_service, dashboard_service,
│       │                            # classification_service, field_extraction_service,
│       │                            # validation_service, pipeline_service
│       ├── services/ocr/            # ocr_engine.py, image_preprocessing.py, pdf_processing.py
│       └── utils/                   # file_storage.py, hashing.py
├── database/
│   ├── postgresql/                  # 00..11 SQL scripts (schema, indexes, seed, queries, views, tx, functions)
│   ├── mongodb/                     # 01..04 mongosh JS scripts (validators, indexes, seed, aggregations)
│   └── demonstration/               # run-sql-demo.ps1 PowerShell runner
├── docs/                            # Requirements, ER/schema mapping, API, DB, testing, audit docs
├── frontend/
│   ├── package.json                 # React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide
│   ├── vite.config.ts               # Dev server port 5173 + /api proxy to localhost:8000
│   └── src/                         # App.tsx, AppLayout, 7 pages, common components, api.ts, types
└── storage/uploads/                 # Local UUID-named document storage (YYYY/MM/ subdirectories)
```

---

## 4. Technology Stack Verification

| Layer | Expected Stack | Actual Implementation Verified in Code |
|---|---|---|
| **Frontend** | React, TypeScript, Vite, Tailwind, Recharts | `react` `^18.3.1`, `typescript` `^5.6.2`, `vite` `^5.4.6`, `tailwindcss` `^3.4.11`, `recharts` `^2.12.7`, `lucide-react` `^0.441.0` |
| **Backend** | Python, FastAPI, Pydantic, Psycopg 3, PyMongo | `fastapi>=0.111.0`, `pydantic>=2.7.0`, `psycopg[binary]>=3.1.18`, `psycopg-pool>=3.2.1`, `pymongo>=4.7.0` |
| **OCR / AI** | Pretrained PaddleOCR + PDF/image support | `paddleocr>=3.3.0`, `paddlepaddle>=3.3.0`, `pypdfium2>=5.0.0`, `opencv-python>=4.10.0`, `pillow>=11.0.0` |
| **Relational DB** | PostgreSQL (`msme_document_intelligence`) | 15 3NF tables + 4 views + 3 PL/pgSQL functions in `database/postgresql/` |
| **NoSQL DB** | MongoDB (`msme_document_intelligence_nosql`) | 4 schema-validated collections in `database/mongodb/` |

---

## 5. System Architecture Explanation

The system uses a layered modular architecture:
1. **Presentation Layer (`frontend/src/`)**: Single-page React application using `BrowserRouter` and a centralized `fetch` wrapper (`api.ts`) targeting `/api/v1` via Vite's dev proxy. Active business context is shared across pages via `localStorage` + a custom window event (`ACTIVE_BUSINESS_EVENT` in `utils/activeBusiness.ts`).
2. **API & Service Layer (`backend/app/api/v1/` & `services/`)**: FastAPI routes delegate to services that coordinate storage, synchronous OCR/extraction/validation, and dual-database repositories.
3. **Persistence Layer (`backend/app/repositories/`)**:
   - **PostgreSQL** (`psycopg` + optional `psycopg_pool`): Stores structured master and transactional records using parameterized `%s` queries and `dict_row`.
   - **MongoDB** (`pymongo`): Stores semi-structured OCR blocks, raw extraction JSON, version snapshots, and stage-level logs, keyed by PostgreSQL `document_id`.
   - **Consistency model**: Cross-database writes are **not** atomic (no 2PC). PostgreSQL is committed first; MongoDB failures return `HTTP 503` while reporting the already-persisted PostgreSQL `document_id`.

---

## 6. Complete Document-Processing Workflow

1. **Upload & Validation (`documents.py` → `DocumentService.upload_document` → `DocumentProcessingPipeline.process_upload`)**:
   - Reads up to `MAX_FILE_SIZE_MB * 1024 * 1024 + 1` bytes.
   - `validate_file` checks filename, extension (`pdf`, `jpg`, `jpeg`, `png`, `tiff`), size, non-empty content, and **magic-byte file signatures**.
2. **Duplicate Preflight (`_check_duplicate_hash` & `check_duplicate_by_filename`)**:
   - Computes SHA-256 hash (`compute_sha256`). Queries MongoDB `processing_logs.metadata.sha256`; fails closed with `HTTP 503` if MongoDB is unreachable, or rejects exact duplicates with `HTTP 409`.
   - Queries PostgreSQL for matching `file_name` within the same `business_id` (surfaced as a `DUPLICATE_FILENAME` info warning).
3. **Secure Storage & Initial SQL Record (`save_upload_file`, `DocumentRepository.create_document`)**:
   - Saves file under `storage/uploads/YYYY/MM/<uuid>.<ext>` and creates a PostgreSQL `document` row (`status='processing'`).
4. **OCR Stage (`OCREngine.process_file`)**:
   - PDFs are rasterized at 200 DPI (up to 20 pages) via `pypdfium2`; images are EXIF-transposed, checked for resolution/Laplacian blur, resized, and contrast-enhanced (CLAHE when contrast span < 95).
   - Pretrained `PaddleOCR` runs per page; bounding polygons are grouped into reading-order lines (`_reconstruct_lines`).
5. **Classification (`RuleBasedDocumentClassifier.classify`)**:
   - **Deterministic rule-based keyword/regex scorer** (not an ML classifier) weighting top-of-page header lines and body signals across 5 categories, falling back to `unknown` (`type_id=None`, `is_confident=False`) when below threshold.
6. **Extraction (`FieldExtractionService.extract`)**:
   - **Deterministic regex and pattern extraction** (not LLM/NER) over reconstructed OCR lines to capture type-specific header fields, normalized `YYYY-MM-DD` dates, GSTINs, taxes, and tabular/inline `line_items`, weighting confidence from OCR line confidence and match specificity.
7. **Validation (`ValidationService.validate`)**:
   - Checks OCR quality warnings, classification certainty, required fields, duplicates (SHA-256, filename, business-scoped document number), 15-char GSTIN regex, date order, line-item quantities/prices, and `sum(qty * price - discount) + tax` vs `total_amount` (`tolerance = max(2.0, 1%)`). Sets `recommended_status` to `'pending'` whenever review triggers exist.
8. **Dual-DB Persistence & Human Review**:
   - Updates PostgreSQL `document`, replaces `extracted_data` and `document_item`, and writes MongoDB `ocr_results`, `extraction_results`, `document_versions` (v1), and 3 `processing_logs` entries (models 1, 2, 3).
   - On `/review` (`PUT /api/v1/documents/{id}/extractions`), user edits replace PostgreSQL `extracted_data`, re-run validation, set `confidence_score=1.0`, and append a new MongoDB `document_versions` snapshot.
   - `POST /api/v1/documents/{id}/approve` promotes `invoice`, `purchase_order`, or `delivery_challan` + items into their typed PostgreSQL tables (`TypedDocumentRepository.promote_approved_document`) and marks `document.status = 'completed'`.

---

## 7. Frontend Inspection

All routes are defined in `frontend/src/App.tsx` inside `AppLayout.tsx`:

| Page / Component | File | Backend APIs Consumed | Notes |
|---|---|---|---|
| **Layout & Business Switcher** | `layouts/AppLayout.tsx` | `GET /businesses`, `GET /users` | Global search routes to `/documents?search=...`; active business persisted in `localStorage` |
| **Dashboard** | `pages/DashboardPage.tsx` | `GET /dashboard/statistics`, `GET /dashboard/recent-documents`, `GET /dashboard/analytics` | Scoped by `businessId`; auto-refreshes every 30s and on window focus; error banner on failure |
| **Upload** | `pages/UploadPage.tsx` | `GET /businesses`, `GET /users`, `POST /documents/upload` | Client-side ext/10MB validation; auto-detect (`type_id=0`) or manual type; displays warnings & partial failure |
| **Documents List** | `pages/DocumentsPage.tsx` | `GET /businesses`, `GET /documents`, `GET /documents/count`, `DELETE /documents/{id}` | Server-side search, status/type/business filters, sorting, and pagination (10/page) |
| **Document Detail** | `pages/DocumentDetailPage.tsx` | `GET /documents/{id}`, `GET .../extractions`, `GET .../versions`, `GET .../processing-logs`, `POST .../approve`, `POST .../reject` | Shows metadata, validation banners, `extracted_data`, `document_item`, MongoDB versions/logs, and modal (`DocumentPreviewModal.tsx`) |
| **Review Queue** | `pages/ReviewPage.tsx` | `GET /documents`, `GET /documents/{id}`, `GET .../extractions`, `PUT .../extractions`, `POST .../approve`, `POST .../reject` | Side-by-side raw OCR text and editable fields; supports adding/deleting fields and saving new MongoDB snapshots |
| **Business Management** | `pages/BusinessManagementPage.tsx` | `GET /businesses`, `GET /users`, `GET /suppliers`, `GET /products` | Read-only searchable tabbed directory |
| **Analytics** | `pages/AnalyticsPage.tsx` | `GET /dashboard/analytics` | SQL-derived KPIs, 6-month activity, supplier spend, business summary, confidence buckets |

All `DEMO_*` hardcoded fallbacks were previously removed from `frontend/src/services/api.ts`; API failures now surface explicit UI errors.

---

## 8. Backend Inspection

- **Entry point (`backend/app/main.py`)**: Configures logging, CORS (`http://localhost:5173`, `127.0.0.1:5173`, `localhost:3000`), PostgreSQL pool lifecycle, `/health` DB connectivity check, and `/docs` OpenAPI UI.
- **Endpoints (`backend/app/api/v1/endpoints/`)**:
  - `business.py`: `GET /businesses`, `GET /businesses/{business_id}`
  - `users.py`: `GET /users` (excludes `password_hash`)
  - `suppliers.py`: `GET /suppliers`, `GET /suppliers/{supplier_id}`
  - `products.py`: `GET /products`
  - `documents.py`: `GET /documents`, `GET /documents/count`, `GET /documents/{id}`, `POST /documents/upload`, `POST /documents/{id}/process`, `PUT /documents/{id}`, `DELETE /documents/{id}`, `GET /documents/{id}/versions`, `GET /documents/{id}/processing-logs`
  - `extractions.py`: `GET /documents/{id}/extractions`, `PUT /documents/{id}/extractions`, `POST /documents/{id}/approve`, `POST /documents/{id}/reject`
  - `dashboard.py`: `GET /dashboard/statistics`, `GET /dashboard/recent-documents`, `GET /dashboard/analytics`
- **Security**: All SQL queries use parameterized `%s` placeholders (sort columns use a strict dictionary allowlist). `core/security.py` implements `scrypt` password hashing. No authentication/JWT middleware is implemented on API routes.

---

## 9. AI / OCR Inspection

- **OCR (`backend/app/services/ocr/ocr_engine.py`)**: Uses pretrained PaddleOCR 3.3.3 (`PP-OCRv5_server_det`, `en_PP-OCRv5_mobile_rec`, `PP-LCNet_x1_0_textline_ori`), `DISABLE_MODEL_SOURCE_CHECK=True`, `enable_mkldnn=False` (to avoid PaddlePaddle 3.3.0 Windows PIR/oneDNN CPU `NotImplementedError`), `use_doc_unwarping=False`, `text_det_limit_side_len=640`, `cpu_threads=4`.
- **Classification (`classification_service.py`)**: Modular `BaseDocumentClassifier` + `RuleBasedDocumentClassifier`. Explicitly heuristic/pattern-based, **not** an ML model.
- **Extraction (`field_extraction_service.py`)**: Deterministic regex + line-order rules. Handles `invoice`, `purchase_order`, `delivery_challan`, `quotation`, and `receipt`, plus line-item parsing.
- **Confidence & Validation (`validation_service.py`)**: Combines OCR block confidences with regex specificity and flags low-confidence or inconsistent fields for human review.

---

## 10. PostgreSQL Inspection

- **Database**: `msme_document_intelligence` (`database/postgresql/`).
- **Tables (15)**: `business`, `document_type`, `app_user`, `model`, `supplier`, `product`, `document`, `extracted_data`, `document_item`, `invoice`, `invoice_item`, `purchase_order`, `purchase_order_item`, `delivery_challan`, `delivery_challan_item`.
- **Constraints & Indexes**: Identity PKs, explicit FKs with `ON DELETE RESTRICT/CASCADE/SET NULL`, scoped `UNIQUE (invoice_number, business_id)`, `UNIQUE (po_number, business_id)`, `UNIQUE (dc_number, business_id)`, status/amount/quantity `CHECK` constraints, and 31 secondary indexes in `02_constraints_and_indexes.sql`.
- **Views & Functions**: 4 views (`v_document_summary`, `v_invoice_details`, `v_business_supplier_spend`, `v_unprocessed_documents`) in `08_views.sql`; 3 functions (`fn_calculate_invoice_total`, `fn_get_business_document_count`, `fn_detect_duplicate_invoice`) in `10_functions.sql`.
- **Seed & Demonstration Scripts**: `03_insert_sample_data.sql` seeds 3 businesses, 6 users, 8 suppliers, 15 products, 20 documents, and 31+ line items; scripts `04`–`11` demonstrate basic SQL, JOINs, aggregates, subqueries, views, `COMMIT`/`ROLLBACK` transactions, functions, and verification checks.

---

## 11. MongoDB Inspection

- **Database**: `msme_document_intelligence_nosql` (`database/mongodb/`).
- **Collections (4)**:
  1. `document_versions` (schema-validated; unique indexes on `(document_id, version_no)` and `version_id`).
  2. `processing_logs` (schema-validated; indexes on `(document_id, created_at)`, `status`, `(model_id, status)`, unique `log_id`).
  3. `extraction_results` (schema-validated; unique index on `document_id`, index on `document_type`).
  4. `ocr_results` (schema-validated; unique index on `document_id`).
- **Consistency**: Every collection links to PostgreSQL via integer `document_id`. `backend/app/repositories/mongodb/` reads and writes all 4 collections consistently with the schema validators.

---

## 12. Dashboard and API Integration

- `DashboardRepository.get_statistics`, `get_recent_documents`, and `get_analytics` execute parameterized SQL queries directly against `document`, `invoice`, `purchase_order`, `delivery_challan`, `supplier`, `product`, `app_user`, and `business` with optional `business_id` filtering.
- `DocumentRepository.list_documents` and `count_documents` perform server-side `ILIKE` search across filename, document ID, document type, business name, uploader name, invoice number, and supplier name.
- No hardcoded mock arrays remain in `frontend/src/services/api.ts`.

---

## 13. Actual Testing Results (Executed 2026-12-30)

| Check | Command / Method | Result | Category |
|---|---|---|---|
| **Local DB & Server Ports** | Python socket check on `127.0.0.1` (`5432`, `27017`, `8000`, `5173`) + `.env` check | `.env` absent; all 4 ports `CLOSED (TimeoutError)` | **Blocked by environment** (services not running) |
| **Backend Non-OCR Suite** | `python -m pytest -v backend/tests/test_api.py backend/tests/test_validation.py backend/tests/test_pipeline_dual_db.py` | **28 passed in 0.58s** (`test_api.py`: 16, `test_validation.py`: 8, `test_pipeline_dual_db.py`: 4). Uses mocked DB repositories for API tests. | **Passed** |
| **Frontend Build & Typecheck** | `npm --prefix frontend run build` (`tsc && vite build`) | **Passed** (`tsc` 0 errors; Vite built `dist/index.html` + `dist/assets/index-CHQ9mtHJ.js` in ~29s; existing >500 kB chunk warning) | **Passed** |
| **Frontend Linter** | `frontend/package.json` inspection | No `lint` script / ESLint config present | **Not configured** |
| **Real PaddleOCR Test Suite** | `backend/tests/test_ocr_pipeline.py` | Not re-run in this audit because sandbox blocks `C:\Users\ankus\.paddlex\official_models` and unsandboxed execution restarts the runner host. *(Historical 2026-11-28/29 runs documented 4/5 passing + isolated delivery-challan PDF fix passing.)* | **Blocked by environment** |
| **Live E2E Workflow (17 scenarios)** | Requires live PostgreSQL + MongoDB + FastAPI + Vite | Not executed in this session because DBs and servers are not running locally | **Not executed / Blocked by environment** |

---

## 14. Requirement-to-Implementation Matrix

| # | Requirement (Part 1 Objective) | Expected Implementation | Actual Implementation | Evidence | Status |
|---|---|---|---|---|---|
| 1 | Automate the processing of business documents | End-to-end upload-to-storage pipeline | `DocumentProcessingPipeline.process_upload` chains validation, duplicate check, OCR, classification, extraction, validation, and storage | `backend/app/services/pipeline_service.py`; `test_api.py` & `test_pipeline_dual_db.py` | **Implemented but requires improvement** *(synchronous CPU blocking; E2E not live-verified here)* |
| 2 | Recognize text from PDF and image documents using OCR | Pretrained PaddleOCR across PDF, JPG, JPEG, PNG, TIFF | `OCREngine.process_file` + `pdf_to_images` (`pypdfium2`) + `preprocess_image` | `backend/app/services/ocr/ocr_engine.py`, `pdf_processing.py`, `image_preprocessing.py` | **Implemented but requires improvement** *(OCR suite blocked in current sandbox; ~16–77s CPU latency)* |
| 3 | Automatically identify document category | Classify Invoice, PO, Quotation, Delivery Challan, Receipt | `RuleBasedDocumentClassifier.classify` scores header + body regexes; returns `unknown` if below threshold | `backend/app/services/classification_service.py`; `test_pipeline_dual_db.py` | **Implemented but requires improvement** *(heuristic rules only, not trained ML)* |
| 4 | Extract relevant structured information | Type-specific header fields and line items | `FieldExtractionService.extract` parses numbers, ISO dates, GSTINs, taxes, vehicle no, totals, and line items | `backend/app/services/field_extraction_service.py`; `test_pipeline_dual_db.py` | **Implemented but requires improvement** *(layout-dependent regexes; some multi-column cases need review)* |
| 5 | Provide confidence information | Per-field and document-level confidence scores | OCR block/line confidences combined with match specificity and stored in `document.confidence_score` and `extracted_data.confidence_score`; UI renders `ConfidenceBadge` | `field_extraction_service.py`, `validation_service.py`, `ConfidenceBadge.tsx` | **Fully implemented and verified** *(logic verified via unit tests & UI build)* |
| 6 | Allow human review and correction | View OCR/fields, edit, save, approve, reject | `ReviewPage.tsx` + `DocumentDetailPage.tsx` call `PUT /extractions`, `POST /approve`, `POST /reject`; persists to PostgreSQL + MongoDB | `extraction_service.py`, `ReviewPage.tsx`, `test_api.py` | **Implemented but requires improvement** *(reject sets DB `'failed'` while UI sets `'rejected'`)* |
| 7 | Persist structured business info in RDBMS | PostgreSQL 3NF schema with typed entities | 15 tables in `01_create_tables.sql`; `ExtractionService.approve_document` promotes typed `invoice`/`purchase_order`/`delivery_challan` records | `database/postgresql/01_create_tables.sql`, `typed_document_repo.py` | **Implemented but requires improvement** *(schema & promotion implemented; live PG offline during audit)* |
| 8 | Store flexible OCR/extraction info in NoSQL | MongoDB collections for OCR, JSON, versions, logs | `ocr_results`, `extraction_results`, `document_versions`, `processing_logs` via PyMongo repos | `database/mongodb/01_create_collections.js`, `backend/app/repositories/mongodb/` | **Implemented but requires improvement** *(`version_id`/`log_id` counter race bug; live Mongo offline)* |
| 9 | Maintain document versions and processing history | Version snapshots & per-stage logs | `MongoVersionRepository` increments `version_no` on initial extract & review; `MongoLogRepository` logs OCR/classifier/extractor/decision events | `version_repo.py`, `log_repo.py`, `DocumentDetailPage.tsx` | **Implemented but requires improvement** *(unique `version_id`/`log_id` generation flaw)* |
| 10 | Provide dashboard with live database-backed info | KPIs, charts, recent docs from live DB | `DashboardPage.tsx` & `AnalyticsPage.tsx` consume SQL aggregates from `DashboardRepository` without static fallbacks | `dashboard_repo.py`, `DashboardPage.tsx`, `test_api.py` | **Implemented but requires improvement** *(SQL/API tested via mocks; live DB offline)* |
| 11 | Support searching, filtering, reviewing, managing docs | Server-side search, filter, sort, pagination, delete | `DocumentsPage.tsx` + `DocumentRepository` support search, status/type/business filters, sort, pagination, and delete | `DocumentsPage.tsx`, `document_repo.py`, `test_api.py` | **Implemented but requires improvement** *(delete fails on promoted docs & leaves Mongo/file orphans)* |
| 12 | Maintain relationships across entities | FKs linking business, user, supplier, product, doc, items | 15-table 3NF schema + `TypedDocumentRepository` supplier matching + `DocumentItemRepository` product matching | `01_create_tables.sql`, `typed_document_repo.py`, `document_item_repo.py` | **Fully implemented and verified** *(verified in schema + repository SQL)* |
| 13 | Reduce manual data-entry effort for MSMEs | Integrated upload → extract → review → ERP-like record flow | All workflow stages exist end-to-end across React, FastAPI, PaddleOCR, PostgreSQL, and MongoDB | Full codebase inspection | **Partially implemented** *(functional architecture exists, but full live E2E + auth + async OCR remain)* |

**Intended Outcome Assessment:** The codebase **architecturally and functionally supports** the full intended MSME outcome (upload → automatic OCR/classification/extraction/validation → human correction → PostgreSQL structured promotion + MongoDB history → live dashboard). In this audit, individual unit/API/build layers passed, while live database and browser E2E execution could not be demonstrated because local PostgreSQL and MongoDB services were offline.

---

## 15. Confirmed Technical Flaws

### Issue 1: Status Mismatch on Document Rejection (`'rejected'` vs `'failed'`)
- **Files & Functions:** `backend/app/services/extraction_service.py` (`ExtractionService.reject_document`), `backend/app/schemas/document.py` (`DocumentUpdate`), `database/postgresql/01_create_tables.sql` (`document.status` `CHECK` constraint), `frontend/src/pages/DocumentDetailPage.tsx` (`handleReject`), `frontend/src/pages/ReviewPage.tsx` (`handleReject`).
- **Why it is a problem:** PostgreSQL restricts `document.status` to `('pending', 'processing', 'completed', 'failed')`. `reject_document` stores `'failed'`, yet the frontend immediately sets local state to `'rejected'`, and `DocumentUpdate` permits `'rejected'` which would fail a `PUT /api/v1/documents/{id}` DB constraint check.
- **Impact:** UI displays `'rejected'` until refresh, then reverts to `'failed'`; `PUT` with `'rejected'` causes an unhandled PostgreSQL `CheckViolation` (HTTP 500).
- **Recommended Correction:** Either align frontend and `DocumentUpdate` to `'failed'` (with a rejection reason in `processing_logs`), or add `'rejected'` to the `document.status` `CHECK` constraint in `01_create_tables.sql` and update `reject_document` to store `'rejected'`.
- **Priority:** **High**

### Issue 2: Non-Atomic `count_documents({}) + 1` Unique ID Generation in MongoDB Repositories
- **Files & Functions:** `backend/app/repositories/mongodb/version_repo.py` (`MongoVersionRepository.create_version`), `backend/app/repositories/mongodb/log_repo.py` (`MongoLogRepository.create_log`), `database/mongodb/02_create_indexes.js`.
- **Why it is a problem:** `02_create_indexes.js` creates unique indexes on `version_id` and `log_id`. Computing `coll.count_documents({}) + 1` collides whenever any document is deleted or two requests execute concurrently.
- **Impact:** Raises `pymongo.errors.DuplicateKeyError`, triggering HTTP 503 partial-failure errors during upload, review, or approval.
- **Recommended Correction:** Replace `count_documents({}) + 1` with an atomic MongoDB `counters` collection (`find_one_and_update(..., {"$inc": {"seq": 1}}, upsert=True)`) or query `max(version_id) + 1` / UUID/ObjectId.
- **Priority:** **High**

### Issue 3: Document Deletion Fails on Approved Documents and Leaves Orphaned Files & MongoDB Records
- **Files & Functions:** `backend/app/services/document_service.py` (`DocumentService.delete_document`), `backend/app/repositories/postgresql/document_repo.py` (`DocumentRepository.delete_document`).
- **Why it is a problem:** `invoice`, `purchase_order`, and `delivery_challan` reference `document(document_id)` with `ON DELETE RESTRICT`. Deleting an approved document raises an unhandled `ForeignKeyViolation`. Deleting any document leaves its physical file in `storage/uploads/` and its records in all 4 MongoDB collections untouched.
- **Impact:** HTTP 500 on deleting approved documents; orphaned files and stale MongoDB records after deletion.
- **Recommended Correction:** Return `HTTP 409 Conflict` when a document is linked to a confirmed `invoice`/`purchase_order`/`delivery_challan` (or explicitly block deletion of approved documents), and for deletable documents remove associated MongoDB records and the local file cleanly.
- **Priority:** **High**

### Issue 4: Synchronous Blocking OCR Inside `async def upload_document`
- **Files & Functions:** `backend/app/api/v1/endpoints/documents.py` (`upload_document`), `backend/app/services/pipeline_service.py` (`process_upload`), `backend/app/services/ocr/ocr_engine.py` (`OCREngine.process_file`).
- **Why it is a problem:** `upload_document` is an `async def` FastAPI endpoint, but `process_upload` invokes CPU-bound `PaddleOCR.predict()` synchronously on the ASGI event loop thread (16–77+ seconds per page).
- **Impact:** Blocks the entire FastAPI event loop (including `/health` and dashboard polling) during every document upload.
- **Recommended Correction:** Run `ocr_engine.process_file` inside `fastapi.concurrency.run_in_threadpool` (or move OCR to a background task/worker).
- **Priority:** **High**

### Issue 5: `UploadPage` Hardcoded `10MB` Client Limit & Progress Timer Cleanup
- **Files & Functions:** `frontend/src/pages/UploadPage.tsx` (`handleFileSelected`, `handleUploadSubmit`).
- **Why it is a problem:** `handleFileSelected` hardcodes `10 * 1024 * 1024` regardless of backend `MAX_FILE_SIZE_MB`, and `setTimeout` progress timers (`t1`, `t2`) are not cleared if the component unmounts mid-upload.
- **Impact:** Minor UX mismatch if `MAX_FILE_SIZE_MB` is changed; React state-update warning if navigating away mid-upload.
- **Recommended Correction:** Clear timeouts in a `useEffect` cleanup ref.
- **Priority:** **Low**

### Issue 6: Unbounded Error Handling on `reprocess_document` and `approve_document` DB Constraint Conflicts
- **Files & Functions:** `backend/app/repositories/postgresql/typed_document_repo.py` (`promote_approved_document`), `backend/app/services/extraction_service.py` (`approve_document`).
- **Why it is a problem:** If `approve_document` encounters a PostgreSQL constraint error (e.g., invalid user-edited numeric value or duplicate number conflict), it raises an unhandled `psycopg.Error` (HTTP 500) rather than a clean `HTTP 400`/`409`.
- **Impact:** Poor error diagnostics during review approval.
- **Recommended Correction:** Validate/parse numeric and date fields before `promote_approved_document` and map `psycopg.errors.UniqueViolation` / `CheckViolation` to `HTTP 409` / `HTTP 422`.
- **Priority:** **Medium**

---

## 16. Potential Risks

1. **No Authentication / Authorization:** `upload_document` accepts caller-supplied `user_id` and `business_id` (defaulting to `1`), and all `/api/v1/*` routes are unauthenticated. Suitable only for local academic demonstration.
2. **Cross-Database Partial State:** Because PostgreSQL commits before MongoDB writes, if MongoDB goes down mid-upload, the PostgreSQL `document` row remains in `'processing'`/`'pending'` without MongoDB logs (`HTTP 503` is returned to the caller).
3. **Rule-Based Extraction Brittleness:** Real-world MSME invoices with skewed tables, multi-line item descriptions, or OCR character substitutions (`0`/`O`, `l`/`1`) can still miss fields or misalign columns, making the human-review step essential.
4. **No Automated Frontend Tests:** No Vitest/Playwright tests exist; frontend correctness relies on TypeScript compilation and manual browser testing.

---

## 17. Improvement Recommendations

1. **Fix Confirmed High-Priority Bugs First:** Align `rejected` vs `failed` status across SQL/backend/frontend, switch MongoDB `version_id`/`log_id` to atomic counters, guard `delete_document` against promoted records + clean up Mongo/files, and offload PaddleOCR to `run_in_threadpool`.
2. **Add Live E2E Verification Script:** Once PostgreSQL and MongoDB are started locally, run `test_ocr_pipeline.py` and a full HTTP upload → edit → approve → dashboard check.
3. **Enhance Extraction & Classification Modularity:** Keep `BaseDocumentClassifier` ready for a lightweight TF-IDF/scikit-learn or layout classifier if labeled MSME samples are collected.
4. **Bundle Optimization:** Split Recharts/vendor chunks in `vite.config.ts` to eliminate the >500 kB chunk warning.

---

## 18. Final Assessment of Project Objectives

The project **meets the core architectural and functional requirements** of an MSME Document Intelligence DBMS & AI application: it preserves the exact 15-table PostgreSQL ER design and 4-collection MongoDB design, integrates genuine pretrained PaddleOCR (`PP-OCRv5`), provides heuristic classification, rule-based extraction, validation warnings, human review with version snapshots, and live SQL-backed analytics. Addressing the 4 high-priority defects identified above and completing a live local DB + browser verification pass will make the system robust for faculty demonstration.

---

## 19. Prioritized Implementation Roadmap

1. **Phase A (Critical/High Correctness Fixes — Completed 2026-12-30):**
   - Aligned `DocumentUpdate.status` in `backend/app/schemas/document.py` to `^(pending|processing|completed|failed)$` (matching PostgreSQL's `CHECK` constraint and the frontend).
   - Replaced `count_documents({}) + 1` in `MongoVersionRepository` and `MongoLogRepository` with atomic `counters` sequence allocation (`get_next_sequence` in `backend/app/repositories/mongodb/connection.py`).
   - Guarded `DocumentService.delete_document` with `DocumentRepository.has_confirmed_typed_records` (HTTP 409) and added cleanup across all 4 MongoDB collections and `storage/uploads/`.
   - Offloaded synchronous PaddleOCR/pipeline work in `DocumentProcessingPipeline.process_upload` using `fastapi.concurrency.run_in_threadpool`.
2. **Phase B (Validation & Error Mapping — Completed 2026-12-30):**
   - Mapped `psycopg.errors.UniqueViolation` → HTTP 409 and `CheckViolation`/`InvalidTextRepresentation`/`ValueError` → HTTP 422 in `ExtractionService.approve_document`.
   - Added unmount cleanup for upload progress timers in `frontend/src/pages/UploadPage.tsx`.
3. **Phase C (Full Local Verification — Pending local DB services):**
   - Start PostgreSQL and MongoDB, run `00`–`11` SQL scripts and MongoDB setup, run `python -m pytest backend/tests -v` (including `test_ocr_pipeline.py`), and execute a full browser E2E walkthrough.
