from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from db.engine import SessionLocal
from db.tables import LabResult, Report

from medpat.schema import ReportSummary
from exceptions.custom_exceptions import (
    DatabaseSaveException,
    InvalidReportIdException,
    ReportNotFoundException,
    AppException,
)


@dataclass(frozen=True)
class StoredReport:
    report_id: str
    filename: str
    text: str


class SQLReportRepository:

    def save(self, user_id: UUID, filename: str, text: str) -> StoredReport:

        try:
            with SessionLocal() as session:

                db_report = Report(
                    user_id=user_id,
                    filename=filename,
                    text=text,
                )

                session.add(db_report)
                session.commit()
                session.refresh(db_report)

                return to_stored_report(db_report)

        except SQLAlchemyError as exc:
            raise DatabaseSaveException() from exc

    def get(self, report_id: str, user_id: UUID) -> StoredReport:
        """Return a report, but only to its owner."""

        try:
            report_uuid = UUID(report_id)

        except ValueError as exc:
            raise InvalidReportIdException() from exc

        try:
            with SessionLocal() as session:

                db_report = session.get(
                    Report,
                    report_uuid,
                )

                # Say "not found" for someone else's report too, so as not to
                # confirm that it exists
                if db_report is None or db_report.user_id != user_id:
                    raise ReportNotFoundException()

                return to_stored_report(db_report)

        except SQLAlchemyError as exc:
            print(exc)
            raise AppException(
                detail="Could not load report from database."
            ) from exc


    def list_for_user(self, user_id: UUID) -> list[ReportSummary]:
        """Return the user's reports, newest first, without their text."""
        with SessionLocal() as session:
            rows = (
                session.query(
                    Report.report_id, Report.filename, Report.created_at
                )
                .filter(Report.user_id == user_id)
                .order_by(Report.created_at.desc())
                .all()
            )

        return [
            ReportSummary(
                report_id=str(row.report_id),
                filename=row.filename,
                created_at=in_utc(row.created_at),
            )
            for row in rows
        ]

    def delete(self, report_id: str) -> None:
        """Permanently delete a report and its lab values.

        Check first that the user owns it.
        """
        report_uuid = UUID(report_id)

        with SessionLocal() as session:
            session.query(LabResult).filter(
                LabResult.report_id == report_uuid
            ).delete()
            session.query(Report).filter(
                Report.report_id == report_uuid
            ).delete()
            session.commit()


def in_utc(moment: datetime) -> datetime:
    """SQLite returns its UTC times without a time zone."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment


def to_stored_report(report: Report) -> StoredReport:

    return StoredReport(
        report_id=str(report.report_id),
        filename=report.filename,
        text=report.text,
    )