import enum
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DbmVerificationStatusEnum(str, enum.Enum):
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED = "VERIFIED"
    FLAGGED = "FLAGGED"


class DbmJobReport(Base):
    """Dedicated DBM Team job report with stage breakdown, AI conversion forecast, and verification state."""

    __tablename__ = "dbm_job_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    partner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("partners.id"), nullable=False, index=True
    )
    partner_code: Mapped[str] = mapped_column(String(64), nullable=False)
    campaign_code: Mapped[str] = mapped_column(String(64), nullable=False)
    job_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)

    total_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_mailable: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    stage_breakdown: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    ai_conversion_summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    email_dispatched: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    verification_status: Mapped[DbmVerificationStatusEnum] = mapped_column(
        Enum(DbmVerificationStatusEnum, name="dbm_verification_status_enum"),
        nullable=False,
        default=DbmVerificationStatusEnum.PENDING_VERIFICATION,
        index=True,
    )
    verified_by_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
