"""Which files are accepted, and what the user is told when one is not."""
import io
import os
import shutil
from types import SimpleNamespace

import openai
import pytest
import pytesseract
from PIL import Image, ImageDraw, ImageFont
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
    ("blank.pdf", pdf(), 422, "No text"),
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
    monkeypatch.setattr(pytesseract, "image_to_string", lambda image, **_: "Hemoglobin 14")
    assert read("PHOTO.PNG", png()) == "Hemoglobin 14"


def test_missing_tesseract_is_explained(monkeypatch):
    def missing(image, **_):
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "image_to_string", missing)
    for name, data in (("photo.png", png()), ("scan.pdf", scan("Hemoglobin 14"))):
        with pytest.raises(AppException) as error:
            read(name, data)
        assert error.value.status_code == 503


def scan(*pages):
    """A PDF whose pages are pictures of text, as a scanner makes."""
    images = []
    for text in pages:
        image = Image.new("L", (1240, 1754), "white")  # A4 at 150 DPI
        ImageDraw.Draw(image).multiline_text(
            (100, 150), text, fill="black", font=ImageFont.load_default(size=32),
            spacing=20,
        )
        images.append(image)
    buffer = io.BytesIO()
    images[0].save(buffer, "PDF", resolution=150, save_all=True,
                   append_images=images[1:])
    return buffer.getvalue()


def test_only_scanned_pages_use_ocr(monkeypatch):
    seen = []

    def ocr(image, **_):
        seen.append(image.size)
        return f"scanned page {len(seen)}"

    monkeypatch.setattr(pytesseract, "image_to_string", ocr)
    typed = "Hemoglobin 14 g/dL, typed on a computer and not scanned at all"
    monkeypatch.setattr(
        report_parser, "PdfReader",
        lambda _: SimpleNamespace(pages=[
            SimpleNamespace(extract_text=lambda text=text: text)
            for text in ("Page 1", typed, "", None)
        ]),
    )
    # The last page is blank, so there is nothing to read on it
    text = read("mixed.pdf", scan("a", "b", "c", ""))

    assert text == f"scanned page 1\n\n{typed}\n\nscanned page 2"
    assert seen == [pytest.approx((2480, 3508), abs=2)] * 2  # A4 at 300 DPI


def test_too_many_scanned_pages(monkeypatch):
    monkeypatch.setattr(report_parser, "MAX_SCANNED_PAGES", 2)
    with pytest.raises(AppException) as error:
        read("long.pdf", scan("a", "b", "c"))
    assert "3 scanned pages" in error.value.detail


def test_ocr_that_takes_too_long_is_explained(monkeypatch):
    def slow(image, **_):
        raise RuntimeError("Tesseract process timeout")

    monkeypatch.setattr(pytesseract, "image_to_string", slow)
    with pytest.raises(AppException) as error:
        read("scan.pdf", scan("Hemoglobin 14"))
    assert error.value.status_code == 422


# Never skipped on GitHub, where the workflow installs Tesseract
@pytest.mark.skipif(
    shutil.which("tesseract") is None and not os.getenv("CI"),
    reason="Tesseract is not installed",
)
def test_real_ocr_keeps_each_value_beside_its_test_name():
    """A value on its own line could be matched to the wrong test."""
    rows = [
        ("Hemoglobin", "13.2", "g/dL"),
        ("Glycated Hemoglobin", "7.4", "%"),
        ("Serum Creatinine", "0.9", "mg/dL"),
        ("Total Cholesterol", "212", "mg/dL"),
    ]
    image = Image.new("L", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    for number, row in enumerate(rows):
        for x, cell in zip((100, 600, 850), row):
            draw.text((x, 150 + 60 * number), cell, fill="black",
                      font=ImageFont.load_default(size=32))
    buffer = io.BytesIO()
    image.save(buffer, "PDF", resolution=150)

    lines = read("scan.pdf", buffer.getvalue()).splitlines()

    for name, value, _ in rows:
        assert any(
            line.startswith(name) and value in line for line in lines
        ), f"{name} {value} not on one line in:\n" + "\n".join(lines)


def upload(client, name="r.txt", data=b"Hemoglobin 14"):
    return client.post("/reports", files={"file": (name, data)})


def test_rejected_file_reaches_the_user_as_a_message(client):
    response = upload(client, "report.docx")
    assert response.status_code == 415
    assert "Upload a PDF" in response.json()["detail"]


def test_missing_key_is_reported_and_the_report_is_kept(client):
    body = upload(client).json()

    assert body["extracted_values"] == []
    assert "OPENAI_API_KEY" in body["extraction_error"]
    # Asking about it gets as far as needing the key, so the report was found
    answer = client.post(
        "/questions", json={"report_id": body["report_id"], "question": "?"}
    )
    assert "OPENAI_API_KEY" in answer.json()["detail"]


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
