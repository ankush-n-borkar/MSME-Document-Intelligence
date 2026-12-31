"""
Information Extraction Service.
Extracts structured header fields and tabular line items from OCR text & line blocks
for Invoices, Purchase Orders, Delivery Challans, Quotations, and Receipts.
Computes per-field confidence scores grounded in real OCR line confidence and match specificity.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.services.ocr.ocr_engine import OCRDocumentResult


@dataclass
class ExtractedFieldCandidate:
    """Single extracted key-value field with confidence and OCR source context."""

    field_name: str
    field_value: str
    confidence_score: float
    source_line: str | None = None

    def to_pg_dict(self) -> dict[str, Any]:
        return {
            "field_name": self.field_name,
            "field_value": self.field_value,
            "confidence_score": round(max(0.0, min(1.0, self.confidence_score)), 4),
        }


@dataclass
class ExtractedLineItem:
    """Single extracted product/service line item."""

    description: str
    quantity: float | None = None
    unit_price: float | None = None
    tax_amount: float = 0.0
    discount: float = 0.0
    line_total: float | None = None
    unit: str | None = None
    hsn_code: str | None = None
    confidence_score: float = 0.85

    def to_dict(self) -> dict[str, Any]:
        return {
            "description": self.description,
            "quantity": self.quantity,
            "unit_price": self.unit_price,
            "tax_amount": self.tax_amount,
            "discount": self.discount,
            "line_total": self.line_total,
            "unit": self.unit,
            "hsn_code": self.hsn_code,
            "confidence_score": round(max(0.0, min(1.0, self.confidence_score)), 4),
        }


@dataclass
class FieldExtractionResult:
    """Complete extraction output for a processed document."""

    document_type: str
    fields: list[ExtractedFieldCandidate] = field(default_factory=list)
    line_items: list[ExtractedLineItem] = field(default_factory=list)
    structured_json: dict[str, Any] = field(default_factory=dict)

    def get_value(self, field_name: str) -> str | None:
        for item in self.fields:
            if item.field_name == field_name:
                return item.field_value
        return None


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%d.%m.%Y",
    "%d-%m-%y",
    "%d/%m/%y",
    "%d %b %Y",
    "%d-%b-%Y",
    "%d %B %Y",
    "%b %d, %Y",
    "%B %d, %Y",
)

_DATE_TOKEN_RE = re.compile(
    r"\b("
    r"\d{4}[-/]\d{1,2}[-/]\d{1,2}"
    r"|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}"
    r"|\d{1,2}[-\s]+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*[-\s,]+\d{2,4}"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s*\d{4}"
    r")\b",
    re.I,
)

# Matches strict GSTIN or slightly noisy 15-char alphanumeric token near GSTIN label
_STRICT_GSTIN_RE = re.compile(r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")
_LABELED_GSTIN_RE = re.compile(r"\bgstin\s*(?:no|number)?\s*[:#\-]?\s*([A-Z0-9]{12,17})\b", re.I)

_AMOUNT_RE = re.compile(r"(?:INR|Rs\.?|₹)?\s*([0-9]{1,3}(?:,[0-9]{2,3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)\b")

_VEHICLE_RE = re.compile(
    r"\b([A-Z]{2}[-\s]?\d{1,2}[-\s]?[A-Z]{1,3}[-\s]?\d{3,4})\b",
    re.I,
)


def normalize_date_str(raw: str) -> str:
    """Convert recognized date text to ISO YYYY-MM-DD, or return raw trimmed text if unparseable."""
    cleaned = re.sub(r"\s+", " ", raw.strip()).replace("Sept ", "Sep ")
    for fmt in _DATE_FORMATS:
        try:
            dt = datetime.strptime(cleaned, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return cleaned


def _parse_amount(raw: str) -> float | None:
    cleaned = re.sub(r"[^\d.]", "", raw.replace(",", ""))
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _collect_lines(ocr_result: OCRDocumentResult | str) -> list[tuple[str, float]]:
    """Return list of (line_text, ocr_confidence) across all pages."""
    if isinstance(ocr_result, str):
        return [(ln.strip(), 0.85) for ln in ocr_result.splitlines() if ln.strip()]

    lines: list[tuple[str, float]] = []
    for page in ocr_result.pages:
        if page.lines:
            for meta in page.lines:
                txt = str(meta.get("text", "")).strip()
                conf = float(meta.get("confidence", page.average_confidence or 0.85))
                if txt:
                    lines.append((txt, conf))
        elif page.text:
            for ln in page.text.splitlines():
                if ln.strip():
                    lines.append((ln.strip(), page.average_confidence or 0.85))
    return lines


def _extract_labeled_regex(
    lines: list[tuple[str, float]],
    patterns: list[re.Pattern[str]],
    match_quality: float = 0.96,
) -> tuple[str, float, str] | None:
    """Search ordered regex patterns line-by-line and return (value, confidence, source_line)."""
    for pat in patterns:
        for line_text, line_conf in lines:
            m = pat.search(line_text)
            if m:
                val = m.group(1).strip().strip(":- ")
                if val:
                    conf = round(max(0.1, min(0.99, line_conf * match_quality)), 4)
                    return val, conf, line_text
    return None


def _extract_labeled_date(
    lines: list[tuple[str, float]],
    label_patterns: list[re.Pattern[str]],
) -> tuple[str, float, str] | None:
    for pat in label_patterns:
        for line_text, line_conf in lines:
            m = pat.search(line_text)
            if m:
                tail = line_text[m.end() :]
                dm = _DATE_TOKEN_RE.search(tail) or _DATE_TOKEN_RE.search(line_text)
                if dm:
                    iso_val = normalize_date_str(dm.group(1))
                    conf = round(max(0.1, min(0.99, line_conf * 0.96)), 4)
                    return iso_val, conf, line_text
    return None


def _extract_labeled_amount(
    lines: list[tuple[str, float]],
    label_patterns: list[re.Pattern[str]],
) -> tuple[str, float, str] | None:
    for pat in label_patterns:
        for line_text, line_conf in lines:
            m = pat.search(line_text)
            if m:
                tail = line_text[m.end() :]
                amounts = _AMOUNT_RE.findall(tail)
                if amounts:
                    parsed = _parse_amount(amounts[-1])
                    if parsed is not None:
                        conf = round(max(0.1, min(0.99, line_conf * 0.95)), 4)
                        return f"{parsed:.2f}", conf, line_text
    return None


def _extract_supplier_name(lines: list[tuple[str, float]]) -> tuple[str, float, str] | None:
    # 1. Explicit same-line label (avoid matching "To:" / "Bill To:" / "Ship To:")
    explicit = _extract_labeled_regex(
        lines,
        [
            re.compile(r"\b(?:supplier|vendor|consignor|issued\s+by|seller|company)\s*(?:name)?\s*[:\-]\s*([A-Za-z0-9][A-Za-z0-9\s&.,'()-]{2,80})", re.I),
            re.compile(r"^\s*from\s*[:\-]\s*([A-Za-z0-9][A-Za-z0-9\s&.,'()-]{2,80})", re.I),
            re.compile(r"\bM/s\.?\s+([A-Za-z0-9][A-Za-z0-9\s&.,'()-]{2,70})", re.I),
        ],
        match_quality=0.95,
    )
    if explicit:
        return explicit

    # 2. Section-header layout where "From:" / "Supplier:" is on its own line
    section_label_re = re.compile(r"^\s*(?:from|supplier|vendor|consignor|issued\s+by|seller)\s*[:\-]?\s*$", re.I)
    non_org_line_re = re.compile(
        r"^(?:to|bill\s+to|ship\s+to|invoice|tax\s+invoice|purchase\s+order|delivery\s+challan|page\s+\d+)\b"
        r"|^\d+\s+[A-Za-z]+"  # street address starting with house/building number
        r"|\b(?:invoice\s*(?:no|number|date)|due\s+date|order\s+number|gstin|total\s+due|@)\b",
        re.I,
    )
    for idx, (line_text, line_conf) in enumerate(lines):
        if section_label_re.match(line_text):
            for next_text, next_conf in lines[idx + 1 : idx + 4]:
                candidate = re.split(r"\s{3,}|\bGSTIN\b", next_text, maxsplit=1)[0].strip()
                if (
                    len(candidate) >= 3
                    and not non_org_line_re.search(candidate)
                    and re.search(r"[A-Za-z]{3,}", candidate)
                ):
                    conf = round(max(0.1, min(0.95, next_conf * 0.92)), 4)
                    return candidate, conf, next_text

    # 3. Fallback: top header line that looks like a business name (skip titles, sentences, addresses)
    skip_words = re.compile(
        r"^(?:tax\s+invoice|commercial\s+invoice|invoice|purchase\s+order|delivery\s+challan|challan|quotation|estimate|payment\s+receipt|receipt|original|duplicate|from|to|bill\s+to|ship\s+to|page\s+\d+)$",
        re.I,
    )
    sentence_or_meta_re = re.compile(
        r"\b(?:gstin|invoice\s*(?:no|number|date)|po\s*(?:no|number|date)|challan\s*no|due\s+date|order\s+number|total\s+due|bill\s+to|ship\s+to|tel|phone|email|www\.|payment\s+is\s+due|thanks\s+for|subject\s+to|suite\s+\w+)\b"
        r"|^\d+\s+[A-Za-z]+"
        r"|@",
        re.I,
    )
    for line_text, line_conf in lines[:10]:
        cleaned = re.split(r"\s{3,}|\bGSTIN\b", line_text, maxsplit=1)[0].strip()
        if (
            len(cleaned) >= 4
            and not skip_words.match(cleaned)
            and not sentence_or_meta_re.search(cleaned)
            and re.search(r"[A-Za-z]{3,}", cleaned)
        ):
            conf = round(max(0.1, min(0.92, line_conf * 0.85)), 4)
            return cleaned, conf, line_text
    return None


def _extract_gstins(lines: list[tuple[str, float]]) -> list[tuple[str, float, str]]:
    found: list[tuple[str, float, str]] = []
    seen: set[str] = set()

    for line_text, line_conf in lines:
        # Prefer labeled matches first (catches both valid & OCR-noisy GSTINs)
        lm = _LABELED_GSTIN_RE.search(line_text)
        if lm:
            val = lm.group(1).upper()
            if val not in seen:
                seen.add(val)
                found.append((val, round(min(0.98, line_conf * 0.96), 4), line_text))
                continue

        for sm in _STRICT_GSTIN_RE.finditer(line_text.upper()):
            val = sm.group(0)
            if val not in seen:
                seen.add(val)
                found.append((val, round(min(0.97, line_conf * 0.94), 4), line_text))

    return found


def _extract_line_items(lines: list[tuple[str, float]], doc_type: str) -> list[ExtractedLineItem]:
    """
    Parse product line items across common MSME invoice/PO/challan table layouts:
    1. Numbered/keyword rows: `Item 1: LED Display Qty 10 Rate 1200`
    2. Tabular rows: `[Sl]  Description  [HSN]  Qty  [Unit]  UnitPrice  [Tax]  Total`
    3. Delivery challan rows: `[Sl]  Description  Qty  [Unit]`
    """
    items: list[ExtractedLineItem] = []

    # Pattern A: inline descriptive format ("Item 1: ... Qty 10 Rate 1200" or "... Qty: 10 Price: 500")
    inline_re = re.compile(
        r"^(?:item\s*\d+\s*[:.-]?\s*|\d+[.)]\s*)?(.+?)\s+"
        r"(?:qty|quantity)\s*[:.]?\s*(\d+(?:\.\d+)?)\s*(?:pcs|pieces|kg|kgs|set|sets|nos|units?|kit|coil|metre|m)?\s+"
        r"(?:rate|price|unit\s*price)\s*[:.]?\s*(?:rs\.?|inr|₹)?\s*([0-9,]+(?:\.\d{1,2})?)"
        r"(?:.*?(?:amount|total)\s*[:.]?\s*(?:rs\.?|inr|₹)?\s*([0-9,]+(?:\.\d{1,2})?))?",
        re.I,
    )

    # Pattern B: table row ending with numeric columns (description first):
    # e.g. "1  LED Display Module 7-inch  8531  10  pcs  1200.00  12000.00"
    tabular_priced_re = re.compile(
        r"^(?:\d{1,3}[.)]?\s+)?([A-Za-z][A-Za-z0-9\s\-/().,&]{2,70}?)\s+"
        r"(?:(\d{4,10})\s+)?"  # optional HSN
        r"(\d+(?:\.\d{1,4})?)\s+"
        r"(?:(pcs|pieces|piece|hrs?|hours?|kg|kgs|set|sets|nos|no|unit|units|kit|coil|metre|metres|m|box|boxes|ltr|litre)\s+)?"
        r"(?:[$₹€£]|INR|Rs\.?)?\s*([0-9,]+(?:\.\d{1,2})?)\s+"
        r"(?:(?:[$₹€£]|INR|Rs\.?)?\s*([0-9,]+(?:\.\d{1,2})?)\s+)?"  # optional tax
        r"(?:[$₹€£]|INR|Rs\.?)?\s*([0-9,]+(?:\.\d{1,2})?)$",
        re.I,
    )

    # Pattern B2: quantity-first table row (e.g. "1.00  Web Design This is a sample description...  $85.00  0.00%  $85.00")
    qty_first_priced_re = re.compile(
        r"^(\d+(?:\.\d{1,4})?)\s+"
        r"(?:(pcs|pieces|piece|hrs?|hours?|kg|kgs|set|sets|nos|no|unit|units|kit|coil|metre|metres|m|box|boxes|ltr|litre)\s+)?"
        r"([A-Za-z][A-Za-z0-9\s\-/().,&]+?)\s+"
        r"(?:[$₹€£]|INR|Rs\.?)?\s*([0-9,]+(?:\.\d{1,2})?)\s+"
        r"(?:(\d+(?:\.\d{1,2})?%)\s+)?"
        r"(?:[$₹€£]|INR|Rs\.?)?\s*([0-9,]+(?:\.\d{1,2})?)$",
        re.I,
    )

    # Pattern C: two-number row `Description  Qty  Rate` (no line total column) or `Description  Qty  Unit`
    two_num_re = re.compile(
        r"^(?:\d{1,3}[.)]?\s+)?([A-Za-z][A-Za-z0-9\s\-/().,&]{2,70}?)\s+"
        r"(\d+(?:\.\d{1,4})?)\s+"
        r"(?:(pcs|pieces|piece|hrs?|hours?|kg|kgs|set|sets|nos|no|unit|units|kit|coil|metre|metres|m|box|boxes|ltr|litre)\s+)?"
        r"(?:[$₹€£]|INR|Rs\.?)?\s*([0-9,]+(?:\.\d{1,2})?)$",
        re.I,
    )

    # Pattern D: Delivery challan item row without price: `[1] Description  Qty  [Unit]`
    challan_row_re = re.compile(
        r"^(?:\d{1,3}[.)]?\s+)?([A-Za-z][A-Za-z0-9\s\-/().,&]{2,70}?)\s+"
        r"(?:qty\s*[:.]?\s*)?(\d+(?:\.\d{1,4})?)\s*"
        r"(pcs|pieces|piece|kg|kgs|set|sets|nos|no|unit|units|kit|coil|metre|metres|m|box|boxes|ltr|litre|packets|bags)?$",
        re.I,
    )

    skip_header = re.compile(
        r"\b(?:total|subtotal|sub\s*total|cgst|sgst|igst|grand\s+total|tax\s+amount|discount|round\s+off|"
        r"invoice\s*no|po\s*no|challan\s*no|gstin|date|valid\s+until|vehicle\s*no|phone|tel|page\s+\d+|"
        r"hrs/qty|rate/price|qty\s+rate|quantity\s+unit)\b"
        r"|^\s*(?:\d+\s+)?(?:description|particulars|item\s+name|hsn\s+code)\b",
        re.I,
    )

    for line_text, line_conf in lines:
        if skip_header.search(line_text):
            continue

        # 1. Inline Qty/Rate format
        m_inline = inline_re.match(line_text)
        if m_inline:
            desc = m_inline.group(1).strip(" :-")
            qty = float(m_inline.group(2))
            rate = _parse_amount(m_inline.group(3)) or 0.0
            total = _parse_amount(m_inline.group(4)) if m_inline.group(4) else round(qty * rate, 2)
            items.append(
                ExtractedLineItem(
                    description=desc,
                    quantity=qty,
                    unit_price=rate,
                    line_total=total,
                    confidence_score=round(min(0.97, line_conf * 0.94), 4),
                )
            )
            continue

        # 2. Tabular priced format
        if doc_type != "delivery_challan":
            m_tab = tabular_priced_re.match(line_text)
            if m_tab:
                desc = m_tab.group(1).strip(" :-")
                hsn = m_tab.group(2)
                qty = float(m_tab.group(3))
                unit = m_tab.group(4)
                rate = _parse_amount(m_tab.group(5))
                tax_or_none = _parse_amount(m_tab.group(6)) if m_tab.group(6) else 0.0
                total = _parse_amount(m_tab.group(7))
                if rate is not None and total is not None and qty > 0:
                    items.append(
                        ExtractedLineItem(
                            description=desc,
                            quantity=qty,
                            unit_price=rate,
                            tax_amount=tax_or_none or 0.0,
                            line_total=total,
                            unit=unit.lower() if unit else None,
                            hsn_code=hsn,
                            confidence_score=round(min(0.97, line_conf * 0.93), 4),
                        )
                    )
                    continue

            m_qty_first = qty_first_priced_re.match(line_text)
            if m_qty_first:
                qty = float(m_qty_first.group(1))
                unit = m_qty_first.group(2)
                desc = m_qty_first.group(3).strip(" :-")
                rate = _parse_amount(m_qty_first.group(4))
                total = _parse_amount(m_qty_first.group(6))
                if (
                    rate is not None
                    and total is not None
                    and qty > 0
                    and not re.search(r"\b(?:suite|street|road|ave|avenue|vic|az)\b", desc, re.I)
                ):
                    items.append(
                        ExtractedLineItem(
                            description=desc,
                            quantity=qty,
                            unit_price=rate,
                            line_total=total,
                            unit=unit.lower() if unit else None,
                            confidence_score=round(min(0.96, line_conf * 0.92), 4),
                        )
                    )
                    continue

            m_two = two_num_re.match(line_text)
            if m_two:
                desc = m_two.group(1).strip(" :-")
                qty = float(m_two.group(2))
                unit = m_two.group(3)
                second_num = _parse_amount(m_two.group(4))
                if second_num is not None and qty > 0 and not re.search(r"\b(?:pin|zip|tel|mobile)\b", desc, re.I):
                    # Heuristic: if second_num is divisible cleanly by qty and doc line uses Qty + Total vs Qty + Rate
                    items.append(
                        ExtractedLineItem(
                            description=desc,
                            quantity=qty,
                            unit_price=second_num,
                            line_total=round(qty * second_num, 2),
                            unit=unit.lower() if unit else None,
                            confidence_score=round(min(0.90, line_conf * 0.85), 4),
                        )
                    )
                    continue
        else:
            # Delivery challan row
            m_dc = challan_row_re.match(line_text)
            if m_dc:
                desc = m_dc.group(1).strip(" :-")
                qty = float(m_dc.group(2))
                unit = m_dc.group(3)
                if qty > 0 and not re.search(r"\b(?:pin|zip|code|road|sector|plot|phase)\b", desc, re.I):
                    items.append(
                        ExtractedLineItem(
                            description=desc,
                            quantity=qty,
                            unit_price=0.0,
                            unit=unit.lower() if unit else None,
                            confidence_score=round(min(0.94, line_conf * 0.90), 4),
                        )
                    )
                    continue

    return items


class FieldExtractionService:
    """Extracts typed fields and line items from OCR output."""

    def extract(
        self,
        ocr_result: OCRDocumentResult | str,
        document_type: str,
    ) -> FieldExtractionResult:
        lines = _collect_lines(ocr_result)
        fields: list[ExtractedFieldCandidate] = []
        seen_names: set[str] = set()

        def add_field(name: str, match_tuple: tuple[str, float, str] | None) -> None:
            if not match_tuple or name in seen_names:
                return
            val, conf, src = match_tuple
            seen_names.add(name)
            fields.append(
                ExtractedFieldCandidate(
                    field_name=name,
                    field_value=val,
                    confidence_score=conf,
                    source_line=src,
                )
            )

        # Common supplier & GSTIN extraction
        add_field("supplier_name", _extract_supplier_name(lines))
        gstins = _extract_gstins(lines)
        if gstins:
            add_field("gstin_supplier", gstins[0])
            if len(gstins) > 1:
                add_field("gstin_buyer", gstins[1])

        # Type-specific extraction rules
        if document_type == "invoice":
            add_field(
                "invoice_number",
                _extract_labeled_regex(
                    lines,
                    [
                        re.compile(r"\b(?:tax\s+)?(?:invoice|inv)\s*(?:no|number|num|#)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9/\-_]{2,40})", re.I),
                        re.compile(r"\bbill\s*(?:no|number|#)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9/\-_]{2,40})", re.I),
                        re.compile(r"\binvoice\s*#\s*([A-Z0-9][A-Z0-9/\-_]{2,40})", re.I),
                    ],
                ),
            )
            add_field(
                "invoice_date",
                _extract_labeled_date(
                    lines,
                    [
                        re.compile(r"\b(?:invoice\s+date|inv\s+date|bill\s+date|dated|date)\s*[:.\-]?", re.I),
                    ],
                ),
            )
            add_field(
                "due_date",
                _extract_labeled_date(
                    lines,
                    [
                        re.compile(r"\b(?:due\s+date|payment\s+due(?:\s+date)?|pay\s+by)\s*[:.\-]?", re.I),
                    ],
                ),
            )
            add_field(
                "subtotal_amount",
                _extract_labeled_amount(
                    lines,
                    [re.compile(r"\b(?:sub\s*total|taxable\s+(?:amount|value))\s*[:.\-]?", re.I)],
                ),
            )
            # Tax amount: check explicit total tax or sum CGST + SGST + IGST
            tax_explicit = _extract_labeled_amount(
                lines,
                [
                    re.compile(r"\b(?:total\s+(?:gst|tax)|tax\s+amount|gst\s+amount)\s*[:.\-]?", re.I),
                    re.compile(r"\bigst\b(?:\s*@\s*\d+%?)?\s*[:.\-]?", re.I),
                    re.compile(r"^\s*tax\s*[:.\-]?", re.I),
                ],
            )
            if tax_explicit:
                add_field("tax_amount", tax_explicit)
            else:
                cgst = _extract_labeled_amount(lines, [re.compile(r"\bcgst\b(?:\s*@\s*\d+(?:\.\d+)?%?)?\s*[:.\-]?", re.I)])
                sgst = _extract_labeled_amount(lines, [re.compile(r"\bsgst\b(?:\s*@\s*\d+(?:\.\d+)?%?)?\s*[:.\-]?", re.I)])
                if cgst or sgst:
                    tax_sum = (float(cgst[0]) if cgst else 0.0) + (float(sgst[0]) if sgst else 0.0)
                    tax_conf = min(c[1] for c in (cgst, sgst) if c)
                    src = " + ".join(c[2] for c in (cgst, sgst) if c)
                    add_field("tax_amount", (f"{tax_sum:.2f}", tax_conf, src))

            add_field(
                "total_amount",
                _extract_labeled_amount(
                    lines,
                    [
                        re.compile(r"\b(?:grand\s+total|invoice\s+total|net\s+payable|total\s+payable|total\s+amount|total\s+due)\s*[:.\-]?", re.I),
                        re.compile(r"\btotal\b\s*[:.\-]", re.I),
                        re.compile(r"^\s*total\b\s*(?=[$₹€£]|\d|INR|Rs)", re.I),
                    ],
                ),
            )

        elif document_type == "purchase_order":
            add_field(
                "po_number",
                _extract_labeled_regex(
                    lines,
                    [
                        re.compile(r"\b(?:p\.?\s*o\.?|purchase\s+order)\s*(?:no|number|num|#)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9/\-_]{2,40})", re.I),
                        re.compile(r"\border\s*(?:no|number|#)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9/\-_]{2,40})", re.I),
                    ],
                ),
            )
            add_field(
                "po_date",
                _extract_labeled_date(
                    lines,
                    [re.compile(r"\b(?:po\s+date|order\s+date|dated|date)\s*[:.\-]?", re.I)],
                ),
            )
            add_field(
                "expected_delivery_date",
                _extract_labeled_date(
                    lines,
                    [re.compile(r"\b(?:expected\s+delivery(?:\s+date)?|delivery\s+date|required\s+by|schedule\s+date)\s*[:.\-]?", re.I)],
                ),
            )
            add_field(
                "total_amount",
                _extract_labeled_amount(
                    lines,
                    [
                        re.compile(r"\b(?:grand\s+total|order\s+total|total\s+amount|po\s+total)\s*[:.\-]?", re.I),
                        re.compile(r"\btotal\b\s*[:.\-]", re.I),
                    ],
                ),
            )

        elif document_type == "delivery_challan":
            challan_number = _extract_labeled_regex(
                lines,
                [
                    re.compile(r"\b(?:delivery\s*cha[l1]{2}an|cha[l1]{2}an|dc)\s*(?:no|number|num|#)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9/\-_]{2,40})", re.I),
                ],
            )
            # OCR can drop or merge the "Challan No" label while preserving the
            # strongly identifying DC-<supplier>-<year>-<sequence> value.
            # Since this fallback only runs for a document already classified as
            # a delivery challan, it is safe to recover that identifier directly.
            if not challan_number:
                challan_number = _extract_labeled_regex(
                    lines,
                    [
                        re.compile(r"\b(DC[-/][A-Z0-9]+[-/](?:19|20)\d{2}[-/]\d{1,4})\b", re.I),
                    ],
                    match_quality=0.90,
                )
            add_field(
                "challan_number",
                challan_number,
            )
            add_field(
                "challan_date",
                _extract_labeled_date(
                    lines,
                    [re.compile(r"\b(?:cha[l1]{2}an\s+date|dispatch\s+date|dc\s+date|dated|date)\s*[:.\-]?", re.I)],
                ),
            )
            vehicle = _extract_labeled_regex(
                lines,
                [
                    re.compile(r"\b(?:vehicle|truck|lorry|reg)\s*(?:no|number|#)\s*[:.\-]?\s*([A-Z]{2}[-\s]?\d{1,2}[-\s]?[A-Z]{1,3}[-\s]?\d{3,4})\b", re.I),
                    re.compile(r"\b(?:vehicle|truck|lorry|reg)\s*(?:no|number|#)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9\-]{4,18})(?=\s{2,}|\s*$)", re.I),
                ],
            )
            if not vehicle:
                for line_text, line_conf in lines:
                    vm = _VEHICLE_RE.search(line_text)
                    if vm:
                        vehicle = (vm.group(1).upper().replace("  ", " "), round(min(0.93, line_conf * 0.88), 4), line_text)
                        break
            add_field("vehicle_number", vehicle)
            add_field(
                "transporter_name",
                _extract_labeled_regex(
                    lines,
                    [re.compile(r"\b(?:transporter|carrier|courier)\s*(?:name)?\s*[:.\-]?\s*([A-Za-z0-9][A-Za-z0-9\s&.,-]{2,60}?)(?=\s{2,}|$)", re.I)],
                    match_quality=0.90,
                ),
            )

        elif document_type == "quotation":
            add_field(
                "quotation_number",
                _extract_labeled_regex(
                    lines,
                    [
                        re.compile(r"\b(?:quotation|quote|qt|estimate|ref)\s*(?:no|number|#|ref)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9/\-_]{2,40})", re.I),
                    ],
                ),
            )
            add_field(
                "quotation_date",
                _extract_labeled_date(
                    lines,
                    [re.compile(r"\b(?:quotation\s+date|quote\s+date|dated|date)\s*[:.\-]?", re.I)],
                ),
            )
            add_field(
                "valid_until",
                _extract_labeled_date(
                    lines,
                    [re.compile(r"\b(?:valid\s+(?:until|till|upto)|expiry\s+date)\s*[:.\-]?", re.I)],
                ),
            )
            add_field(
                "estimated_amount",
                _extract_labeled_amount(
                    lines,
                    [
                        re.compile(r"\b(?:estimated\s+total|estimated\s+amount|grand\s+total|total\s+amount|quote\s+total)\s*[:.\-]?", re.I),
                        re.compile(r"\btotal\b\s*[:.\-]", re.I),
                    ],
                ),
            )

        elif document_type == "receipt":
            add_field(
                "receipt_number",
                _extract_labeled_regex(
                    lines,
                    [
                        re.compile(r"\b(?:receipt|rec)\s*(?:no|number|#)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9/\-_]{2,40})", re.I),
                    ],
                ),
            )
            add_field(
                "receipt_date",
                _extract_labeled_date(
                    lines,
                    [re.compile(r"\b(?:receipt\s+date|payment\s+date|dated|date)\s*[:.\-]?", re.I)],
                ),
            )
            add_field(
                "payment_mode",
                _extract_labeled_regex(
                    lines,
                    [re.compile(r"\b(?:payment\s+mode|mode\s+of\s+payment|paid\s+via)\s*[:.\-]?\s*([A-Za-z0-9\s/\-]{2,40})", re.I)],
                ),
            )
            add_field(
                "transaction_ref",
                _extract_labeled_regex(
                    lines,
                    [re.compile(r"\b(?:utr|txn\s*id|transaction\s*(?:id|no|ref)|cheque\s*no|reference\s*no)\s*[:.\-]?\s*([A-Z0-9/\-_]{4,40})", re.I)],
                ),
            )
            add_field(
                "amount_paid",
                _extract_labeled_amount(
                    lines,
                    [
                        re.compile(r"\b(?:amount\s+received|amount\s+paid|total\s+paid|total\s+amount|received)\s*[:.\-]?", re.I),
                    ],
                ),
            )

        else:
            # Unclassified/unknown document: attempt conservative generic metadata extraction only
            add_field(
                "reference_date",
                _extract_labeled_date(lines, [re.compile(r"\bdate\s*[:.\-]?", re.I)]),
            )
            add_field(
                "total_amount",
                _extract_labeled_amount(lines, [re.compile(r"\b(?:total\s+amount|total)\s*[:.\-]?", re.I)]),
            )

        line_items = _extract_line_items(lines, document_type)

        # Build full structured JSON tree for MongoDB extraction_results / document_versions
        structured_json: dict[str, Any] = {
            "document_type": document_type,
            "fields": {
                f.field_name: {
                    "value": f.field_value,
                    "confidence": f.confidence_score,
                }
                for f in fields
            },
            "flat_fields": {f.field_name: f.field_value for f in fields},
            "line_items": [item.to_dict() for item in line_items],
        }

        return FieldExtractionResult(
            document_type=document_type,
            fields=fields,
            line_items=line_items,
            structured_json=structured_json,
        )


field_extraction_service = FieldExtractionService()
