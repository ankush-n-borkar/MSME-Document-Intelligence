# Backend

FastAPI application and processing pipeline for AI-Powered Document Intelligence for MSMEs.

From the repository root, set up and run:

    python -m venv backend/.venv
    backend/.venv/Scripts/Activate.ps1
    python -m pip install -r backend/requirements.txt
    python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

Configure the repository-root .env using .env.example. PostgreSQL and MongoDB must be running for data endpoints. API documentation is served at http://localhost:8000/docs.

The backend includes database repositories, upload and OCR services, classification, extraction, validation, and review endpoints. See docs/API_DOCUMENTATION.md and docs/PROJECT_ARCHITECTURE.md. Run tests from the repository root with python -m pytest backend/tests -q.
