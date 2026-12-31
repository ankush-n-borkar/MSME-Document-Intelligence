"""
Modular Document Classification Service.
Provides an extensible interface (BaseDocumentClassifier) with a production rule-based
classifier for MSME business documents:
- invoice (type_id=1)
- purchase_order (type_id=2)
- delivery_challan (type_id=3)
- quotation (type_id=4)
- receipt (type_id=5)
Unsupported/ambiguous documents are explicitly marked as unclassified (type_id=None)
with low confidence rather than forced into a category.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


DOCUMENT_TYPE_IDS: dict[str, int] = {
    "invoice": 1,
    "purchase_order": 2,
    "delivery_challan": 3,
    "quotation": 4,
    "receipt": 5,
}


@dataclass
class ClassificationResult:
    """Structured result emitted by a document classifier."""

    document_type: str  # One of DOCUMENT_TYPE_IDS keys or "unknown"
    type_id: int | None
    confidence: float
    is_confident: bool
    scores: dict[str, float] = field(default_factory=dict)
    matched_keywords: list[str] = field(default_factory=list)
    classifier_name: str = "RuleBasedDocumentClassifier"
    reason: str | None = None

    def to_dict(self) -> dict:
        return {
            "document_type": self.document_type,
            "type_id": self.type_id,
            "confidence": round(self.confidence, 4),
            "is_confident": self.is_confident,
            "scores": {k: round(v, 3) for k, v in self.scores.items()},
            "matched_keywords": self.matched_keywords,
            "classifier_name": self.classifier_name,
            "reason": self.reason,
        }


class BaseDocumentClassifier(ABC):
    """Abstract base class enabling drop-in replacement or ensemble with an ML classifier."""

    @abstractmethod
    def classify(self, text: str, ocr_confidence: float = 1.0) -> ClassificationResult:
        """Classify raw document OCR text into a supported document type or 'unknown'."""
        raise NotImplementedError


@dataclass(frozen=True)
class _PatternRule:
    pattern: re.Pattern[str]
    weight: float
    label: str
    header_bonus: float = 0.0


class RuleBasedDocumentClassifier(BaseDocumentClassifier):
    """
    Weighted keyword and regex-pattern classifier using top-of-page header context
    plus body signals to disambiguate references (e.g. an Invoice mentioning a PO number).
    """

    MIN_SCORE_THRESHOLD = 3.0
    CONFIDENT_THRESHOLD = 0.65
    HEADER_LINE_COUNT = 8

    def __init__(self) -> None:
        self._rules: dict[str, list[_PatternRule]] = {
            "invoice": [
                _PatternRule(re.compile(r"\btax\s+invoice\b", re.I), 5.0, "tax invoice", header_bonus=4.0),
                _PatternRule(re.compile(r"\bcommercial\s+invoice\b", re.I), 4.5, "commercial invoice", header_bonus=3.5),
                _PatternRule(re.compile(r"\bgst\s+invoice\b", re.I), 4.5, "gst invoice", header_bonus=3.5),
                _PatternRule(re.compile(r"\binvoice\b", re.I), 2.5, "invoice", header_bonus=3.0),
                _PatternRule(re.compile(r"\b(?:invoice|inv|bill)\s*(?:no|number|#)\b", re.I), 3.0, "invoice_number_label", header_bonus=1.5),
                _PatternRule(re.compile(r"\bdue\s+date\b", re.I), 1.5, "due date"),
                _PatternRule(re.compile(r"\b(?:cgst|sgst|igst)\b", re.I), 1.4, "gst_tax_lines"),
                _PatternRule(re.compile(r"\bsubtotal\b|\bgrand\s+total\b|\bamount\s+payable\b", re.I), 1.0, "invoice_totals"),
            ],
            "purchase_order": [
                _PatternRule(re.compile(r"\bpurchase\s+order\b", re.I), 5.5, "purchase order", header_bonus=4.5),
                _PatternRule(re.compile(r"\bp\.?\s*o\.?\s*(?:no|number|#)\b", re.I), 2.5, "po_number_label", header_bonus=2.0),
                _PatternRule(re.compile(r"\bexpected\s+delivery(?:\s+date)?\b", re.I), 2.5, "expected delivery date"),
                _PatternRule(re.compile(r"\border\s+date\b", re.I), 1.8, "order date"),
                _PatternRule(re.compile(r"\bship\s+to\b|\bdeliver\s+to\b", re.I), 1.5, "ship to"),
                _PatternRule(re.compile(r"\brequisition\b|\bauthorized\s+by\b|\bterms\s+of\s+delivery\b", re.I), 1.2, "po_terms"),
            ],
            "delivery_challan": [
                _PatternRule(re.compile(r"\bdelivery\s*challan\b", re.I), 6.0, "delivery challan", header_bonus=4.5),
                _PatternRule(re.compile(r"\bdispatch\s*challan\b", re.I), 5.5, "dispatch challan", header_bonus=4.0),
                _PatternRule(re.compile(r"\b(?:cha[l1]{2}an|dc)\s*(?:no|number|#)\b", re.I), 3.5, "challan_number_label", header_bonus=2.0),
                _PatternRule(re.compile(r"\bcha[l1]{2}an\b", re.I), 3.0, "challan", header_bonus=2.5),
                _PatternRule(re.compile(r"\bvehicle\s*(?:no|number|#)\b|\btruck\s*(?:no|number)\b", re.I), 2.8, "vehicle_number"),
                _PatternRule(re.compile(r"\blr\s*(?:no|number)\b|\btransporter\b|\bnot\s+for\s+sale\b", re.I), 2.0, "logistics_markers"),
            ],
            "quotation": [
                _PatternRule(re.compile(r"\bquotation\b|\bprice\s+quote\b|\bsales\s+quote\b", re.I), 5.5, "quotation", header_bonus=4.5),
                _PatternRule(re.compile(r"\bproforma\s+invoice\b", re.I), 4.0, "proforma invoice", header_bonus=3.0),
                _PatternRule(re.compile(r"\b(?:quote|quotation|qt)\s*(?:no|number|#|ref)\b", re.I), 3.5, "quotation_number_label", header_bonus=2.0),
                _PatternRule(re.compile(r"\bvalid\s+(?:until|till|upto|for)\b|\bvalidity\b", re.I), 2.5, "validity_terms"),
                _PatternRule(re.compile(r"\bestimated?\s+(?:amount|total|cost)\b|\bestimate\b", re.I), 2.2, "estimate"),
            ],
            "receipt": [
                _PatternRule(re.compile(r"\bpayment\s+receipt\b|\bcash\s+receipt\b|\bofficial\s+receipt\b", re.I), 6.0, "payment receipt", header_bonus=4.5),
                _PatternRule(re.compile(r"\breceipt\b", re.I), 3.0, "receipt", header_bonus=3.5),
                _PatternRule(re.compile(r"\b(?:receipt|rec)\s*(?:no|number|#)\b", re.I), 3.5, "receipt_number_label", header_bonus=2.0),
                _PatternRule(re.compile(r"\breceived\s+with\s+thanks\b|\bamount\s+received\b", re.I), 3.5, "received_acknowledgement"),
                _PatternRule(re.compile(r"\bpayment\s+mode\b|\butr\b|\bneft\b|\brtgs\b|\bupi\b|\bcheque\s+no\b", re.I), 2.0, "payment_instrument"),
            ],
        }

    def classify(self, text: str, ocr_confidence: float = 1.0) -> ClassificationResult:
        cleaned = (text or "").strip()
        if not cleaned or len(cleaned) < 10:
            return ClassificationResult(
                document_type="unknown",
                type_id=None,
                confidence=0.0,
                is_confident=False,
                reason="Empty or insufficient OCR text for classification.",
            )

        lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
        header_text = "\n".join(lines[: self.HEADER_LINE_COUNT])

        scores: dict[str, float] = {}
        matched_by_type: dict[str, list[str]] = {}

        for doc_type, rules in self._rules.items():
            score = 0.0
            matched: list[str] = []
            for rule in rules:
                body_hit = bool(rule.pattern.search(cleaned))
                header_hit = bool(rule.pattern.search(header_text))
                if body_hit:
                    score += rule.weight
                    matched.append(rule.label)
                if header_hit and rule.header_bonus > 0:
                    score += rule.header_bonus
            scores[doc_type] = score
            matched_by_type[doc_type] = matched

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        top_type, top_score = ranked[0]
        runner_up_score = ranked[1][1] if len(ranked) > 1 else 0.0
        total_score = sum(scores.values())

        if top_score < self.MIN_SCORE_THRESHOLD:
            # Unsupported / non-matching document: do not misclassify confidently
            low_conf = min(0.45, round((top_score / self.MIN_SCORE_THRESHOLD) * 0.45 * max(ocr_confidence, 0.1), 4))
            return ClassificationResult(
                document_type="unknown",
                type_id=None,
                confidence=low_conf,
                is_confident=False,
                scores=scores,
                matched_keywords=matched_by_type.get(top_type, []),
                reason=f"Top keyword score ({top_score:.1f}) below threshold ({self.MIN_SCORE_THRESHOLD}); document layout unrecognized.",
            )

        dominance = top_score / max(total_score, 1e-6)
        margin = (top_score - runner_up_score) / max(top_score, 1e-6)
        strength = min(1.0, top_score / 9.5)

        raw_conf = 0.50 + 0.25 * strength + 0.15 * dominance + 0.10 * margin
        adjusted_conf = max(0.0, min(0.995, raw_conf * max(0.5, min(1.0, ocr_confidence))))
        is_confident = adjusted_conf >= self.CONFIDENT_THRESHOLD and margin >= 0.12

        if not is_confident and top_score < 4.5:
            return ClassificationResult(
                document_type="unknown",
                type_id=None,
                confidence=round(min(adjusted_conf, 0.49), 4),
                is_confident=False,
                scores=scores,
                matched_keywords=matched_by_type[top_type],
                reason="Ambiguous keyword signals across multiple document types.",
            )

        return ClassificationResult(
            document_type=top_type,
            type_id=DOCUMENT_TYPE_IDS[top_type],
            confidence=round(adjusted_conf, 4),
            is_confident=is_confident,
            scores=scores,
            matched_keywords=matched_by_type[top_type],
            reason=None if is_confident else "Ambiguous overlap with secondary document type; needs review.",
        )


document_classifier = RuleBasedDocumentClassifier()
