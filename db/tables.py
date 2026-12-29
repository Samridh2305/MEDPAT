import uuid

from sqlalchemy import (
    Column,
    Text,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.sql import func

from db.engine import Base


class User(Base):
    __tablename__ = "users"

    user_id = Column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    # Stored in lower case
    email = Column(
        String(254),
        nullable=False
    )

    password_hash = Column(
        String(255),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
    )


class UserSession(Base):
    """A signed-in browser. Holds a hash of its cookie, never the cookie."""
    __tablename__ = "user_sessions"

    token_hash = Column(
        String(64),
        primary_key=True
    )

    user_id = Column(
        Uuid,
        ForeignKey("users.user_id"),
        nullable=False
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )


class Report(Base):
    __tablename__ = "reports"

    report_id = Column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    # Empty only for reports saved before accounts existed
    user_id = Column(
        Uuid,
        ForeignKey("users.user_id", name="fk_reports_user_id"),
        nullable=True,
        index=True
    )

    filename = Column(
        String(255),
        nullable=False
    )

    text = Column(
        Text,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class LabResult(Base):
    __tablename__ = "lab_results"

    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    report_id = Column(
        Uuid,
        ForeignKey("reports.report_id"),
        nullable=False
    )

    raw_name = Column(
        String(255),
        nullable=False
    )

    normalized_name = Column(
        String(255),
        nullable=True
    )

    value = Column(
        Float,
        nullable=True
    )

    unit = Column(
        String(50),
        nullable=True
    )

    reference_range = Column(
        String(100),
        nullable=True
    )

    low_ref = Column(
        Float,
        nullable=True
    )

    high_ref = Column(
        Float,
        nullable=True
    )

    confidence = Column(
        Float,
        nullable=False,
        default=0.0
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
