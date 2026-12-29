"""Runs the real app and database code. Only the OpenAI calls are faked."""
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from extraction.schema import ExtractedReport, LabValue

ROOT = Path(__file__).resolve().parent.parent
PATIENT = {"age": 50, "sex": "female", "systolic_bp": 118, "diastolic_bp": 76}


def report(*labs):
    return ExtractedReport(results=[
        LabValue(raw_name=name, value=value, unit=unit, normalized_name=None,
                 reference_range=None, low_ref=None, high_ref=None)
        for name, value, unit in labs
    ])


@pytest.fixture(scope="module")
def main():
    command.upgrade(Config(ROOT / "alembic.ini"), "head")
    import main
    return main


@pytest.fixture
def client(main):
    return TestClient(main.app)


def upload(client, main, monkeypatch, *labs):
    monkeypatch.setattr(main.llm, "extract_lab_values", lambda text: report(*labs))
    response = client.post("/reports", files={"file": ("r.txt", b"lab report")})
    assert response.status_code == 200
    return response.json()


def test_upload_then_predict(client, main, monkeypatch):
    scores = []
    for hba1c, glucose in ((5.1, 4.9), (10.5, 14.4)):
        body = upload(
            client, main, monkeypatch,
            ("Glycated Hemoglobin", hba1c, "%"),
            ("Fasting Glucose", glucose, "mmol/L"),
            ("Hemoglobin", 14, "g/dL"),
        )
        assert body["extracted_values"][0]["normalized_name"] == "HbA1c"

        response = client.post(f"/reports/{body['report_id']}/predict", json=PATIENT)
        assert response.status_code == 200
        scores.append(response.json())

    assert scores[0]["diabetes_risk"] < 10 < 80 < scores[1]["diabetes_risk"]
    assert scores[0]["kidney"] is None


def test_kidney_function_is_returned(client, main, monkeypatch):
    body = upload(client, main, monkeypatch, ("Serum Creatinine", 159, "µmol/L"))
    response = client.post(f"/reports/{body['report_id']}/predict", json=PATIENT)
    kidney = response.json()["kidney"]
    assert (kidney["egfr"], kidney["egfr_category"]) == (34, "G3b")
    assert kidney["outside_range"] is True


def test_unusable_labs_are_reported(client, main, monkeypatch):
    body = upload(client, main, monkeypatch, ("Hemoglobin", 14, "bananas"))
    response = client.post(f"/reports/{body['report_id']}/predict", json=PATIENT)
    assert response.json()["unusable_labs"] == ["Hemoglobin"]


@pytest.mark.parametrize("change", [
    {"age": 12},
    {"sex": "unknown"},
    {"diastolic_bp": None},
    {"systolic_bp": 70, "diastolic_bp": 90},
])
def test_bad_patient_details_are_rejected(client, change):
    response = client.post("/reports/x/predict", json={**PATIENT, **change})
    assert response.status_code == 422


def test_bad_report_id(client):
    assert client.post("/reports/x/predict", json=PATIENT).status_code == 400


def test_question_without_openai_key_gives_a_clear_error(client, main, monkeypatch):
    body = upload(client, main, monkeypatch, ("Hemoglobin", 14, "g/dL"))
    response = client.post(
        "/questions", json={"report_id": body["report_id"], "question": "Is this ok?"}
    )
    assert response.status_code == 400
    assert "OPENAI_API_KEY" in response.json()["detail"]
