from __future__ import annotations

import io
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image


DEFAULT_WINDOWS_TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
LOCAL_TESSDATA_DIR = Path(__file__).resolve().parents[2] / "data" / "state" / "tessdata"


@dataclass
class PdfReadResult:
    pages: list[str]
    ocr_pages: list[int]
    used_ocr_fallback_eng_only: bool = False


def configure_tesseract() -> bool:
    """Locate tesseract executable and configure tessdata directory if present."""
    if not os.environ.get("TESSDATA_PREFIX") and LOCAL_TESSDATA_DIR.exists():
        os.environ["TESSDATA_PREFIX"] = str(LOCAL_TESSDATA_DIR)

    cmd = os.environ.get("TESSERACT_CMD", "").strip()
    if cmd and Path(cmd).exists():
        pytesseract.pytesseract.tesseract_cmd = cmd
        return True
    if shutil.which("tesseract"):
        return True
    if DEFAULT_WINDOWS_TESSERACT.exists():
        pytesseract.pytesseract.tesseract_cmd = str(DEFAULT_WINDOWS_TESSERACT)
        return True
    return False


def _run_ocr_on_page(page: pymupdf.Page) -> tuple[str, bool]:
    """Render PDF page and run OCR in English + Hindi (falling back to English if hin missing)."""
    if not configure_tesseract():
        return "", False

    pix = page.get_pixmap(dpi=250)
    image = Image.open(io.BytesIO(pix.tobytes("png")))
    try:
        text = pytesseract.image_to_string(image, lang="eng+hin")
        return text.strip(), False
    except pytesseract.TesseractError:
        text = pytesseract.image_to_string(image, lang="eng")
        return text.strip(), True


def extract_pdf_pages(
    pdf_path: Path | bytes,
    min_text_chars: int = 40,
) -> PdfReadResult:
    """Read every page of a PDF with PyMuPDF and run English+Hindi OCR if a page has almost no text."""
    pages: list[str] = []
    ocr_pages: list[int] = []
    eng_only_used = False

    if isinstance(pdf_path, (bytes, bytearray)):
        doc = pymupdf.open(stream=pdf_path, filetype="pdf")
    else:
        doc = pymupdf.open(str(pdf_path))

    with doc:
        for idx in range(len(doc)):
            page = doc[idx]
            text = (page.get_text("text", sort=True) or "").strip()
            if len(text) < min_text_chars:
                ocr_text, eng_only = _run_ocr_on_page(page)
                if ocr_text:
                    text = ocr_text
                ocr_pages.append(idx + 1)
                if eng_only:
                    eng_only_used = True
            pages.append(text)

    return PdfReadResult(
        pages=pages,
        ocr_pages=ocr_pages,
        used_ocr_fallback_eng_only=eng_only_used,
    )
