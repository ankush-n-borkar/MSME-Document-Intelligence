"""Run a small, isolated PaddleOCR smoke test against image and PDF samples."""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pypdf import PdfWriter

from app.services.ocr.ocr_engine import ocr_engine

SAMPLES = BACKEND_DIR / "tests" / "sample_docs"
IMAGE = SAMPLES / "sample_invoice_tabular.png"
INVOICE_PDF = SAMPLES / "sample_invoice_inline.pdf"
CHALLAN_PDF = SAMPLES / "sample_delivery_challan.pdf"


def run_case(label: str, path: Path, expected_pages: int, file_type: str) -> None:
    started = time.perf_counter()
    result = ocr_engine.process_file(path, file_type=file_type)
    elapsed = time.perf_counter() - started
    if len(result.pages) != expected_pages:
        raise RuntimeError(
            f"{label}: expected {expected_pages} pages, got {len(result.pages)}"
        )
    if not result.full_text.strip():
        raise RuntimeError(f"{label}: OCR returned no recognized text")
    print(
        f"{label}: PASS; seconds={elapsed:.2f}; pages={len(result.pages)}; "
        f"blocks={result.block_count}; words={result.word_count}; "
        f"confidence={result.average_confidence:.4f}"
    )
    print("Recognized text sample:")
    print(result.full_text[:900])


def main() -> int:
    for source in (IMAGE, INVOICE_PDF, CHALLAN_PDF):
        if not source.is_file():
            raise FileNotFoundError(source)

    with tempfile.TemporaryDirectory(prefix="msme_ocr_smoke_") as temp:
        multipage = Path(temp) / "two_page_business_docs.pdf"
        writer = PdfWriter()
        writer.append(str(INVOICE_PDF))
        writer.append(str(CHALLAN_PDF))
        with multipage.open("wb") as output:
            writer.write(output)

        run_case("invoice image", IMAGE, expected_pages=1, file_type="png")
        run_case("invoice PDF", INVOICE_PDF, expected_pages=1, file_type="pdf")
        run_case("two-page PDF", multipage, expected_pages=2, file_type="pdf")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
