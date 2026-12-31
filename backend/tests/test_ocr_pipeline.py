"""
Real End-to-End OCR, Classification, Field Extraction, and Validation Tests.
Generates genuine document images (PNG/JPG) and PDFs with distinct MSME layouts,
executes the real pretrained PaddleOCR engine (no fake OCR outputs), and verifies
classification, extraction, validation warnings, and unsupported-doc handling.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

# Ensure backend package imports cleanly
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.classification_service import document_classifier
from app.services.field_extraction_service import field_extraction_service
from app.services.ocr.ocr_engine import ocr_engine
from app.services.validation_service import validation_service


SAMPLES_DIR = BACKEND_DIR / "tests" / "sample_docs"


def _get_font(size: int = 20):
    candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _render_text_document(
    lines: list[tuple[int, int, str, int]],
    size: tuple[int, int] = (1200, 1000),
) -> Image.Image:
    img = Image.new("RGB", size, color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    for x, y, text, font_size in lines:
        font = _get_font(font_size)
        draw.text((x, y), text, fill=(15, 23, 42), font=font)
    return img


@pytest.fixture(scope="module")
def sample_documents() -> dict[str, Path]:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    # 1. Invoice Layout A (PNG - Tabular GST Invoice with CGST + SGST)
    inv_a = _render_text_document(
        [
            (60, 40, "TAX INVOICE", 34),
            (60, 95, "Tech Components India Pvt Ltd", 26),
            (60, 130, "GSTIN: 07AABCT9876A1Z8", 22),
            (60, 175, "Invoice No: TCI/2026/1047", 22),
            (650, 175, "Invoice Date: 03-08-2026", 22),
            (650, 210, "Due Date: 02-09-2026", 22),
            (60, 290, "Description                 Qty   Unit   Rate      Amount", 22),
            (60, 340, "LED Display Module 7-inch   10    pcs    1200.00   12000.00", 22),
            (60, 385, "PCB Circuit Board FR4       20    pcs    450.00    9000.00", 22),
            (60, 430, "Capacitor Assortment Kit    5     kit    350.00    1750.00", 22),
            (60, 520, "Subtotal: 22750.00", 22),
            (60, 560, "CGST @ 9%: 2047.50", 22),
            (60, 600, "SGST @ 9%: 2047.50", 22),
            (60, 650, "Grand Total: 26845.00", 26),
        ]
    )
    inv_a_path = SAMPLES_DIR / "sample_invoice_tabular.png"
    inv_a.save(inv_a_path, format="PNG")
    paths["invoice_a"] = inv_a_path

    # 2. Invoice Layout B (PDF - Inline layout with total discrepancy to test validation warning)
    inv_b = _render_text_document(
        [
            (70, 50, "COMMERCIAL INVOICE", 34),
            (70, 105, "Supplier: Global Electronics Supply", 24),
            (70, 145, "GSTIN: 07AABCG2345B2Z9", 22),
            (70, 195, "Bill No: GES-2026-882", 22),
            (650, 195, "Date: 2026-09-14", 22),
            (70, 290, "Item 1: HDMI Cable 2m Qty 25 Rate 220.00", 22),
            (70, 340, "Item 2: USB 3.0 Hub 4-Port Qty 10 Rate 650.00", 22),
            (70, 440, "IGST: 2160.00", 22),
            (70, 490, "Total Amount: 14500.00", 26),  # Intentional mismatch vs 12000 + 2160 = 14160
        ]
    )
    inv_b_path = SAMPLES_DIR / "sample_invoice_inline.pdf"
    inv_b.save(inv_b_path, format="PDF", resolution=150.0)
    paths["invoice_b"] = inv_b_path

    # 3. Purchase Order Layout (JPG)
    po_img = _render_text_document(
        [
            (60, 40, "PURCHASE ORDER", 34),
            (60, 100, "Vendor: Ahmedabad Yarn Mills", 24),
            (60, 140, "GSTIN: 24AABCA3456C3Z0", 22),
            (60, 190, "PO No: PO/PTL/2026/301", 22),
            (640, 190, "PO Date: 05/09/2026", 22),
            (640, 230, "Expected Delivery Date: 20/09/2026", 22),
            (60, 320, "Cotton Yarn 40s Combed     100   kg   320.00   32000.00", 22),
            (60, 365, "Polyester Yarn 60s         50    kg   370.00   18500.00", 22),
            (60, 460, "Order Total: 50500.00", 26),
        ]
    )
    po_path = SAMPLES_DIR / "sample_purchase_order.jpg"
    po_img.save(po_path, format="JPEG", quality=95)
    paths["purchase_order"] = po_path

    # 4. Delivery Challan Layout (PDF)
    dc_img = _render_text_document(
        [
            (60, 40, "DELIVERY CHALLAN", 34),
            (60, 100, "Consignor: Mumbai Auto Components", 24),
            (60, 140, "GSTIN: 27AABCM1234E5Z2", 22),
            (60, 190, "Challan No: DC-MAC-2026-09", 22),
            (640, 190, "Challan Date: 08-10-2026", 22),
            (60, 235, "Vehicle No: MH12AB4567", 22),
            (640, 235, "Transporter: SafeExpress Logistics", 22),
            (60, 330, "Engine Oil Filter Standard    50 pcs", 22),
            (60, 375, "Ceramic Brake Pad Set         20 sets", 22),
        ]
    )
    dc_path = SAMPLES_DIR / "sample_delivery_challan.pdf"
    dc_img.save(dc_path, format="PDF", resolution=150.0)
    paths["delivery_challan"] = dc_path

    # 5. Unsupported / Non-business Document (PNG)
    unknown_img = _render_text_document(
        [
            (60, 50, "CAFETERIA WEEKLY LUNCH MENU", 32),
            (60, 130, "Monday: Vegetable Pulao and Raita", 24),
            (60, 180, "Tuesday: Masala Dosa with Sambar", 24),
            (60, 230, "Wednesday: Rajma Chawal Special", 24),
        ]
    )
    unknown_path = SAMPLES_DIR / "sample_unsupported_menu.png"
    unknown_img.save(unknown_path, format="PNG")
    paths["unsupported"] = unknown_path

    return paths


def test_real_ocr_invoice_tabular_png(sample_documents):
    ocr_res = ocr_engine.process_file(sample_documents["invoice_a"], file_type="png")
    assert ocr_res.block_count > 5
    assert ocr_res.average_confidence > 0.70

    cls_res = document_classifier.classify(ocr_res.full_text, ocr_res.average_confidence)
    assert cls_res.document_type == "invoice"
    assert cls_res.type_id == 1
    assert cls_res.is_confident is True

    ext_res = field_extraction_service.extract(ocr_res, cls_res.document_type)
    val_res = validation_service.validate(ext_res, cls_res, ocr_res.average_confidence, ocr_res.warnings)

    field_map = {f.field_name: f.field_value for f in ext_res.fields}
    assert "TCI/2026/1047" in (field_map.get("invoice_number") or "")
    assert field_map.get("invoice_date") == "2026-08-03"
    assert field_map.get("due_date") == "2026-09-02"
    assert field_map.get("gstin_supplier") == "07AABCT9876A1Z8"
    assert float(field_map.get("total_amount", 0)) == pytest.approx(26845.0, abs=1.0)
    assert len(ext_res.line_items) >= 2
    assert val_res.overall_confidence > 0.75


def test_real_ocr_invoice_inline_pdf_detects_mismatch_for_review(sample_documents):
    ocr_res = ocr_engine.process_file(sample_documents["invoice_b"], file_type="pdf")
    assert len(ocr_res.pages) == 1
    assert ocr_res.word_count > 10

    cls_res = document_classifier.classify(ocr_res.full_text, ocr_res.average_confidence)
    assert cls_res.document_type == "invoice"
    assert cls_res.is_confident is True

    ext_res = field_extraction_service.extract(ocr_res, cls_res.document_type)
    val_res = validation_service.validate(ext_res, cls_res, ocr_res.average_confidence, ocr_res.warnings)

    field_map = {f.field_name: f.field_value for f in ext_res.fields}
    assert "GES-2026-882" in (field_map.get("invoice_number") or "")
    assert field_map.get("invoice_date") == "2026-09-14"
    assert float(field_map.get("total_amount", 0)) == pytest.approx(14500.0, abs=1.0)
    assert val_res.requires_human_review is True
    assert val_res.recommended_status == "pending"
    warning_codes = {w.code for w in val_res.warnings}
    assert "AMOUNT_CONSISTENCY_MISMATCH" in warning_codes or "MISSING_REQUIRED_FIELD" in warning_codes


def test_real_ocr_purchase_order_jpg(sample_documents):
    ocr_res = ocr_engine.process_file(sample_documents["purchase_order"], file_type="jpg")
    assert ocr_res.block_count > 4

    cls_res = document_classifier.classify(ocr_res.full_text, ocr_res.average_confidence)
    assert cls_res.document_type == "purchase_order"
    assert cls_res.type_id == 2
    assert cls_res.is_confident is True

    ext_res = field_extraction_service.extract(ocr_res, cls_res.document_type)
    field_map = {f.field_name: f.field_value for f in ext_res.fields}
    assert "PO/PTL/2026/301" in (field_map.get("po_number") or "")
    assert field_map.get("po_date") == "2026-09-05"
    assert field_map.get("expected_delivery_date") == "2026-09-20"
    assert float(field_map.get("total_amount", 0)) == pytest.approx(50500.0, abs=1.0)


def test_real_ocr_delivery_challan_pdf(sample_documents):
    ocr_res = ocr_engine.process_file(sample_documents["delivery_challan"], file_type="pdf")
    assert ocr_res.block_count > 4

    cls_res = document_classifier.classify(ocr_res.full_text, ocr_res.average_confidence)
    assert cls_res.document_type == "delivery_challan"
    assert cls_res.type_id == 3
    assert cls_res.is_confident is True

    ext_res = field_extraction_service.extract(ocr_res, cls_res.document_type)
    field_map = {f.field_name: f.field_value for f in ext_res.fields}
    assert "DC-MAC-2026-09" in (field_map.get("challan_number") or "")
    assert field_map.get("challan_date") == "2026-10-08"
    assert "MH12AB4567" in (field_map.get("vehicle_number") or "").replace("-", "").replace(" ", "")
    assert len(ext_res.line_items) >= 1


def test_unsupported_document_not_confidently_classified(sample_documents):
    ocr_res = ocr_engine.process_file(sample_documents["unsupported"], file_type="png")
    assert ocr_res.block_count > 2

    cls_res = document_classifier.classify(ocr_res.full_text, ocr_res.average_confidence)
    assert cls_res.document_type == "unknown"
    assert cls_res.type_id is None
    assert cls_res.is_confident is False

    ext_res = field_extraction_service.extract(ocr_res, cls_res.document_type)
    val_res = validation_service.validate(ext_res, cls_res, ocr_res.average_confidence, ocr_res.warnings)
    assert val_res.requires_human_review is True
    assert val_res.recommended_status == "pending"
    assert any(w.code == "CLASSIFICATION_UNCERTAIN" for w in val_res.warnings)
