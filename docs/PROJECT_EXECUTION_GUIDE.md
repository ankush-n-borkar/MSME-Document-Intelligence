# Project Execution Guide (Windows PowerShell)

Concise operational guide for running, verifying, and demonstrating **DocuMind — AI-Powered Document Intelligence for MSMEs** on Windows.

---

## 1. Prerequisites & Environment Configuration

From the repository root:

```powershell
Copy-Item .env.example .env
```

Edit `.env` to set your local PostgreSQL (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB=msme_document_intelligence`), MongoDB (`MONGO_URI=mongodb://localhost:27017`, `MONGO_DB=msme_document_intelligence_nosql`), and `UPLOAD_DIR=storage/uploads`.

---

## 2. Start PostgreSQL & Initialize Schema

Check/start the PostgreSQL Windows service (adjust service name to your installed version, e.g. `postgresql-x64-17` or `postgresql-x64-16`):

```powershell
Get-Service *postgres*
Start-Service postgresql-x64-17
```

Create the database, tables, constraints/indexes, and sample data:

```powershell
psql -U postgres -f database/postgresql/00_create_database.sql
psql -U postgres -d msme_document_intelligence -f database/postgresql/01_create_tables.sql
psql -U postgres -d msme_document_intelligence -f database/postgresql/02_constraints_and_indexes.sql
psql -U postgres -d msme_document_intelligence -f database/postgresql/03_insert_sample_data.sql
```

Verify PostgreSQL connection and table counts:

```powershell
psql -U postgres -d msme_document_intelligence -f database/postgresql/11_verification_queries.sql
```

*(Optional: Run all faculty query scripts `04`–`11` via `.\database\demonstration\run-sql-demo.ps1`.)*

---

## 3. Start MongoDB & Initialize Collections

Check/start the MongoDB Windows service:

```powershell
Get-Service *mongo*
Start-Service MongoDB
```

Initialize collections, indexes, and sample records (using `mongosh` if installed, or the PyMongo fallback script):

```powershell
mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/01_create_collections.js
mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/02_create_indexes.js
mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/03_insert_sample_data.js
```

If `mongosh` is not installed, run the repository's PyMongo initializer:

```powershell
python backend/scripts/mongo_smoke.py
```

Verify MongoDB collections and sample records:

```powershell
mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/04_queries.js
```

---

## 4. Start the FastAPI Backend

In PowerShell from the repository root:

```powershell
backend\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Verify health and database connections:

```powershell
curl.exe http://localhost:8000/health
```

Expected response shows `"postgresql": "connected"` and `"mongodb": "connected"`. Interactive Swagger UI is at `http://localhost:8000/docs`.

---

## 5. Start the React + Vite Frontend

In a second PowerShell window from the repository root:

```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

---

## 6. Upload a Document

Via **Web UI**:
1. Open `http://localhost:5173/upload`.
2. Select a business and choose `Auto-detect (AI Document Classifier)` (or a specific type).
3. Drag and drop a `.pdf`, `.png`, `.jpg`, `.jpeg`, or `.tiff` file and click **Upload & Extract Fields**.

Via **PowerShell `curl.exe`**:

```powershell
curl.exe -F "file=@backend/tests/sample_docs/sample_invoice_inline.pdf" -F "user_id=1" -F "business_id=1" http://localhost:8000/api/v1/documents/upload
```

---

## 7. Inspect Saved PostgreSQL & MongoDB Records

### PostgreSQL (`psql`)
```sql
SELECT document_id, file_name, status, confidence_score, upload_date FROM document ORDER BY document_id DESC LIMIT 5;
SELECT field_name, field_value, confidence_score FROM extracted_data WHERE document_id = 21;
SELECT * FROM document_item WHERE document_id = 21;
SELECT * FROM invoice WHERE document_id = 21;
```

### MongoDB (`mongosh`)
```javascript
use msme_document_intelligence_nosql
db.ocr_results.find({ document_id: 21 }).pretty()
db.extraction_results.find({ document_id: 21 }).pretty()
db.document_versions.find({ document_id: 21 }).sort({ version_no: -1 }).pretty()
db.processing_logs.find({ document_id: 21 }).sort({ created_at: 1 }).pretty()
```

---

## 8. Run Tests & Production Build

Run fast unit, API, and dual-DB validation tests (no OCR or live DB required):

```powershell
python -m pytest -v backend/tests/test_api.py backend/tests/test_validation.py backend/tests/test_pipeline_dual_db.py
```

Run the full backend test suite including real PaddleOCR inference:

```powershell
python -m pytest -v backend/tests
```

Run isolated PaddleOCR smoke test (PNG, single-page PDF, 2-page PDF):

```powershell
python backend/scripts/ocr_smoke.py
```

Run frontend TypeScript check and Vite production build:

```powershell
npm --prefix frontend run build
```
