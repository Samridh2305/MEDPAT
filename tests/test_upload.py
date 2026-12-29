"""Which files are accepted, and what the user is told when one is not."""
import io

import openai
import pytest
import pytesseract
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter

from exceptions.custom_exceptions import AppException
from medpat import report_parser
from medpat.report_parser import extract_text_from_upload


def read(name, data):
    return extract_text_from_upload(io.BytesIO(data), name)


def pdf(password=None):
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    if password:
        writer.encrypt(password)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def png():
    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.mark.parametrize("name, data, status, message", [
    ("report.docx", b"PK", 415, "not supported"),
    ("report", b"Hemoglobin 14", 415, "not supported"),
    (None, b"Hemoglobin 14", 415, "not supported"),
    ("renamed.txt", b"PK\x03\x04\x00\x00", 415, "not a plain text"),
    ("empty.txt", b"", 422, "empty"),
    ("blank.txt", b" \n ", 422, "No text"),
    ("damaged.pdf", b"not a pdf", 422, "could not be read"),
    ("scan.pdf", pdf(), 422, "If it is a scan"),
    ("locked.pdf", pdf("secret"), 422, "password-protected"),
    ("fake.png", b"not an image", 422, "could not be read"),
    ("cut_short.png", png()[:60], 422, "could not be read"),
])
def test_unusable_files_are_explained(name, data, status, message):
    with pytest.raises(AppException) as error:
        read(name, data)

    assert error.value.status_code == status
    assert message in error.value.detail


def test_size_limit(monkeypatch):
    monkeypatch.setattr(report_parser, "MAX_UPLOAD_MB", 1)
    limit = 1024 * 1024

    assert len(read("ok.txt", b"a" * limit)) == limit
    with pytest.raises(AppException) as error:
        read("big.txt", b"a" * (limit + 1))
    assert error.value.status_code == 413


def test_images_are_read(monkeypatch):
    monkeypatch.setattr(pytesseract, "image_to_string", lambda image: "Hemoglobin 14")
    assert read("PHOTO.PNG", png()) == "Hemoglobin 14"


def test_missing_tesseract_is_explained(monkeypatch):
    def missing(image):
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "image_to_string", missing)
    with pytest.raises(AppException) as error:
        read("photo.png", png())
    assert error.value.status_code == 503


@pytest.fixture
def client(main):
    return TestClient(main.app)


def upload(client, name="r.txt", data=b"Hemoglobin 14"):
    return client.post("/reports", files={"file": (name, data)})


def test_rejected_file_reaches_the_user_as_a_message(client):
    response = upload(client, "report.docx")
    assert response.status_code == 415
    assert "Upload a PDF" in response.json()["detail"]


def test_missing_key_is_reported_and_the_report_is_kept(client, main):
    body = upload(client).json()

    assert body["extracted_values"] == []
    assert "OPENAI_API_KEY" in body["extraction_error"]
    assert main.report_repository.get(body["report_id"]).text == "Hemoglobin 14"


@pytest.mark.parametrize("error, message", [
    (openai.OpenAIError("quota"), "AI service"),
    (ValueError("Hemoglobin 14 is private"), "try uploading it again"),
])
def test_failed_extraction_is_reported(client, main, monkeypatch, caplog, error, message):
    def fail(text):
        raise error

    monkeypatch.setattr(main.llm, "extract_lab_values", fail)
    body = upload(client).json()

    assert body["extracted_values"] == []
    assert message in body["extraction_error"]
    assert "private" not in body["extraction_error"] + caplog.text
    assert type(error).__name__ in caplog.text
