"""
Image Preprocessing Utility for OCR Pipeline.
Handles EXIF orientation, channel normalization, resolution scaling, contrast enhancement,
and scan quality diagnostics using OpenCV and Pillow.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Union
import io
import cv2
import numpy as np
from PIL import Image, ImageOps


class ImagePreprocessingError(Exception):
    """Raised when an image file cannot be decoded or preprocessed."""


@dataclass
class PreprocessedImage:
    """Container holding preprocessed RGB image and scan quality metadata."""

    image: np.ndarray
    original_width: int
    original_height: int
    processed_width: int
    processed_height: int
    blur_score: float
    warnings: list[str] = field(default_factory=list)


def load_image_rgb(source: Union[str, Path, bytes, np.ndarray]) -> np.ndarray:
    """Load an image from disk path, bytes, or array into RGB uint8 format with EXIF transpose."""
    if isinstance(source, np.ndarray):
        if source.ndim == 2:
            return cv2.cvtColor(source, cv2.COLOR_GRAY2RGB)
        if source.ndim == 3 and source.shape[2] == 4:
            return cv2.cvtColor(source, cv2.COLOR_RGBA2RGB)
        return source.astype(np.uint8, copy=False)

    try:
        if isinstance(source, bytes):
            pil_img = Image.open(io.BytesIO(source))
        else:
            path = Path(source)
            if not path.exists():
                raise ImagePreprocessingError(f"Image file not found: {path}")
            pil_img = Image.open(path)

        with pil_img:
            pil_img = ImageOps.exif_transpose(pil_img)
            if pil_img.mode != "RGB":
                pil_img = pil_img.convert("RGB")
            return np.array(pil_img, dtype=np.uint8)
    except ImagePreprocessingError:
        raise
    except Exception as exc:
        raise ImagePreprocessingError(f"Unable to decode image: {exc}") from exc


def _compute_blur_variance(rgb_img: np.ndarray) -> float:
    """Estimate image sharpness using variance of Laplacian."""
    gray = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def _resize_for_ocr(rgb_img: np.ndarray, min_side_target: int = 900, max_side_limit: int = 2800) -> np.ndarray:
    """
    Scale image cleanly so small text is legible without causing excessive memory consumption.
    """
    h, w = rgb_img.shape[:2]
    min_side = min(h, w)
    max_side = max(h, w)

    if min_side < min_side_target and max_side < max_side_limit:
        scale = min(min_side_target / max(min_side, 1), max_side_limit / max(max_side, 1), 2.0)
        if scale > 1.05:
            new_w = int(round(w * scale))
            new_h = int(round(h * scale))
            return cv2.resize(rgb_img, (new_w, new_h), interpolation=cv2.INTER_CUBIC)

    if max_side > max_side_limit:
        scale = max_side_limit / max_side
        new_w = int(round(w * scale))
        new_h = int(round(h * scale))
        return cv2.resize(rgb_img, (new_w, new_h), interpolation=cv2.INTER_AREA)

    return rgb_img


def _enhance_low_contrast(rgb_img: np.ndarray) -> np.ndarray:
    """Apply subtle CLAHE contrast enhancement on L channel only when image contrast is narrow."""
    lab = cv2.cvtColor(rgb_img, cv2.COLOR_RGB2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    p5, p95 = np.percentile(l_channel, (5, 95))
    contrast_span = float(p95 - p5)

    # Clean digital documents already have strong contrast (> 110); skip altering them.
    if contrast_span < 95.0:
        clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
        l_enhanced = clahe.apply(l_channel)
        merged = cv2.merge((l_enhanced, a_channel, b_channel))
        return cv2.cvtColor(merged, cv2.COLOR_LAB2RGB)

    return rgb_img


def preprocess_image(
    source: Union[str, Path, bytes, np.ndarray],
    enhance_contrast: bool = True,
) -> PreprocessedImage:
    """
    Normalize image channels, measure scan sharpness/resolution, resize cleanly,
    and optionally enhance low-contrast scans before PaddleOCR inference.
    """
    rgb_img = load_image_rgb(source)
    orig_h, orig_w = rgb_img.shape[:2]
    warnings: list[str] = []

    if min(orig_h, orig_w) < 400:
        warnings.append(
            f"Low-resolution image ({orig_w}x{orig_h}); OCR accuracy may be reduced."
        )

    blur_score = _compute_blur_variance(rgb_img)
    if blur_score < 45.0:
        warnings.append(
            f"Potential blurry or soft scan detected (sharpness={blur_score:.1f})."
        )

    processed = _resize_for_ocr(rgb_img)
    if enhance_contrast:
        processed = _enhance_low_contrast(processed)

    proc_h, proc_w = processed.shape[:2]
    return PreprocessedImage(
        image=processed,
        original_width=orig_w,
        original_height=orig_h,
        processed_width=proc_w,
        processed_height=proc_h,
        blur_score=round(blur_score, 2),
        warnings=warnings,
    )
