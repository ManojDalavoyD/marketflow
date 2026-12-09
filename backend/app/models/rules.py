import enum
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import JSON, Date, DateTime, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class RuleSetStatusEnum(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


class RuleSet(Base):
    """Versioned, effective-dated business rules configuration (never hard-coded)."""

    __tablename__ = "rule_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    partner_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("partners.id"), nullable=True, index=True
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[RuleSetStatusEnum] = mapped_column(
        Enum(RuleSetStatusEnum, name="rule_set_status_enum"),
        nullable=False,
        default=RuleSetStatusEnum.DRAFT,
        index=True,
    )
    config: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    tolerances: Mapped[list["ToleranceRule"]] = relationship(
        back_populates="rule_set",
        cascade="all, delete-orphan",
    )


class ToleranceRule(Base):
    """Configurable warn and stop error-rate thresholds per pipeline step."""

    __tablename__ = "tolerance_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    rule_set_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("rule_sets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_name: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    warn_pct: Mapped[float] = mapped_column(Float, nullable=False)
    stop_pct: Mapped[float] = mapped_column(Float, nullable=False)

    rule_set: Mapped["RuleSet"] = relationship(back_populates="tolerances")
