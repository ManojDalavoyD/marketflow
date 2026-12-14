import enum
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class RunStatusEnum(str, enum.Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    COMPLETED = "COMPLETED"
    REJECTED_AT_INTAKE = "REJECTED_AT_INTAKE"
    REJECTED_BY_REVIEW = "REJECTED_BY_REVIEW"
    FAILED = "FAILED"


class ToleranceStatusEnum(str, enum.Enum):
    OK = "OK"
    WARNING = "WARNING"
    STOP = "STOP"


class Run(Base):
    """Pipeline execution run for a partner file."""

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    partner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("partners.id"), nullable=False, index=True
    )
    campaign_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("campaigns.id"), nullable=True, index=True
    )
    campaign_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    product_code: Mapped[str] = mapped_column(String(64), nullable=False, default="DEFAULT")
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False, default="csv")
    received_date: Mapped[date] = mapped_column(Date, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    raw_storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    mail_output_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    rejects_output_key: Mapped[str | None] = mapped_column(String(512), nullable=True)

    rule_set_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("rule_sets.id"), nullable=True
    )
    pipeline_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    layout_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("partner_layouts.id"), nullable=True
    )
    suppress_existing_customers: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    suppress_prior_responders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    job_suppression_list_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("suppression_lists.id"), nullable=True
    )
    job_suppression_list_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)

    status: Mapped[RunStatusEnum] = mapped_column(
        Enum(RunStatusEnum, name="run_status_enum"),
        nullable=False,
        default=RunStatusEnum.QUEUED,
        index=True,
    )
    current_step: Mapped[str] = mapped_column(String(64), nullable=False, default="intake")
    intake_rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    total_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_mailable: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    step_metrics: Mapped[list["RunStepMetric"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="RunStepMetric.step_order",
    )


class RunStepMetric(Base):
    """Per-step waterfall counts, reason breakdown, tolerance status, and checkpoint key."""

    __tablename__ = "run_step_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_name: Mapped[str] = mapped_column(String(64), nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    in_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    changed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tolerance_status: Mapped[ToleranceStatusEnum] = mapped_column(
        Enum(ToleranceStatusEnum, name="tolerance_status_enum"),
        nullable=False,
        default=ToleranceStatusEnum.OK,
    )
    tolerance_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason_counts: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    checkpoint_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    run: Mapped["Run"] = relationship(back_populates="step_metrics")


class RecordLineage(Base):
    """Record-level audit trail from raw input row through every pipeline step."""

    __tablename__ = "record_lineage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    source_row_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    external_customer_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)

    encrypted_first_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_last_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_address_1: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_dob: Mapped[str | None] = mapped_column(Text, nullable=True)

    city: Mapped[str | None] = mapped_column(String(128), nullable=True)
    state: Mapped[str | None] = mapped_column(String(16), nullable=True)
    zip5: Mapped[str | None] = mapped_column(String(10), nullable=True)
    zip4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    dpv_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ncoa_updated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    final_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    reason_code: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    propensity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    decile: Mapped[int | None] = mapped_column(Integer, nullable=True)
    key_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    step_trail: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
