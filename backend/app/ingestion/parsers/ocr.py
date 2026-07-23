import logging

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)

try:
    import pytesseract
    from PIL import Image

    _IMPORTS_AVAILABLE = True
except ImportError:
    _IMPORTS_AVAILABLE = False

_tesseract_checked = False
_tesseract_ready = False


def _tesseract_available() -> bool:
    """Probe once whether the Tesseract binary is actually reachable, not just the Python bindings."""
    global _tesseract_checked, _tesseract_ready

    if _tesseract_checked:
        return _tesseract_ready

    _tesseract_checked = True
    if not _IMPORTS_AVAILABLE:
        logger.warning("pytesseract/Pillow not installed; OCR fallback for scanned pages is disabled.")
        return False

    try:
        pytesseract.get_tesseract_version()
        _tesseract_ready = True
    except Exception as exc:
        logger.warning(
            "Tesseract OCR engine not found on PATH (%s). Scanned/image-only pages will be skipped. "
            "Install it from https://github.com/UB-Mannheim/tesseract/wiki",
            exc,
        )

    return _tesseract_ready


def ocr_page(page: "fitz.Page", dpi: int = 300) -> str:
    """Render a PDF page to a grayscale image and OCR it. Returns '' if OCR is unavailable or fails."""
    if not _tesseract_available():
        return ""

    zoom = dpi / 72
    pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY)
    image = Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)

    try:
        return pytesseract.image_to_string(image)
    except Exception as exc:
        logger.warning("OCR failed on page %s: %s", page.number + 1, exc)
        return ""
