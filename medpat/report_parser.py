import io
from pathlib import Path
from typing import BinaryIO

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
        raise ReportExtractionException(
            "No text was found in this PDF. If it is a scan, upload a photo or "
            "screenshot of it (PNG or JPG) instead."
            if extension == ".pdf" else "No text was found in this file."
        )

    return text


def extract_plain_text(data: bytes) -> str:
    # Text never holds zero bytes, so this is another kind of file, renamed
    if b"\x00" in data:
        raise UnsupportedFileException("This is not a plain text file.")

    return data.decode("utf-8-sig", errors="replace")


def extract_pdf_text(data: bytes) -> str:
    try:
        pages = [
            page.extract_text()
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

    return "\n\n".join(text for text in pages if text)


def extract_image_text(data: bytes) -> str:
    try:
        image = Image.open(io.BytesIO(data), formats=["PNG", "JPEG"])
        image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ReportExtractionException(
            "This image could not be read. It may be damaged, or not really a "
            "PNG or JPG."
        ) from exc

    try:
        return pytesseract.image_to_string(image)
    except pytesseract.TesseractNotFoundError as exc:
        raise ImageReadingUnavailableException() from exc
    except pytesseract.TesseractError as exc:
        logger.warning("Tesseract failed: %s", exc)
        raise ReportExtractionException("This image could not be read.") from exc
