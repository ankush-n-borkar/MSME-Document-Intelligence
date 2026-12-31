# Project Architecture

React/Vite calls the FastAPI REST API at /api/v1. The backend uses PostgreSQL for relational business records and reviewable fields, MongoDB for OCR/extraction/version/log artifacts, and the local filesystem for original uploads. PaddleOCR feeds rule-based classification, field extraction, and validation.

PostgreSQL is the structured source of truth. Mongo artifacts carry integer references to PostgreSQL document_id and model_id; there is no distributed transaction, so Mongo write failures are returned as partial-failure warnings.

Upload lifecycle: validate file, hash and store using a generated UUID, create SQL document, rasterize pages/run OCR, classify, extract, validate, save structured SQL and flexible Mongo records, then allow review/edit/approve/reject.

Parameterized SQL and generated upload paths are used. Settings load from environment variables or repository-root .env. Authentication and authorization are not implemented; user/business defaults are for local demonstration. Classification is heuristic and extraction uses OCR text patterns.

Canonical SQL and Mongo scripts remain under database/. The faculty runner invokes them rather than copying schema definitions.
