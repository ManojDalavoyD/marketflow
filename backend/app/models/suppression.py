import enum
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SuppressionListTypeEnum(str, enum.Enum):
    DO_NOT_MAIL = "DO_NOT_MAIL"
    DECEASED = "DECEASED"
    EXISTING_CUSTOMER = "EXISTING_CUSTOMER"
    PRIOR_RESPONDER = "PRIOR_RESPONDER"


class SuppressionStatusEnum(str, enum.Enum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


class SuppressionList(Base):
    """Versioned suppression list requiring maker-checker approval before activation."""

    __tablename__ = "suppression_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    list_type: Mapped[SuppressionListTypeEnum] = mapped_column(
        Enum(SuppressionListTypeEnum, name="suppression_list_type_enum"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    product_code: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    source_system: Mapped[str] = mapped_column(String(64), nullable=False, default="MANUAL_CSV")
    status: Mapped[SuppressionStatusEnum] = mapped_column(
        Enum(SuppressionStatusEnum, name="suppression_status_enum"),
        nullable=False,
        default=SuppressionStatusEnum.PENDING_APPROVAL,
        index=True,
    )
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    uploaded_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class AcxiomSuppressionFeed(Base):
    """External vendor (Acxiom / SSA DMF) feed in RDS for DO_NOT_MAIL & DECEASED records."""

    __tablename__ = "acxiom_suppression_feed"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    list_type: Mapped[SuppressionListTypeEnum] = mapped_column(
        Enum(SuppressionListTypeEnum, name="suppression_list_type_enum"),
        nullable=False,
        index=True,
    )
    std_first_name: Mapped[str] = mapped_column(String(128), nullable=False)
    std_last_name: Mapped[str] = mapped_column(String(128), nullable=False)
    std_address_line_1: Mapped[str] = mapped_column(String(255), nullable=False)
    zip5: Mapped[str] = mapped_column(String(5), nullable=False)
    reason_detail: Mapped[str | None] = mapped_column(String(255), nullable=True)


class CrmCustomerFeed(Base):
    """Internal LBG CRM platform table in RDS for EXISTING_CUSTOMER & PRIOR_RESPONDER records."""

    __tablename__ = "crm_customer_feed"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    list_type: Mapped[SuppressionListTypeEnum] = mapped_column(
        Enum(SuppressionListTypeEnum, name="suppression_list_type_enum"),
        nullable=False,
        index=True,
    )
    product_code: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    std_first_name: Mapped[str] = mapped_column(String(128), nullable=False)
    std_last_name: Mapped[str] = mapped_column(String(128), nullable=False)
    std_address_line_1: Mapped[str] = mapped_column(String(255), nullable=False)
    zip5: Mapped[str] = mapped_column(String(5), nullable=False)
    reason_detail: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SuppressionEntry(Base):
    """Individual suppressed person/address record linked to its SuppressionList."""

    __tablename__ = "suppression_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    list_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppression_lists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_key: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    std_first_name: Mapped[str] = mapped_column(String(128), nullable=False)
    std_last_name: Mapped[str] = mapped_column(String(128), nullable=False)
    std_address_line_1: Mapped[str] = mapped_column(String(255), nullable=False)
    zip5: Mapped[str] = mapped_column(String(5), nullable=False)
    reason_detail: Mapped[str | None] = mapped_column(String(255), nullable=True)


class StateProductExclusion(Base):
    """Regulatory exclusion: product_code cannot be mailed in excluded_state."""

    __tablename__ = "state_product_exclusions"
    __table_args__ = (
        UniqueConstraint("product_code", "excluded_state", name="uq_product_excluded_state"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    excluded_state: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
