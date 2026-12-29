"""Listing, reopening and deleting saved reports."""
from datetime import datetime, timedelta, timezone

from db.engine import SessionLocal
from db.tables import LabResult, Report
from extraction.schema import ExtractedReport, LabValue


def upload(client, name="r.txt"):
    response = client.post("/reports", files={"file": (name, b"Hemoglobin 14")})
    assert response.status_code == 200
    return response.json()


def names(client):
    return [report["filename"] for report in client.get("/reports").json()]


def test_only_your_own_reports_are_listed(new_client):
    mine, other = new_client(), new_client()
    assert names(mine) == []

    upload(mine, "mine.txt")
    upload(other, "theirs.txt")

    assert names(mine) == ["mine.txt"]
    assert names(other) == ["theirs.txt"]


def test_newest_report_comes_first_with_its_upload_time(client):
    old_id = upload(client, "old.txt")["report_id"]
    upload(client, "new.txt")

    with SessionLocal() as session:
        for report in session.query(Report):
            if str(report.report_id) == old_id:
                report.created_at = datetime(2020, 1, 2, tzinfo=timezone.utc)
        session.commit()

    new, old = client.get("/reports").json()
    assert (new["filename"], old["filename"]) == ("new.txt", "old.txt")
    # The time zone must be sent, or browsers read the time as local
    assert old["created_at"] == "2020-01-02T00:00:00Z"
    age = datetime.now(timezone.utc) - datetime.fromisoformat(new["created_at"])
    assert abs(age) < timedelta(minutes=1)
    assert set(new) == {"report_id", "filename", "created_at"}


def test_reopened_report_matches_the_upload(client, main, monkeypatch):
    labs = [
        LabValue(raw_name=name, value=value, unit=unit, normalized_name=None,
                 reference_range="4.0 - 5.6", low_ref=None, high_ref=None)
        for name, value, unit in (
            ("Glycated Hemoglobin", 7.4, "%"), ("Creatinine", 0.9, "mg/dL"),
        )
    ]
    monkeypatch.setattr(
        main.llm, "extract_lab_values", lambda text: ExtractedReport(results=labs)
    )
    uploaded = upload(client)

    statuses = [lab["range_status"] for lab in uploaded["extracted_values"]]
    assert statuses == ["high", "low"]
    assert client.get(f"/reports/{uploaded['report_id']}").json() == uploaded


def test_delete_removes_only_that_report_and_its_labs(client, main, monkeypatch):
    lab = LabValue(raw_name="Hemoglobin", value=14, unit="g/dL",
                   normalized_name=None, reference_range=None,
                   low_ref=None, high_ref=None)
    monkeypatch.setattr(
        main.llm, "extract_lab_values", lambda text: ExtractedReport(results=[lab])
    )
    gone = upload(client, "gone.txt")["report_id"]
    kept = upload(client, "kept.txt")["report_id"]

    assert client.delete(f"/reports/{gone}").status_code == 204

    assert names(client) == ["kept.txt"]
    assert client.get(f"/reports/{gone}").status_code == 404
    assert client.delete(f"/reports/{gone}").status_code == 404
    assert len(client.get(f"/reports/{kept}").json()["extracted_values"]) == 1

    with SessionLocal() as session:
        reports = {str(row.report_id) for row in session.query(Report.report_id)}
        labs = {str(row.report_id) for row in session.query(LabResult.report_id)}
    assert gone not in reports | labs
    assert kept in reports & labs
