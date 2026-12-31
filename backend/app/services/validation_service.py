"""
Document Validation Service.
Performs domain validation on extracted fields and line items:
- Missing required fields detection
- Duplicate document & document-number detection
- GSTIN 15-character format validation
- Date format & chronological validation
- Quantity, price, and line-item sum vs total_amount consistency checks
- Confidence-based human-review flagging (never assumes 100% OCR accuracy)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.services.classification_service import ClassificationResult
from app.services.field_extraction_service import FieldExtractionResult


GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

REQUIRED_FIELDS_BY_TYPE: dict[str, list[str]] = {
    "invoice": ["invoice_number", "invoice_date", "supplier_name", "total_amount"],
    "purchase_order": ["po_number", "po_date", "supplier_name", "total_amount"],
    "delivery_challan": ["challan_number", "challan_date", "vehicle_number"],
    "quotation": ["quotation_number", "quotation_date", "supplier_name", "estimated_amount"],
    "receipt": ["receipt_number", "receipt_date", "amount_paid"],
}


@dataclass
class ValidationWarning:
    """Single validation or low-confidence issue surfaced for human review."""

    code: str
    severity: str  # "error" | "warning" | "info"
    field_name: str | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "field_name": self.field_name,
            "message": self.message,
        }


@dataclass
class ValidationResult:
    """Summary of validation checks determining whether human review is required."""

    is_valid: bool
    requires_human_review: bool
    recommended_status: str  # "pending" (awaiting review), "completed", "failed"
    overall_confidence: float
    warnings: list[ValidationWarning] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    low_confidence_fields: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "requires_human_review": self.requires_human_review,
            "recommended_status": self.recommended_status,
            "overall_confidence": round(self.overall_confidence, 4),
            "warnings": [w.to_dict() for w in self.warnings],
            "missing_fields": self.missing_fields,
            "low_confidence_fields": self.low_confidence_fields,
        }


def _parse_iso_date(val: str | None) -> datetime | None:
    if not val:
        return None
    try:
        return datetime.strptime(val.strip(), "%Y-%m-%d")
    except ValueError:
        return None


def _to_float(val: str | None) -> float | None:
    if val is None:
        return None
    try:
        return float(str(val).replace(",", "").strip())
    except ValueError:
        return None


class ValidationService:
    """Domain validation engine for OCR-extracted MSME documents."""

    FIELD_CONFIDENCE_THRESHOLD = 0.85
    DOCUMENT_CONFIDENCE_THRESHOLD = 0.88

    def validate(
        self,
        extraction: FieldExtractionResult,
        classification: ClassificationResult,
        ocr_confidence: float,
        ocr_warnings: list[str] | None = None,
        duplicate_flags: dict[str, Any] | None = None,
    ) -> ValidationResult:
        warnings: list[ValidationWarning] = []
        missing_fields: list[str] = []
        low_confidence_fields: list[str] = []

        doc_type = classification.document_type
        field_map = {f.field_name: f for f in extraction.fields}

        # 0. OCR quality / empty warnings
        for msg in ocr_warnings or []:
            warnings.append(
                ValidationWarning(
                    code="OCR_QUALITY_WARNING",
                    severity="warning",
                    field_name=None,
                    message=msg,
                )
            )

        # 1. Classification confidence check
        if doc_type == "unknown" or not classification.is_confident:
            warnings.append(
                ValidationWarning(
                    code="CLASSIFICATION_UNCERTAIN",
                    severity="warning",
                    field_name="document_type",
                    message=classification.reason
                    or "Document type could not be confidently classified; manual type selection required.",
                )
            )

        # 2. Missing required fields check
        required = REQUIRED_FIELDS_BY_TYPE.get(doc_type, [])
        for req_name in required:
            cand = field_map.get(req_name)
            if not cand or not cand.field_value.strip():
                missing_fields.append(req_name)
                warnings.append(
                    ValidationWarning(
                        code="MISSING_REQUIRED_FIELD",
                        severity="warning",
                        field_name=req_name,
                        message=f"Required field '{req_name}' was not detected for {doc_type}.",
                    )
                )

        # 3. Duplicate checks (exact SHA-256 / filename / doc number)
        dup = duplicate_flags or {}
        if dup.get("sha256_duplicate_ids"):
            warnings.append(
                ValidationWarning(
                    code="DUPLICATE_FILE_CONTENT",
                    severity="warning",
                    field_name="file_hash",
                    message=f"Identical file content (SHA-256) already exists in document IDs: {dup['sha256_duplicate_ids']}.",
                )
            )
        if dup.get("filename_duplicate_ids"):
            warnings.append(
                ValidationWarning(
                    code="DUPLICATE_FILENAME",
                    severity="info",
                    field_name="file_name",
                    message=f"Same filename already exists in document IDs: {dup['filename_duplicate_ids']}.",
                )
            )
        if dup.get("doc_number_duplicate"):
            warnings.append(
                ValidationWarning(
                    code="DUPLICATE_DOCUMENT_NUMBER",
                    severity="error",
                    field_name=dup.get("doc_number_field"),
                    message=f"Document number '{dup.get('doc_number_value')}' already exists for this business (ID: {dup['doc_number_duplicate']}).",
                )
            )

        # 4. GSTIN format checks
        for gst_field in ("gstin_supplier", "gstin_buyer"):
            cand = field_map.get(gst_field)
            if cand and cand.field_value:
                gst_val = cand.field_value.strip().upper()
                if not GSTIN_REGEX.match(gst_val):
                    cand.confidence_score = min(cand.confidence_score, 0.55)
                    warnings.append(
                        ValidationWarning(
                            code="INVALID_GSTIN_FORMAT",
                            severity="warning",
                            field_name=gst_field,
                            message=f"GSTIN '{gst_val}' does not match 15-character Indian GSTIN format (check OCR O/0 or I/1).",
                        )
                    )

        # 5. Date parsing and logical chronology checks
        date_fields = [
            "invoice_date",
            "due_date",
            "po_date",
            "expected_delivery_date",
            "challan_date",
            "quotation_date",
            "valid_until",
            "receipt_date",
            "reference_date",
        ]
        parsed_dates: dict[str, datetime] = {}
        for df in date_fields:
            cand = field_map.get(df)
            if cand and cand.field_value:
                dt = _parse_iso_date(cand.field_value)
                if dt is None:
                    cand.confidence_score = min(cand.confidence_score, 0.60)
                    warnings.append(
                        ValidationWarning(
                            code="INVALID_DATE_FORMAT",
                            severity="warning",
                            field_name=df,
                            message=f"Date '{cand.field_value}' in '{df}' could not be parsed cleanly as YYYY-MM-DD.",
                        )
                    )
                else:
                    parsed_dates[df] = dt

        if "invoice_date" in parsed_dates and "due_date" in parsed_dates:
            if parsed_dates["due_date"] < parsed_dates["invoice_date"]:
                warnings.append(
                    ValidationWarning(
                        code="DATE_ORDER_INCONSISTENT",
                        severity="warning",
                        field_name="due_date",
                        message="Invoice due_date precedes invoice_date.",
                    )
                )

        if "po_date" in parsed_dates and "expected_delivery_date" in parsed_dates:
            if parsed_dates["expected_delivery_date"] < parsed_dates["po_date"]:
                warnings.append(
                    ValidationWarning(
                        code="DATE_ORDER_INCONSISTENT",
                        severity="warning",
                        field_name="expected_delivery_date",
                        message="PO expected_delivery_date precedes po_date.",
                    )
                )

        # 6. Quantity, unit_price, and total amount consistency checks
        for idx, item in enumerate(extraction.line_items, start=1):
            if item.quantity is None or item.quantity <= 0:
                warnings.append(
                    ValidationWarning(
                        code="INVALID_ITEM_QUANTITY",
                        severity="warning",
                        field_name="line_items",
                        message=f"Line item #{idx} ('{item.description}') has non-positive or missing quantity.",
                    )
                )
            if doc_type in {"invoice", "purchase_order", "quotation"} and (
                item.unit_price is None or item.unit_price < 0
            ):
                warnings.append(
                    ValidationWarning(
                        code="INVALID_ITEM_PRICE",
                        severity="warning",
                        field_name="line_items",
                        message=f"Line item #{idx} ('{item.description}') has negative or missing unit price.",
                    )
                )

        total_field_name = (
            "estimated_amount"
            if doc_type == "quotation"
            else ("amount_paid" if doc_type == "receipt" else "total_amount")
        )
        total_cand = field_map.get(total_field_name)
        total_amount = _to_float(total_cand.field_value) if total_cand else None

        if total_cand and total_amount is None:
            warnings.append(
                ValidationWarning(
                    code="INVALID_TOTAL_AMOUNT",
                    severity="warning",
                    field_name=total_field_name,
                    message=f"Extracted total '{total_cand.field_value}' is not a valid number.",
                )
            )
        elif total_amount is not None and total_amount < 0:
            warnings.append(
                ValidationWarning(
                    code="NEGATIVE_TOTAL_AMOUNT",
                    severity="error",
                    field_name=total_field_name,
                    message="Total amount cannot be negative.",
                )
            )

        if extraction.line_items and total_amount is not None and doc_type in {"invoice", "purchase_order", "quotation"}:
            subtotal_calc = sum(
                max(0.0, (it.quantity or 0.0) * (it.unit_price or 0.0) - it.discount)
                for it in extraction.line_items
            )
            line_tax_sum = sum(it.tax_amount for it in extraction.line_items)
            header_tax = _to_float(field_map["tax_amount"].field_value) if "tax_amount" in field_map else 0.0
            header_tax = header_tax or 0.0
            subtotal_cand = _to_float(field_map["subtotal_amount"].field_value) if "subtotal_amount" in field_map else None

            expected_with_tax = subtotal_calc + (line_tax_sum if line_tax_sum > 0 else header_tax)
            tolerance = max(2.0, total_amount * 0.01)

            matches_total = abs(expected_with_tax - total_amount) <= tolerance
            matches_subtotal_plus_tax = (
                subtotal_cand is not None
                and abs(subtotal_calc - subtotal_cand) <= tolerance
                and abs(subtotal_cand + header_tax - total_amount) <= tolerance
            )

            if not (matches_total or matches_subtotal_plus_tax):
                if total_cand:
                    total_cand.confidence_score = min(total_cand.confidence_score, 0.72)
                warnings.append(
                    ValidationWarning(
                        code="AMOUNT_CONSISTENCY_MISMATCH",
                        severity="warning",
                        field_name=total_field_name,
                        message=(
                            f"Line items sum + tax ({expected_with_tax:.2f}) differs from extracted "
                            f"{total_field_name} ({total_amount:.2f}); manual verification needed."
                        ),
                    )
                )

        # 7. Per-field and overall confidence evaluation
        for cand in extraction.fields:
            if cand.confidence_score < self.FIELD_CONFIDENCE_THRESHOLD:
                low_confidence_fields.append(cand.field_name)
                warnings.append(
                    ValidationWarning(
                        code="LOW_FIELD_CONFIDENCE",
                        severity="info",
                        field_name=cand.field_name,
                        message=f"Field '{cand.field_name}' confidence ({cand.confidence_score:.2%}) is below review threshold.",
                    )
                )

        if extraction.fields:
            avg_field_conf = sum(f.confidence_score for f in extraction.fields) / len(extraction.fields)
            overall_conf = round(0.55 * avg_field_conf + 0.45 * max(0.0, min(1.0, ocr_confidence)), 4)
        else:
            overall_conf = round(max(0.0, min(1.0, ocr_confidence)) * 0.6, 4)

        if missing_fields:
            penalty = min(0.25, 0.05 * len(missing_fields))
            overall_conf = round(max(0.0, overall_conf - penalty), 4)

        has_blocking_error = any(w.severity == "error" for w in warnings)
        has_review_trigger = (
            bool(missing_fields)
            or bool(low_confidence_fields)
            or bool(warnings)
            or overall_conf < self.DOCUMENT_CONFIDENCE_THRESHOLD
            or doc_type == "unknown"
        )

        if ocr_confidence == 0.0 and not extraction.fields:
            recommended_status = "failed"
        elif has_review_trigger or has_blocking_error:
            recommended_status = "pending"
        else:
            recommended_status = "completed"

        return ValidationResult(
            is_valid=not has_blocking_error and not missing_fields,
            requires_human_review=has_review_trigger,
            recommended_status=recommended_status,
            overall_confidence=overall_conf,
            warnings=warnings,
            missing_fields=missing_fields,
            low_confidence_fields=low_confidence_fields,
        )


validation_service = ValidationService()
