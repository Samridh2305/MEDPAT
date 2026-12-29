import io
import threading
from pathlib import Path
from typing import BinaryIO

import pypdfium2 as pdfium
import pytesseract
from PIL import Image
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError

from common.logger_config import logger
from exceptions.custom_exceptions import (
    FileTooLargeException,
    ImageReadingUnavailableException,
    ReportExtractionException,
    UnsupportedFileException,
)

# Keep in step with frontend/src/components/UploadForm.jsx
MAX_UPLOAD_MB = 10
IMAGE_TYPES = (".png", ".jpg", ".jpeg")

# Reading a scanned page takes seconds, so very long scans are refused
MAX_SCANNED_PAGES = 20
# A page with less text than this is treated as a scan. Scans often carry a
# little real text, such as a page number or a stamp.
MIN_PAGE_TEXT = 50
SCAN_DPI = 300
MAX_SCAN_PIXELS = 4500  # longest side; stops oversized pages using up memory
OCR_TIMEOUT_SECONDS = 60
# Read the page as one block, row by row. By default Tesseract may read a table
# column by column, which separates each value from its test name.
OCR_CONFIG = "--psm 6"

# PDFium cannot be used from two threads at once
_pdfium_lock = threading.Lock()


def extract_text_from_upload(
        uploaded_file: BinaryIO,
        filename: str | None = None
) -> str:
    """Return the text of an uploaded report, or raise an AppException saying
    why the file cannot be used."""
    extension = Path(filename or "").suffix.lower()

    if extension not in (".pdf", ".txt", *IMAGE_TYPES):
        raise UnsupportedFileException(
            "This file type is not supported. Upload a PDF, PNG, JPG or TXT file."
        )

    # One byte over the limit is enough to know the file is too large
    max_bytes = MAX_UPLOAD_MB * 1024 * 1024
    data = uploaded_file.read(max_bytes + 1)

    if len(data) > max_bytes:
        raise FileTooLargeException(
            f"This file is too large. The limit is {MAX_UPLOAD_MB} MB."
        )

    if not data:
        raise ReportExtractionException("This file is empty.")

    if extension == ".pdf":
        text = extract_pdf_text(data)
    elif extension in IMAGE_TYPES:
        text = extract_image_text(data)
    else:
        text = extract_plain_text(data)

    if not text.strip():
        raise ReportExtractionException("No text was found in this file.")

    return text


def extract_plain_text(data: bytes) -> str:
    # Text never holds zero bytes, so this is another kind of file, renamed
    if b"\x00" in data:
        raise UnsupportedFileException("This is not a plain text file.")

    return data.decode("utf-8-sig", errors="replace")


def extract_pdf_text(data: bytes) -> str:
    try:
        pages = [
            page.extract_text() or ""
            for page in PdfReader(io.BytesIO(data)).pages
        ]
    except FileNotDecryptedError as exc:
        raise ReportExtractionException(
            "This PDF is password-protected. Remove the password and try again."
        ) from exc
    except Exception as exc:  # pypdf raises many types for damaged files
        logger.warning("Could not read PDF: %s", type(exc).__name__)
        raise ReportExtractionException(
            "This PDF could not be read. It may be damaged."
        ) from exc

    scanned = [
        number for number, text in enumerate(pages)
        if len(text.strip()) < MIN_PAGE_TEXT
    ]
    if len(scanned) > MAX_SCANNED_PAGES:
        raise ReportExtractionException(
            f"This PDF has {len(scanned)} scanned pages. The limit is "
            f"{MAX_SCANNED_PAGES}. Upload only the pages with your results."
        )

    for number in scanned:
        image = render_pdf_page(data, number)
        darkest, lightest = image.getextrema()
        if darkest == lightest:
            continue  # blank page
        # Keep the page's own text if OCR finds less
        pages[number] = max(pages[number], read_image_text(image), key=len)

    return "\n\n".join(text for text in pages if text.strip())


def render_pdf_page(data: bytes, number: int) -> Image.Image:
    """Return one page as a greyscale image."""
    try:
        with _pdfium_lock, pdfium.PdfDocument(data) as document:
            page = document[number]
            scale = min(SCAN_DPI / 72, MAX_SCAN_PIXELS / max(page.get_size()))
            # Copied, because the bitmap's memory goes away with the document
            return page.render(scale=scale, grayscale=True).to_pil().copy()
    except pdfium.PdfiumError as exc:
        raise ReportExtractionException(
            "This PDF could not be read. It may be damaged."
        ) from exc


def extract_image_text(data: bytes) -> str:
    try:
        image = Image.open(io.BytesIO(data), formats=["PNG", "JPEG"])
        image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ReportExtractionException(
            "This image could not be read. It may be damaged, or not really a "
            "PNG or JPG."
        ) from exc

    return read_image_text(image)


def read_image_text(image: Image.Image) -> str:
    try:
        return pytesseract.image_to_string(
            image, config=OCR_CONFIG, timeout=OCR_TIMEOUT_SECONDS
        )
    except pytesseract.TesseractNotFoundError as exc:
        raise ImageReadingUnavailableException() from exc
    except RuntimeError as exc:  # Tesseract failed or ran out of time
        logger.warning("Tesseract failed: %s", exc)
        raise ReportExtractionException(
            "The text in this scan or image could not be read."
        ) from exc
