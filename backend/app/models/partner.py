from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Partner(Base):
    """Partner bank or credit union sending prospect files to MarketFlow."""

    __tablename__ = "partners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    s3_landing_prefix: Mapped[str] = mapped_column(String(255), nullable=False)
    sftp_folder: Mapped[str | None] = mapped_column(String(255), nullable=True)
    delivery_schedule_cron: Mapped[str | None] = mapped_column(String(64), nullable=True)
    default_pipeline_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    layouts: Mapped[list["PartnerLayout"]] = relationship(
        back_populates="partner",
        cascade="all, delete-orphan",
    )


class PartnerLayout(Base):
    """Saved, versioned mapping from partner source columns to MarketFlow canonical fields."""

    __tablename__ = "partner_layouts"
    __table_args__ = (
        UniqueConstraint("partner_id", "version", name="uq_partner_layout_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    partner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("partners.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False, default="csv")
    # Mapping: { "PARTNER_COL": "standard_field" }
    column_map: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    mandatory_source_columns: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    partner: Mapped["Partner"] = relationship(back_populates="layouts")
