"""
Pretrained PaddleOCR Engine Wrapper.
Supports PDF, JPG, JPEG, PNG, and TIFF files via image preprocessing and pypdfium2 rasterization.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Union

# Skip slow/offline model hoster connectivity checks when local models exist in ~/.paddlex
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("DISABLE_MODEL_SOURCE_CHECK", "True")
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

import numpy as np

from app.services.ocr.image_preprocessing import (
    ImagePreprocessingError,
    PreprocessedImage,
    load_image_rgb,
    preprocess_image,
)
from app.services.ocr.pdf_processing import PDFProcessingError, pdf_to_images

logger = logging.getLogger(__name__)


class OCREngineError(Exception):
    """Raised when PaddleOCR initialization or inference fails."""


@dataclass
class OCRBlock:
    """Single detected text region with polygon coordinates and confidence."""

    text: str
    confidence: float
    bbox: list[list[float]]

    @property
    def y_center(self) -> float:
        if not self.bbox:
            return 0.0
        return sum(pt[1] for pt in self.bbox) / len(self.bbox)

    @property
    def x_min(self) -> float:
        if not self.bbox:
            return 0.0
        return min(pt[0] for pt in self.bbox)

    @property
    def height(self) -> float:
        if not self.bbox:
            return 12.0
        ys = [pt[1] for pt in self.bbox]
        return max(1.0, max(ys) - min(ys))

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "confidence": round(float(self.confidence), 4),
            "bbox": self.bbox,
        }


@dataclass
class OCRPageResult:
    """OCR result for a single document page."""

    page_number: int
    text: str
    lines: list[dict[str, Any]]
    blocks: list[OCRBlock]
    average_confidence: float
    width: int
    height: int
    warnings: list[str] = field(default_factory=list)

    def to_mongo_dict(self) -> dict[str, Any]:
        return {
            "page": self.page_number,
            "width": self.width,
            "height": self.height,
            "average_confidence": round(self.average_confidence, 4),
            "text": self.text,
            "raw_blocks": [b.to_dict() for b in self.blocks],
            "warnings": self.warnings,
        }


@dataclass
class OCRDocumentResult:
    """Combined OCR result across all pages of a document."""

    full_text: str
    pages: list[OCRPageResult]
    average_confidence: float
    word_count: int
    block_count: int
    processing_time_ms: float
    model_name: str = "PaddleOCR"
    model_version: str = "3.3.3 (PP-OCRv5)"
    warnings: list[str] = field(default_factory=list)


def _normalize_bbox(poly: Any) -> list[list[float]]:
    """Convert polygon numpy/list coordinates into JSON-serializable [[x, y], ...]."""
    if poly is None:
        return []
    if hasattr(poly, "tolist"):
        poly = poly.tolist()
    return [[round(float(pt[0]), 2), round(float(pt[1]), 2)] for pt in poly]


def _reconstruct_lines(blocks: list[OCRBlock]) -> tuple[str, list[dict[str, Any]]]:
    """
    Group detected OCR blocks into horizontal reading-order rows so tabular items
    and label-value pairs remain aligned for downstream extraction.
    """
    if not blocks:
        return "", []

    sorted_blocks = sorted(blocks, key=lambda b: (b.y_center, b.x_min))
    rows: list[list[OCRBlock]] = []

    for block in sorted_blocks:
        placed = False
        for row in reversed(rows[-5:]):
            row_y = sum(b.y_center for b in row) / len(row)
            row_h = max(sum(b.height for b in row) / len(row), 10.0)
            tolerance = max(8.0, row_h * 0.6)
            if abs(block.y_center - row_y) <= tolerance:
                row.append(block)
                placed = True
                break
        if not placed:
            rows.append([block])

    rows.sort(key=lambda r: sum(b.y_center for b in r) / len(r))

    lines_meta: list[dict[str, Any]] = []
    text_lines: list[str] = []
    for row in rows:
        row.sort(key=lambda b: b.x_min)
        row_text = "  ".join(b.text.strip() for b in row if b.text.strip())
        if not row_text:
            continue
        row_conf = sum(b.confidence for b in row) / len(row)
        text_lines.append(row_text)
        lines_meta.append(
            {
                "text": row_text,
                "confidence": round(float(row_conf), 4),
                "blocks": [b.to_dict() for b in row],
            }
        )

    return "\n".join(text_lines), lines_meta


class OCREngine:
    """Lazy-initialized pretrained PaddleOCR engine for images and PDFs."""

    SUPPORTED_IMAGE_EXTS = {"jpg", "jpeg", "png", "tiff", "tif"}
    SUPPORTED_PDF_EXTS = {"pdf"}

    def __init__(self, lang: str = "en") -> None:
        self.lang = lang
        self._ocr_instance: Any = None
        self._lock = threading.Lock()

    def _get_ocr(self) -> Any:
        if self._ocr_instance is None:
            with self._lock:
                if self._ocr_instance is None:
                    init_start = time.perf_counter()
                    try:
                        from paddleocr import PaddleOCR

                        # enable_mkldnn=False avoids PaddlePaddle 3.3.0 PIR/oneDNN CPU crash on Windows;
                        # PP-OCRv5_mobile_det + en_PP-OCRv5_mobile_rec gives ~16x faster CPU inference
                        # than PP-OCRv5_server_det without starving FastAPI/uvicorn threads.
                        ocr_kwargs: dict[str, Any] = {
                            "text_detection_model_name": "PP-OCRv5_mobile_det",
                            "use_doc_orientation_classify": False,
                            "use_doc_unwarping": False,
                            "use_textline_orientation": False,
                            "text_det_limit_side_len": 640,
                            "cpu_threads": 2,
                            "lang": self.lang,
                            "enable_mkldnn": False,
                        }
                        if self.lang == "en":
                            ocr_kwargs["text_recognition_model_name"] = "en_PP-OCRv5_mobile_rec"

                        self._ocr_instance = PaddleOCR(**ocr_kwargs)
                        init_ms = (time.perf_counter() - init_start) * 1000.0
                        logger.info(
                            "Initialized pretrained PaddleOCR engine (lang=%s) in %.1f ms.",
                            self.lang,
                            init_ms,
                        )
                    except Exception as exc:
                        raise OCREngineError(f"Failed to initialize PaddleOCR: {exc}") from exc
        return self._ocr_instance

    def warm_up(self) -> bool:
        """Pre-initialize PaddleOCR models in the background to avoid cold-start upload latency."""
        try:
            self._get_ocr()
            return True
        except Exception as exc:
            logger.warning("PaddleOCR warm-up skipped/failed: %s", exc)
            return False

    def _parse_paddle_output(self, raw_result: Any) -> list[OCRBlock]:
        """Parse PaddleOCR v3 predict() dictionary items (or legacy nested list format)."""
        blocks: list[OCRBlock] = []
        if not raw_result:
            return blocks

        for item in raw_result:
            if isinstance(item, dict) or hasattr(item, "get"):
                texts = item.get("rec_texts") or []
                scores = item.get("rec_scores") or []
                polys = item.get("rec_polys")
                if polys is None:
                    polys = item.get("dt_polys") or []

                for idx, txt in enumerate(texts):
                    cleaned = str(txt).strip()
                    if not cleaned:
                        continue
                    score = float(scores[idx]) if idx < len(scores) else 0.0
                    poly = polys[idx] if idx < len(polys) else []
                    blocks.append(
                        OCRBlock(
                            text=cleaned,
                            confidence=max(0.0, min(1.0, score)),
                            bbox=_normalize_bbox(poly),
                        )
                    )
            elif isinstance(item, list):
                # Fallback for PaddleOCR v2-style nested output: [[[box], (text, conf)], ...]
                for entry in item:
                    if not isinstance(entry, (list, tuple)) or len(entry) < 2:
                        continue
                    poly = entry[0]
                    rec = entry[1]
                    if isinstance(rec, (list, tuple)) and len(rec) >= 2:
                        cleaned = str(rec[0]).strip()
                        if cleaned:
                            blocks.append(
                                OCRBlock(
                                    text=cleaned,
                                    confidence=max(0.0, min(1.0, float(rec[1]))),
                                    bbox=_normalize_bbox(poly),
                                )
                            )
        return blocks

    def _run_on_image_array(self, img_array: np.ndarray, page_number: int) -> OCRPageResult:
        """Preprocess a single page RGB array and execute PaddleOCR inference."""
        prep: PreprocessedImage = preprocess_image(img_array)
        ocr = self._get_ocr()

        try:
            raw_output = ocr.predict(prep.image)
        except Exception as exc:
            raise OCREngineError(f"PaddleOCR prediction failed on page {page_number}: {exc}") from exc

        blocks = self._parse_paddle_output(raw_output)
        page_text, lines_meta = _reconstruct_lines(blocks)
        avg_conf = (
            sum(b.confidence for b in blocks) / len(blocks)
            if blocks
            else 0.0
        )
        warnings = list(prep.warnings)
        if not blocks:
            warnings.append(f"No readable text detected on page {page_number}.")

        return OCRPageResult(
            page_number=page_number,
            text=page_text,
            lines=lines_meta,
            blocks=blocks,
            average_confidence=round(avg_conf, 4),
            width=prep.processed_width,
            height=prep.processed_height,
            warnings=warnings,
        )

    def process_file(
        self,
        file_path: Union[str, Path],
        file_type: str | None = None,
    ) -> OCRDocumentResult:
        """
        Execute OCR on a PDF or image file on disk.

        Args:
            file_path: Path to the uploaded file.
            file_type: Optional normalized extension override (pdf, jpg, jpeg, png, tiff).
        """
        path = Path(file_path)
        if not path.exists():
            raise OCREngineError(f"Document file not found: {path}")

        ext = (file_type or path.suffix.lstrip(".")).lower()
        start_ts = time.perf_counter()

        page_arrays: list[np.ndarray]
        try:
            if ext in self.SUPPORTED_PDF_EXTS:
                page_arrays = pdf_to_images(path)
            elif ext in self.SUPPORTED_IMAGE_EXTS:
                page_arrays = [load_image_rgb(path)]
            else:
                raise OCREngineError(f"Unsupported file extension for OCR: '.{ext}'")
        except (PDFProcessingError, ImagePreprocessingError) as exc:
            raise OCREngineError(str(exc)) from exc

        page_results: list[OCRPageResult] = []
        for idx, arr in enumerate(page_arrays, start=1):
            try:
                page_results.append(self._run_on_image_array(arr, page_number=idx))
            except OCREngineError:
                raise
            except Exception as exc:
                raise OCREngineError(
                    f"OCR inference failed on page {idx}: {exc}"
                ) from exc

        elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)

        full_text = "\n\n".join(p.text for p in page_results if p.text).strip()
        all_blocks = [b for p in page_results for b in p.blocks]
        all_warnings = [w for p in page_results for w in p.warnings]
        avg_conf = (
            sum(b.confidence for b in all_blocks) / len(all_blocks)
            if all_blocks
            else 0.0
        )
        word_count = len(full_text.split()) if full_text else 0

        return OCRDocumentResult(
            full_text=full_text,
            pages=page_results,
            average_confidence=round(avg_conf, 4),
            word_count=word_count,
            block_count=len(all_blocks),
            processing_time_ms=elapsed_ms,
            warnings=all_warnings,
        )


# Shared lazy singleton instance
ocr_engine = OCREngine(lang="en")
