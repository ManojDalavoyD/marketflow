import enum
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ApprovalTypeEnum(str, enum.Enum):
    """Sensitive actions requiring maker-checker second-person approval."""

    RULE_CHANGE = "RULE_CHANGE"
    TOLERANCE_CHANGE = "TOLERANCE_CHANGE"
    SUPPRESSION_UPLOAD = "SUPPRESSION_UPLOAD"
    STOPPED_RUN_OVERRIDE = "STOPPED_RUN_OVERRIDE"


class ApprovalStatusEnum(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ApprovalRequest(Base):
    """Maker-checker approval request; maker_user_id cannot equal checker_user_id."""

    __tablename__ = "approval_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    request_type: Mapped[ApprovalTypeEnum] = mapped_column(
        Enum(ApprovalTypeEnum, name="approval_type_enum"),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    partner_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[ApprovalStatusEnum] = mapped_column(
        Enum(ApprovalStatusEnum, name="approval_status_enum"),
        nullable=False,
        default=ApprovalStatusEnum.PENDING,
        index=True,
    )
    maker_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    maker_email: Mapped[str] = mapped_column(String(255), nullable=False)
    maker_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    checker_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    checker_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    checker_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
