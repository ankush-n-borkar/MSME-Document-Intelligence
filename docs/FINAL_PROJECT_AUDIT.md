# Final Project Audit

## Scope and sources

Reviewed the existing repository, the supplied project synopsis, and the supplied ER diagram. The synopsis calls for OCR, classification, extraction, hybrid SQL/NoSQL storage, validation, duplicate detection, and a web interface. The approved mapping in `SCHEMA_MAPPING.md` is preserved: PostgreSQL holds structured entities and reviewable fields; MongoDB holds OCR output, extraction snapshots, versions, and processing logs.

The ER diagram image is consistent with the named entities. The SQL mapping uses implementation names app_user for User, extracted_data for ExtractedField, and model for Model; SCHEMA_MAPPING.md records both the actual SQL names and ER-facing names. SQL also adds business_id to typed invoice, purchase-order, and delivery-challan records for business-scoped duplicate protection, and file_path to Document for local file retrieval. These are documented implementation extensions, not replacement entities.

## Architecture and current structure

- `frontend/`: React 18, TypeScript, Vite, Tailwind, Recharts; pages for dashboard, upload, documents, detail, review, business/master-data, and analytics.
- `backend/app/`: FastAPI routes, Pydantic schemas, PostgreSQL and MongoDB repositories, OCR, classification, extraction, validation, and pipeline services.
- `database/postgresql/`: canonical schema, indexes/constraints, sample records, query demonstrations, views, transaction examples, functions, and verification queries.
- `database/mongodb/`: collection validators, indexes, sample documents, and query/aggregation demonstrations.
- `backend/tests/`: validation/security utility tests, API and dual-database tests, and real PaddleOCR document tests with sample files.
- `storage/uploads/`: local upload location; the committed placeholder is retained.

The provided workspace has no `.git` directory, so Git status and repository history could not be inspected. No cleanup or reset was performed.

## Findings by feature

| Area | Status | Evidence / remaining work |
|---|---|---|
| Requirements and ER mapping | Implemented and verified | Synopsis and image reviewed; mapping and SQL table names cross-checked. |
| PostgreSQL schema and demo SQL | Verified on clean isolated PostgreSQL 17 | Schema, constraints/indexes, sample inserts, verification queries, and faculty query scripts 04–11 passed. Financial summary and invoice aggregation fan-out errors were corrected. Explicit seed IDs now advance identity sequences. |
| MongoDB schema and demo queries | Verified on local MongoDB | Connectivity, collection validators/indexes, inserts, ID consistency with PostgreSQL, lookups, version/extraction/OCR/log writes, and aggregation passed. Used PyMongo because `mongosh` was not installed. |
| FastAPI API | Verified against both live stores | Health, dashboard, upload, extraction edit, approval, and post-approval data reads passed in the local E2E workflow. |
| Upload and local storage | Verified | Sample invoice stored at a UUID path, with metadata, OCR data, structured fields, and line items persisted. The browser file chooser was unavailable, so the same API route used by the frontend submitted the sample. |
| OCR | Verified for image, PDF, and multipage PDF; full suite partial | Real cached PaddleOCR models initialized and returned text for all isolated smoke documents. CPU inference took about 55 seconds for one image, 73 seconds for one PDF, and 172 seconds for two pages in the observed run. The full suite remains incomplete because a synthetic-image pipeline test did not finish during the allotted run. |
| Classification and extraction | Verified; one extraction bug fixed | Live invoice upload was classified and extracted. A real delivery challan test exposed a missing identifier fallback when OCR label handling failed; the guarded `DC-…-year-sequence` fallback now passes the actual PDF test. Classifier remains heuristic, not a trained business-document model. |
| Validation and duplicates | Verified in 23 automated non-OCR tests and live E2E | Required-field, date, GSTIN, amount/line-item, confidence, and upload signature cases passed; filename/hash duplicate paths remain best effort. |
| Human review | Verified in live E2E | Corrected field persisted, review snapshot created, approval status saved, typed invoice record promoted, and approval logged in MongoDB. |
| Frontend | Implemented; production build verified | TypeScript and Vite production build passed. The API client now reports backend and HTTP errors rather than substituting seed records or simulating writes. |
| User and master-data management | Read-only directory is live; editing is partial | Business, supplier, product, and user listings are API-backed. Full create/update/delete workflows for master records are not implemented. |
| Authentication / authorization | Not implemented | Upload accepts caller-provided user/business IDs and defaults to ID 1; there is no login, session, or authorization layer. |
| Automated tests | Partially verified | 28 focused API/validation/non-OCR tests passed in the 2026-11-30 pass; isolated delivery-challan PDF OCR passed in the prior pass. Full real-OCR suite was not rerun. Frontend production build passed. |
| Documentation and launch configuration | Corrected / completed | README startup paths and environment values are aligned with existing scripts; project, database, API, testing, and faculty guides added. |

## Errors corrected in this handover

1. `.env.example` named a database, role, and Mongo database that did not match the setup scripts. It now uses `msme_document_intelligence`, `msme_app`, and `msme_document_intelligence_nosql`.
2. Application configuration did not load the repository's `.env` file. It now loads it before reading settings.
3. Relative `UPLOAD_DIR` values were interpreted relative to whichever directory launched Uvicorn. They now resolve against the repository root.
4. README setup instructions referred to absent schema/seed/setup files and a nonexistent `main:app` import. They now describe the files and module path that exist.
5. The PostgreSQL bootstrap embedded a fixed demo password. It now creates the application role without a stored password; setup guides use psql's interactive password command.
6. The frontend silently substituted seeded records and simulated offline edits. The API client now reports connection and HTTP errors.
7. Upload reads are capped at the configured size plus one byte; file signatures are checked, OCR inference exceptions are normalized as explicit failures, and password hashes use scrypt.
8. `06_aggregate_queries.sql` and `11_verification_queries.sql` joined multiple one-to-many tables before summing, inflating invoice and purchase totals. The sums now use pre-aggregated CTEs/subqueries.
9. Seed inserts used explicit identity values without advancing PostgreSQL sequences. `03_insert_sample_data.sql` now sets sequences to the inserted maxima.
10. Delivery-challan number extraction depended on OCR preserving the label exactly. A scoped `DC-<supplier>-<year>-<sequence>` fallback now recovers the identifier for already-classified challans.

## Stabilization verification (2026-11-29)

- PostgreSQL 17 was started and an isolated clean cluster was initialized to avoid altering an existing local data directory. All canonical schema, constraints/indexes, sample inserts, views, functions, verification queries, and faculty scripts 04–11 completed successfully. Sample explicit IDs now advance identity sequences correctly.
- MongoDB service connectivity passed. Validators, documented indexes, and demo records were initialized in the project Mongo database using the new PyMongo fallback because `mongosh` was not installed. All Mongo document IDs were checked against PostgreSQL records. Lookup and aggregation checks passed.
- A real PaddleOCR smoke test passed for a PNG, a PDF, and a two-page PDF. Cached PaddleOCR models loaded. CPU inference took about 55 seconds for one image, 73 seconds for a PDF, and 172 seconds for two pages. The prior stall was slow CPU inference, not a missing model or deadlock.
- Live application health reported both databases connected. The app uploaded sample invoice as document 21, saved the file, extracted actual OCR text, classified it as an invoice, and persisted eight fields and three line items in PostgreSQL plus OCR/version/extraction data and processing logs in MongoDB. A supplier-name punctuation normalization was saved, document approved, invoice promoted as record 7, and the dashboard refreshed to 21 documents / 7 invoices.
- The frontend dashboard and upload page were opened and checked. The in-app browser did not provide a local-file chooser automation interface, so the upload was performed against the same local API endpoint consumed by the frontend; correction and approval were performed through those app routes. The browser workflow was not fully mouse-driven.
- The production build passed. The API/validation/non-OCR subset passed 23 tests. Full backend suite was interrupted after no progress for several minutes in `test_pipeline_handles_mongodb_partial_failure_explicitly`, which invokes real OCR on a generated image; the delivery-challan assertion found in an earlier run was fixed and its isolated real-PDF test passed. See `TESTING_REPORT.md` for commands and exact status.

## Environment verification and blockers

- Frontend stabilization build passed; Vite emitted the existing 500 kB chunk advisory.
- 23 API/validation/non-OCR integration tests passed. Full backend suite remains incomplete after stalling at a pipeline test that performs real OCR on a generated image. The delivery-challan extraction issue was fixed, and its isolated real-PDF test now passes.
- PostgreSQL on the default local port required credentials unavailable to the run, so verification used an isolated PostgreSQL 17 cluster on a temporary port and did not modify the installed cluster's data.
- MongoDB on localhost:27017 was available and verified. `mongosh` was absent; the equivalent initialization and queries ran through PyMongo.
- CPU OCR is functional but slow. GPU acceleration was not available/used.

## Remaining limitations

- No automated browser test suite exists; file upload through the in-app browser was not possible due to its missing file chooser bridge. Upload and subsequent workflow were verified at the live API and observed in the frontend dashboard.
- Authentication/authorization is not implemented. Upload currently accepts user/business IDs and demo defaults; do not expose this demo service beyond a trusted local classroom network.
- OCR inference is synchronous and slow on CPU. Consider async/background processing and GPU use only as a future reliability improvement; neither is needed to establish current functional correctness.
- Cross-database writes are not a distributed transaction; application-level error recording is used.

## Live dashboard integration pass (2026-11-30)

- Dashboard statistics and analytics are now backed by PostgreSQL aggregates. The API supports optional business scoping; recent records include invoice totals. The dashboard charts show database-derived monthly activity, document type/status, and review status. Analytics includes SQL-derived completion rate, spend, supplier totals, business totals, and confidence buckets.
- Document list search, filters, count, sort, and pagination now execute in PostgreSQL. Search covers filename, document ID, type, business, uploader, invoice number, and supplier. Business/user selectors and the business management user list load from the API.
- Replaced remaining fixed demo KPI fallbacks and static analytics/user rows with API data and loading, empty, and error states. UI refreshes on business selection, browser focus, and every 30 seconds.
- Corrected a false-success path: MongoDB read/write exceptions in extraction review and approval were swallowed. These actions now return HTTP 503 with the already-persisted PostgreSQL state explained; upload reports its PostgreSQL document ID when secondary MongoDB persistence fails. Review UI shows the resulting API error. This preserves PostgreSQL as source of truth without implying cross-store atomicity.
- Exact file-content duplicates already recorded in MongoDB processing logs now return HTTP 409 before storage. If MongoDB is unavailable during that duplicate check, upload stops with HTTP 503 before file/SQL creation. Filename-only repeats continue through the existing validation warning path.
- Focused verification passed 28 API, validation, and non-OCR integration tests, including duplicate protection and fail-closed behavior. Frontend TypeScript/Vite production build passed (with the existing 500 kB advisory). The real OCR suite was not rerun because it is CPU-bound and takes several minutes.
- Current local full-stack verification could not run: localhost:8000 and localhost:5173 actively refused connections, `.env` is absent, and PostgreSQL/MongoDB launch tools were not found on PATH. The previous 2026-11-29 database/OCR/API workflow remains valid historical evidence, but it is not a fresh verification of these new endpoints. A React browser upload/review/approval run is therefore outstanding.
- Provenance limitation: the supplied SQL/Mongo seed datasets are documented separately from app uploads, and fresh seeded installs allocate upload IDs after the fixture IDs. The schema has no origin column, so legacy/externally populated rows cannot be reliably tagged as fixtures versus app-processed without a documented schema extension. The approved ER design was not silently changed.
