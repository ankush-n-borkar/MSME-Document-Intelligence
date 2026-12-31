# Testing Report

## Live dashboard integration pass (2026-11-30)

| Check | Result |
|---|---|
| Live summary and analytics API wiring | Implemented: PostgreSQL aggregates now power Dashboard and Analytics, with business scoping, six-month activity, supplier spend, confidence buckets, and review statuses. |
| Document search and filtering | Implemented: server-side search/count/filter/sort/pagination across filename, ID, document type, business, uploader, invoice number, and supplier. |
| Business and user selectors | Implemented: loaded from FastAPI; removed the static user list and fake business labels. |
| Upload, correction, approval error handling | Corrected: MongoDB persistence errors now return HTTP 503 with the PostgreSQL document ID and explain the partial state. Review actions surface the API error. |
| Focused backend tests | Passed: 28 tests in 1.09 seconds (`test_api.py`, `test_validation.py`, and non-OCR `test_pipeline_dual_db.py`), including duplicate rejection and fail-closed MongoDB checks. |
| Frontend production build | Passed: TypeScript and Vite build; the existing large-chunk advisory remains. |
| Current local full-stack endpoint check | Not available: both localhost:8000 and localhost:5173 actively refused connections when checked outside the restricted shell. No `.env` or database service executable was present in the workspace; PostgreSQL/MongoDB could not be started in this run. |
| Current browser-to-database E2E | Not executed: the API, frontend, and databases were not running, so no fresh React upload/review/approval could be made or verified. Prior API-level E2E from 2026-11-29 is documented below. |

Focused rerun from the repository root:

    python -m pytest -q backend/tests/test_api.py backend/tests/test_validation.py backend/tests/test_pipeline_dual_db.py
    npm --prefix frontend run build

The focused test command above was run from `backend` as `python -m pytest -q tests/test_api.py tests/test_validation.py tests/test_pipeline_dual_db.py` and passed 28 tests. The real PaddleOCR suite and full pipeline integration test were not run in this pass. MongoDB duplicate-check failures now stop before file storage with HTTP 503; matching file hashes are rejected with HTTP 409.

Last verified: 2026-11-29 (Windows local environment).

| Check | Result |
|---|---|
| Frontend production build | Passed: TypeScript check and Vite production build; Vite warned that the main JavaScript chunk exceeds 500 kB. |
| Backend API, validation, and non-OCR integration subset | Passed: 23 tests in 7.14 seconds, including upload content-signature rejection. |
| Full backend suite | Not completed. The prior stabilization run stalled for several minutes in a generated-image pipeline test that invoked real OCR. That slow test was removed from the quick integration subset; the remaining real OCR tests still require a multi-minute run and were not rerun in this pass. |
| Delivery challan OCR extraction | Initially failed because `challan_number` was missing from extraction despite successful classification/date/vehicle extraction. Added a guarded identifier fallback. The isolated real-PDF test then passed (77.47 seconds). |
| PostgreSQL schema/demo SQL | Passed on a clean isolated PostgreSQL 17 cluster: schema, constraints/indexes, fixtures, views, functions, transactions, and scripts 04–11. |
| MongoDB | Passed against local MongoDB: ping, collection validators, indexes, seed consistency, document lookup, version/extraction/OCR/log storage, and processing-log aggregation. |
| PaddleOCR image smoke | Passed: 1-page invoice PNG, 49.04 seconds in application workflow (standalone smoke run 54.81 seconds); 59 recognized words, mean confidence 0.9937. |
| PaddleOCR PDF smoke | Passed: 1-page invoice PDF, 73.24 seconds; recognized text returned. |
| PaddleOCR multipage smoke | Passed: generated 2-page invoice + challan PDF, 172.30 seconds; both pages returned text. |
| Application integration workflow | Passed through the live API; frontend actions partially verified | Upload, file persistence, PostgreSQL record, OCR, invoice classification, 8 extracted fields/3 items, MongoDB snapshot, field correction, approval, typed invoice promotion, Mongo history, and dashboard refresh were verified. The dashboard visibly refreshed in the frontend. The in-app browser file picker and review controls could not be automated, so upload/correction/approval were submitted to the same local API endpoints the frontend uses; this is not a full mouse-driven browser E2E pass. |

Reproduce from the repository root:

    python -m pytest backend/tests -q
    npm --prefix frontend run build

OCR tests use real pretrained inference and may initialize models on first run. Quick utility checks:

    python -m pytest backend/tests/test_validation.py -q

There are no automated frontend browser tests. The live API workflow and visible frontend dashboard were verified manually. PaddleOCR inference is CPU-bound and slow (about 55 seconds per small image on this machine); isolated image/PDF inference completes with cached models, but the full suite did not complete its generated-image full-pipeline test. The available model files were already cached, so no model download was needed.

Re-run isolated OCR smoke checks (takes about five minutes on this CPU):

    python backend/scripts/ocr_smoke.py

Initialize MongoDB without `mongosh` (PyMongo fallback; refuses to seed non-empty collections):

    python backend/scripts/mongo_smoke.py

The MongoDB smoke script reads PostgreSQL document IDs through `.env` settings and checks that all seeded Mongo references exist in PostgreSQL.

The prior full-suite stall occurred in a generated-image test that also ran OCR. The current focused suite covers duplicate preflight and database failure responses without invoking OCR; isolated model inference is documented above. The complete real-document OCR test set was not rerun in this pass.
