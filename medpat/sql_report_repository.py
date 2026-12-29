from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from db.engine import SessionLocal
from db.tables import Report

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


def to_stored_report(report: Report) -> StoredReport:

    return StoredReport(
        report_id=str(report.report_id),
        filename=report.filename,
        text=report.text,
    )