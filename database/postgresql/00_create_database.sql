-- ============================================================
-- 00_create_database.sql
-- Creates the database and application role.
-- Run as a PostgreSQL superuser (postgres).
-- ============================================================

-- ── Run these in psql as superuser ──────────────────────────
-- psql -U postgres -f 00_create_database.sql
--
-- Or paste each statement manually in pgAdmin Query Tool
-- connected to the 'postgres' maintenance database.
-- ============================================================

-- Create the application database
CREATE DATABASE msme_document_intelligence
    ENCODING    'UTF8'
    TEMPLATE    template0;

COMMENT ON DATABASE msme_document_intelligence
    IS 'AI-Powered Document Intelligence for MSMEs — DBMS project, RV College of Engineering';

-- Create a dedicated application role (non-superuser)
-- Set a password interactively with psql; do not store it in this script.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'msme_app') THEN
        CREATE ROLE msme_app WITH LOGIN;
    END IF;
END
$$;

-- After running this file, connect with psql -U postgres -d postgres and run:
--   \password msme_app

-- Grant privileges to the application role
GRANT CONNECT ON DATABASE msme_document_intelligence TO msme_app;

-- After connecting to msme_document_intelligence, run:
-- GRANT USAGE  ON SCHEMA public TO msme_app;
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO msme_app;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO msme_app;
