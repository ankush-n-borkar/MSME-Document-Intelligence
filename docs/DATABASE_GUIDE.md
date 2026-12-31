# Database Guide

## Existing approved mapping

| ER entity/data | Actual storage |
|---|---|
| Business, User | PostgreSQL business, app_user |
| DocumentType, Document | PostgreSQL document_type, document |
| ExtractedField, Model | PostgreSQL extracted_data, model |
| Supplier, Product, DocumentItem | PostgreSQL supplier, product, document_item |
| Invoice / items | PostgreSQL invoice, invoice_item |
| PurchaseOrder / items | PostgreSQL purchase_order, purchase_order_item |
| DeliveryChallan / items | PostgreSQL delivery_challan, delivery_challan_item |
| DocumentVersion | MongoDB document_versions |
| OCR, extraction JSON, ProcessingLog | MongoDB ocr_results, extraction_results, processing_logs |

The names above are used by the SQL/code; SCHEMA_MAPPING.md records ER-facing aliases. Mongo references are integer IDs and cannot enforce SQL foreign keys.

The approved ER mapping was retained. Verification on 2026-11-29 used a clean isolated PostgreSQL 17 cluster and the local MongoDB service. It passed table/constraint/sequence checks, all SQL demonstration scripts, Mongo validators/indexes, seed ID consistency, and the listed app persistence checks. The SQL aggregate queries were corrected to avoid one-to-many join fan-out, and explicit sample IDs now advance identity sequences.

## PostgreSQL setup (PowerShell from repository root)

Copy .env.example to .env. After creating the database and role, set a role password interactively:

    psql -U postgres -f database/postgresql/00_create_database.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/01_create_tables.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/02_constraints_and_indexes.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/03_insert_sample_data.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/08_views.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/10_functions.sql

After the first command, run psql -U postgres -d postgres, enter \password msme_app at the psql prompt, and exit with \q. Put that same password in .env. The schema grants msme_app access to tables and sequences. Do not repeat database creation or sample inserts on a populated database.

## MongoDB setup

With MongoDB running:

    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/01_create_collections.js
    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/02_create_indexes.js
    mongosh "mongodb://localhost:27017/msme_document_intelligence_nosql" database/mongodb/03_insert_sample_data.js

Mongo seed documents refer to PostgreSQL IDs in the supplied SQL seed; keep the datasets aligned.

If MongoDB is installed without `mongosh`, the project includes a PyMongo fallback that creates missing collections with validators, creates indexes, verifies PostgreSQL references, seeds empty collections, and refuses to duplicate non-empty data:

    python backend/scripts/mongo_smoke.py

## Query demonstration commands

    psql -U postgres -d msme_document_intelligence -f database/postgresql/04_basic_queries.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/05_join_queries.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/06_aggregate_queries.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/07_subqueries.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/08_views.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/09_transactions.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/10_functions.sql
    psql -U postgres -d msme_document_intelligence -f database/postgresql/11_verification_queries.sql

The canonical demonstration scripts 04–11 completed successfully on the isolated PostgreSQL 17 verification database. Do not run the SQL sample inserts repeatedly against an already populated database. See database/demonstration/README.md for the runner.
