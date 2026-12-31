"""
OCR Service Package for MSME Document Intelligence.
Uses pretrained PaddleOCR (PP-OCRv5) + OpenCV/Pillow preprocessing + pypdfium2 PDF rasterization.
"""

from app.services.ocr.ocr_engine import OCREngine, ocr_engine

__all__ = ["OCREngine", "ocr_engine"]
