# Faculty Demonstration Guide

Run commands from the repository root in PowerShell. Start PostgreSQL and MongoDB first. Copy .env.example to .env. The clean database initialization and live upload/review flow were verified on 2026-11-29. Keep the database empty before running seed inserts; the sample SQL uses fixed demonstration IDs.

## Initialize databases

    Copy-Item .env.example .env
    psql -U postgres -f database/postgresql/00_create_database.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/01_create_tables.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/02_constraints_and_indexes.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/03_insert_sample_data.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/08_views.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/10_functions.sql
    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/01_create_collections.js
    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/02_create_indexes.js
    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/03_insert_sample_data.js

If MongoDB Server is installed without `mongosh`, use the checked PyMongo initializer (requires the project Python dependencies and `.env`):

    python backend/scripts/mongo_smoke.py

It creates missing collections with validators and indexes, verifies seed references against PostgreSQL, and refuses to duplicate data in non-empty collections.

00_create_database.sql creates the database and msme_app role without a fixed password. Connect using psql -U postgres -d postgres, run \password msme_app at the psql prompt, then exit with \q. Put the same password in .env. Do not repeat sample inserts on an already populated database.

## Show and query databases

In pgAdmin, expand msme_document_intelligence > Schemas > public > Tables. Run SQL files 04 through 11 in the Query Tool, or use:

    .\database\demonstration\run-sql-demo.ps1

This runner invokes canonical files without duplicating schema. In MongoDB Compass connect to mongodb://localhost:27017, open msme_document_intelligence_nosql, and inspect document_versions, ocr_results, extraction_results, and processing_logs. Query examples are in database/mongodb/04_queries.js.

## Start the application

Start backend and frontend in separate PowerShell windows:

    Set-Location C:\Users\ankus\OneDrive\Desktop\MSME-Document-Intelligence
    Start-Service postgresql-x64-17
    Start-Service MongoDB
    Copy-Item .env.example .env
    notepad .env
    # Set POSTGRES_PASSWORD to the password assigned to msme_app before continuing.

    python -m venv backend/.venv
    backend/.venv/Scripts/Activate.ps1
    python -m pip install -r backend/requirements.txt
    python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

    npm --prefix frontend install
    npm --prefix frontend run dev

Open http://localhost:5173; API docs are at http://localhost:8000/docs. Check /health for both connected database statuses.

## Reproduce OCR smoke checks

Run the focused checks before the full backend suite. This processes one invoice image, one invoice PDF, and a generated two-page invoice/challan PDF. On the verification CPU, observed times were about 55, 73, and 172 seconds respectively; cached model weights avoid a first-run download.

    python backend/scripts/ocr_smoke.py

## Demonstrate upload and review

Upload a sample invoice from backend/tests/sample_docs/. Processing (OCR and extraction) is synchronous. Inspect OCR text, classification, fields, confidence, and warnings. Open Review, correct a field, save, then approve or reject. The detail page displays version and processing history.

Confirm saved records:

    psql -U postgres -d msme_document_intelligence -c "SELECT document_id, file_name, status FROM document ORDER BY document_id DESC LIMIT 5;"
    psql -U postgres -d msme_document_intelligence -c "SELECT document_id, field_name, field_value FROM extracted_data ORDER BY field_id DESC LIMIT 20;"
    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" --eval "db.ocr_results.find().sort({created_at:-1}).limit(3).forEach(printjson)"

For the complete faculty SQL sequence, run the canonical demonstration runner (it stops on the first SQL error):

    .\database\demonstration\run-sql-demo.ps1

The runner executes SQL files 04–11; schema/seed initialization remains the commands above. To verify the actual E2E demo invoice (document ID 21 in the test database):

    psql -U msme_app -d msme_document_intelligence -c "SELECT document_id, file_name, status FROM document WHERE document_id = 21;"
    psql -U msme_app -d msme_document_intelligence -c "SELECT field_name, field_value FROM extracted_data WHERE document_id = 21 ORDER BY field_id;"
    psql -U msme_app -d msme_document_intelligence -c "SELECT invoice_id, invoice_number, total_amount FROM invoice WHERE document_id = 21;"
    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" --eval "db.document_versions.find({document_id:21}).sort({version_no:1}).forEach(printjson); db.processing_logs.find({document_id:21}).sort({created_at:1}).forEach(printjson)"

The demo invoice was uploaded through the live API route because the in-app browser file chooser was unavailable; the frontend dashboard itself was opened and reflected updated live counts after approval.

The local demo uses seeded user ID 1 and has no sign-in flow. SQL/Mongo seed records are distinct from documents uploaded through the app.

## Verify live dashboard APIs and database records

The dashboard and Analytics page fetch these live endpoints (no mock KPI values are used):

    http://localhost:8000/api/v1/dashboard/statistics
    http://localhost:8000/api/v1/dashboard/analytics
    http://localhost:8000/api/v1/dashboard/recent-documents
    http://localhost:8000/api/v1/documents?search=invoice&limit=10&offset=0
    http://localhost:8000/api/v1/documents/count?search=invoice
    http://localhost:8000/api/v1/users

The dashboard refreshes when the selected business changes, when the tab regains focus, and every 30 seconds. The document search box, type/status/business filters, sort, and page count are backed by PostgreSQL queries. MongoDB-dependent review operations return an error if persistence fails; PostgreSQL may already contain the correction/status in that partial-failure case, so inspect both stores before retrying.

An exact file hash already present in processing history returns HTTP 409 before a second document is created. If MongoDB is offline at upload preflight, upload returns HTTP 503 before storage; if MongoDB fails after PostgreSQL processing has begun, the error includes the PostgreSQL document ID for recovery. Filename-only matches are flagged for review because different files can share a filename.

For a newly uploaded ID, run these PostgreSQL checks (replace `42` with the returned document ID):

    psql -U msme_app -d msme_document_intelligence -c "SELECT document_id, file_name, type_id, status, confidence_score FROM document WHERE document_id = 42;"
    psql -U msme_app -d msme_document_intelligence -c "SELECT field_name, field_value, confidence_score FROM extracted_data WHERE document_id = 42 ORDER BY field_id;"
    psql -U msme_app -d msme_document_intelligence -c "SELECT invoice_id, invoice_number, total_amount, supplier_id, business_id FROM invoice WHERE document_id = 42;"
    psql -U msme_app -d msme_document_intelligence -c "SELECT ii.invoice_item_id, ii.product_id, ii.quantity, ii.unit_price FROM invoice_item ii JOIN invoice i USING (invoice_id) WHERE i.document_id = 42;"

Verify corresponding MongoDB records:

    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" --eval "db.ocr_results.findOne({document_id:42}); db.extraction_results.findOne({document_id:42}); db.document_versions.find({document_id:42}).sort({version_no:1}).toArray(); db.processing_logs.find({document_id:42}).sort({created_at:1}).toArray()"

To cross-check dashboard summary values against the relational source, compare its API response with:

    psql -U msme_app -d msme_document_intelligence -c "SELECT COUNT(*) AS total_documents, COUNT(*) FILTER (WHERE type_id=1) AS classified_invoices FROM document;"
    psql -U msme_app -d msme_document_intelligence -c "SELECT COUNT(*) AS structured_invoices, COALESCE(SUM(total_amount),0) AS invoice_spend FROM invoice;"
    psql -U msme_app -d msme_document_intelligence -c "SELECT status, COUNT(*) FROM document GROUP BY status ORDER BY status;"

The canonical SQL demonstration sequence (schema/fixtures followed by faculty scripts) is:

    psql -U postgres -f database/postgresql/00_create_database.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/01_create_tables.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/02_constraints_and_indexes.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/03_insert_sample_data.sql
    .\database\demonstration\run-sql-demo.ps1

For the Mongo fallback where `mongosh` is unavailable, run `python backend/scripts/mongo_smoke.py`; it validates PostgreSQL references and refuses to duplicate non-empty seed data. The current schema does not persist a source/provenance column, so on a fresh canonical demo install the included seed SQL/Mongo records should be treated as fixture data and newly uploaded files as app records. Existing arbitrary databases cannot be provenance-labelled reliably.
