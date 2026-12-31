# API Documentation

OpenAPI UI: http://localhost:8000/docs. JSON: http://localhost:8000/api/v1/openapi.json. Application routes use /api/v1. Data routes require PostgreSQL; Mongo history routes also need MongoDB.

| Methods and path | Purpose |
|---|---|
| GET /health | Application/database health |
| GET /api/v1/dashboard/statistics | PostgreSQL aggregates; optional business_id |
| GET /api/v1/dashboard/analytics | SQL aggregates for monthly activity, invoice spend, suppliers, businesses, confidence |
| GET /api/v1/dashboard/recent-documents | Recent documents; optional business_id |
| GET /api/v1/documents | PostgreSQL search/filter/sort/page; status, type_id, type_name, business_id, search, sort_by, sort_order, limit, offset |
| GET /api/v1/documents/count | Count matching document filters |
| POST /api/v1/documents/upload | Multipart upload and synchronous processing |
| GET/PUT/DELETE /api/v1/documents/{id} | Read/update metadata/delete |
| POST /api/v1/documents/{id}/process | Re-run processing |
| GET/PUT /api/v1/documents/{id}/extractions | Read/correct fields |
| POST /api/v1/documents/{id}/approve or reject | Human decision |
| GET /api/v1/documents/{id}/versions | MongoDB version history |
| GET /api/v1/documents/{id}/processing-logs | MongoDB processing events |
| GET /api/v1/businesses[/{id}] | Business reads |
| GET /api/v1/suppliers[/{id}] | Supplier reads |
| GET /api/v1/products | Product list |
| GET /api/v1/users | User directory (password hashes excluded) |

Uploads accept PDF, PNG, JPG/JPEG, and TIFF within the configured size limit. OCR and extraction run synchronously. An exact hash already recorded in MongoDB processing history returns HTTP 409 before storage. MongoDB unavailable during duplicate preflight returns HTTP 503 before storage. MongoDB persistence failure after PostgreSQL writes returns HTTP 503 with the document ID and partial-persistence details; cross-database writes are not atomic.

PowerShell example:

    curl.exe -F "file=@backend/tests/sample_docs/sample_invoice_inline.pdf" -F "user_id=1" -F "business_id=1" http://localhost:8000/api/v1/documents/upload

The user ID must exist in app_user. There is no authentication; defaults are local demonstration values.
