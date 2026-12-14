import enum
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Date, DateTime, Enum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CampaignStatusEnum(str, enum.Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"


class Campaign(Base):
    """Master direct-mail campaign managing pooled mail volume, budget, holdout, and allowed states."""

    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    campaign_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    partner_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("partners.id"), nullable=True, index=True
    )
    product_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    offer_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    spoken_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_mail_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    budget_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_per_piece_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.65)
    control_holdout_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    allowed_states: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[CampaignStatusEnum] = mapped_column(
        Enum(CampaignStatusEnum, name="campaign_status_enum"),
        nullable=False,
        default=CampaignStatusEnum.ACTIVE,
        index=True,
    )
    created_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class CampaignMailedPool(Base):
    """Pooled final mailable records across all jobs belonging to a Campaign."""

    __tablename__ = "campaign_mailed_pool"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    match_key: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    external_customer_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    std_first_name: Mapped[str] = mapped_column(String(128), nullable=False)
    std_last_name: Mapped[str] = mapped_column(String(128), nullable=False)
    std_address_line_1: Mapped[str] = mapped_column(String(255), nullable=False)
    std_city: Mapped[str] = mapped_column(String(128), nullable=False)
    std_state: Mapped[str] = mapped_column(String(2), nullable=False)
    zip5: Mapped[str] = mapped_column(String(5), nullable=False)
    zip4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    propensity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    decile: Mapped[int | None] = mapped_column(Integer, nullable=True)
    key_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    offer_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    spoken_key: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
