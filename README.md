# AI-Powered Document Intelligence for MSMEs

A hybrid database application for uploading invoices, purchase orders, quotations, receipts, and delivery challans; running OCR and field extraction; validating results; and reviewing structured records.

## Features

- PDF and image upload with generated storage names and configurable size limits.
- Pretrained PaddleOCR for image and multi-page PDF processing.
- Heuristic document classification and OCR-derived field and line-item extraction.
- Validation warnings for missing/inconsistent data and possible duplicates.
- Human field correction, approval, rejection, document history, and processing logs.
- PostgreSQL for business records and reviewable fields; MongoDB for flexible OCR/AI data.
- React dashboard, document list/detail, upload, review, business/master-data, and analytics views.
- PostgreSQL schema/query scripts and Mongo collection/query demonstrations.

## Architecture

The React/Vite frontend calls the FastAPI backend through a local development proxy. FastAPI coordinates PaddleOCR, local file storage, PostgreSQL, and MongoDB. PostgreSQL holds structured entities; MongoDB holds OCR pages, extraction JSON, versions, and processing logs. Cross-database consistency is coordinated by the application and is not a distributed transaction.

Classification is heuristic and extraction is rule-based over OCR text, so uncertain results require human review. Authentication and authorization are not implemented; this repository is configured for a local academic demonstration.

## Stack

- Frontend: React 18, TypeScript, Vite, Tailwind CSS, Recharts.
- Backend: Python, FastAPI, Pydantic, Psycopg 3, PyMongo.
- Databases: PostgreSQL and MongoDB.
- OCR: PaddleOCR pretrained models, image preprocessing, pypdfium2 PDF rasterization.
- Files: local filesystem.

## Folder map

    backend/app/             FastAPI routes, schemas, repositories, and processing services
    backend/tests/           Pytest tests and OCR sample documents
    frontend/src/            React pages, components, API client, and types
    database/postgresql/     Canonical schema, seed data, and SQL demonstrations
    database/mongodb/        Mongo setup, indexes, examples, and queries
    database/demonstration/  Runner for the canonical SQL demonstration files
    docs/                    Requirements, mappings, audit, setup, and demo guides
    storage/uploads/         Local original document files

## Prerequisites

- Python 3.11 or later.
- Node.js 18 or later.
- PostgreSQL 15 or later and psql.
- MongoDB 7 or later and mongosh.
- PaddleOCR models are downloaded/available locally on first inference; allow model setup time and network access as needed.

## Configure databases

From PowerShell at the repository root, copy the example and edit credentials:

    Copy-Item .env.example .env

Set the msme_app password interactively with psql as described in docs/DATABASE_GUIDE.md, then put that same value in .env. Initialize a fresh demonstration database and Mongo collections using the full commands in docs/DATABASE_GUIDE.md. The setup creates the msme_document_intelligence database and msme_app role; sample records are for demonstration and should not be inserted repeatedly.

## Start the backend

From the repository root, create the environment and install dependencies:

    python -m venv backend/.venv
    backend/.venv/Scripts/Activate.ps1
    python -m pip install -r backend/requirements.txt
    python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

The API is at http://localhost:8000, OpenAPI at http://localhost:8000/docs, and health status at http://localhost:8000/health.

## Start the frontend

In a second PowerShell window from the repository root:

    npm --prefix frontend install
    npm --prefix frontend run dev

Open http://localhost:5173. Vite proxies /api requests to the backend on port 8000.

## Use the application

1. Open Upload and choose a PDF, PNG, JPG/JPEG, or TIFF file.
2. Wait for synchronous OCR, classification, extraction, and validation.
3. Inspect the result and warnings on the document detail or review screen.
4. Correct extracted fields, save, then approve or reject.
5. Inspect PostgreSQL records and Mongo processing artifacts.

See docs/FACULTY_DEMONSTRATION_GUIDE.md for the full demonstration walkthrough and exact database commands.

## Testing

    python -m pytest backend/tests -q
    npm --prefix frontend run build

The OCR tests perform real inference and can take several minutes when models are not cached. See docs/TESTING_REPORT.md for the verification actually completed during handover and known gaps.

## Documentation

- docs/FINAL_PROJECT_AUDIT.md — inspected implementation, findings, and remaining verification.
- docs/PROJECT_ARCHITECTURE.md — data flow and runtime responsibilities.
- docs/DATABASE_GUIDE.md — schema mapping and database setup/query commands.
- docs/API_DOCUMENTATION.md — route reference; detailed interactive docs served by FastAPI.
- docs/TESTING_REPORT.md — verified results and limitations.
- docs/FACULTY_DEMONSTRATION_GUIDE.md — classroom setup and walkthrough.
- docs/SCHEMA_MAPPING.md and docs/ER_DIAGRAM.md — approved ER mapping and design notes.

## Known limitations

- No authentication or authorization; local demonstration IDs are used.
- Classification is heuristic, not a trained domain classifier.
- Extraction depends on OCR quality and supported text patterns.
- PostgreSQL and MongoDB do not share a cross-database transaction.
- The API requires the backend for document and dashboard data; it reports connection errors rather than showing invented fallback records.
- Live PostgreSQL/MongoDB integration and the full real-OCR test run were not verified in the handover environment.
