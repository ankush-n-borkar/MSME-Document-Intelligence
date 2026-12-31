"""
PDF Processing Utility for OCR Pipeline.
Converts PDF pages into RGB NumPy image arrays using pypdfium2 without external poppler dependencies.
"""

from pathlib import Path
from typing import Union
import numpy as np
import pypdfium2 as pdfium


class PDFProcessingError(Exception):
    """Raised when a PDF file cannot be opened or rendered."""


def get_pdf_page_count(source: Union[str, Path, bytes]) -> int:
    """Return total page count for a PDF file path or raw bytes."""
    pdf = None
    try:
        pdf = pdfium.PdfDocument(source)
        return len(pdf)
    except Exception as exc:
        raise PDFProcessingError(f"Failed to read PDF metadata: {exc}") from exc
    finally:
        if pdf is not None:
            pdf.close()


def pdf_to_images(
    source: Union[str, Path, bytes],
    dpi: int = 150,
    max_pages: int = 20,
) -> list[np.ndarray]:
    """
    Render PDF pages into RGB uint8 NumPy arrays suitable for preprocessing and PaddleOCR.

    Args:
        source: Path to PDF file or raw PDF bytes.
        dpi: Target rasterization resolution (default 200 DPI; PDF base is 72 DPI).
        max_pages: Safety limit for pages processed per document.

    Returns:
        List of RGB NumPy arrays (H, W, 3), one per page.
    """
    if isinstance(source, (str, Path)) and not Path(source).exists():
        raise PDFProcessingError(f"PDF file not found: {source}")

    scale = max(1.0, dpi / 72.0)
    images: list[np.ndarray] = []
    pdf = None

    try:
        pdf = pdfium.PdfDocument(source)
        total_pages = len(pdf)
        if total_pages == 0:
            raise PDFProcessingError("PDF document contains 0 pages")

        pages_to_render = min(total_pages, max_pages)
        for idx in range(pages_to_render):
            page = pdf[idx]
            try:
                bitmap = page.render(scale=scale, rotation=0)
                pil_image = bitmap.to_pil()
                if pil_image.mode != "RGB":
                    pil_image = pil_image.convert("RGB")
                images.append(np.array(pil_image, dtype=np.uint8))
            finally:
                page.close()
    except PDFProcessingError:
        raise
    except Exception as exc:
        raise PDFProcessingError(f"Failed to render PDF pages: {exc}") from exc
    finally:
        if pdf is not None:
            pdf.close()

    return images
