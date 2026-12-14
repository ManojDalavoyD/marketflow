import enum
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WidgetStatusEnum(str, enum.Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class WidgetExecutionModeEnum(str, enum.Enum):
    BUILTIN = "BUILTIN"
    PYTHON = "PYTHON"
    SQL = "SQL"


class IntakeCheckStatusEnum(str, enum.Enum):
    READY_FOR_INTAKE = "READY_FOR_INTAKE"
    REJECTED = "REJECTED"


class WidgetDefinition(Base):
    """Configurable widget record in the Widget Registry (supports draft/publish & versioning)."""

    __tablename__ = "widget_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(128))
    stage_number: Mapped[int] = mapped_column(Integer, default=1)
    stage_name: Mapped[str] = mapped_column(String(64), default="Intake")
    description: Mapped[str] = mapped_column(Text, default="")
    inputs_summary: Mapped[str] = mapped_column(String(255), default="")
    outputs_summary: Mapped[str] = mapped_column(String(255), default="")
    data_owner: Mapped[str] = mapped_column(String(128), default="MarketFlow Platform")
    execution_mode: Mapped[WidgetExecutionModeEnum] = mapped_column(
        Enum(WidgetExecutionModeEnum), default=WidgetExecutionModeEnum.BUILTIN
    )
    settings_schema_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    default_settings_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    custom_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[WidgetStatusEnum] = mapped_column(
        Enum(WidgetStatusEnum), default=WidgetStatusEnum.DRAFT, index=True
    )
    is_active_default: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class PartnerPipeline(Base):
    """Saved per-partner flowchart pipeline arrangement (ordered widgets + per-node settings)."""

    __tablename__ = "partner_pipelines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    name: Mapped[str] = mapped_column(String(128), default="Default 7-Stage Pipeline")
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[WidgetStatusEnum] = mapped_column(
        Enum(WidgetStatusEnum), default=WidgetStatusEnum.DRAFT, index=True
    )
    nodes_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PartnerCsiFlag(Base):
    """Client Special Instructions (CSI) key-value flags loaded at the start of every run."""

    __tablename__ = "partner_csi_flags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    flag_key: Mapped[str] = mapped_column(String(64), index=True)
    flag_value: Mapped[Any] = mapped_column(JSON, default=None)
    description: Mapped[str] = mapped_column(String(255), default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class IntakeCheck(Base):
    """Pre-pipeline file intake validation record ('File ready for intake' vs rejected)."""

    __tablename__ = "intake_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    campaign_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255))
    configured_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_configured_ready: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    encoding: Mapped[str] = mapped_column(String(32), default="utf-8")
    delimiter: Mapped[str] = mapped_column(String(8), default=",")
    column_count: Mapped[int] = mapped_column(Integer, default=0)
    row_count_preview: Mapped[int] = mapped_column(Integer, default=0)
    detected_headers: Mapped[list[str]] = mapped_column(JSON, default=list)
    sha256_hash: Mapped[str] = mapped_column(String(64), index=True)
    staged_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[IntakeCheckStatusEnum] = mapped_column(Enum(IntakeCheckStatusEnum), index=True)
    message: Mapped[str] = mapped_column(String(512), default="")
    checks_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class MediaOfferLink(Base):
    """Campaign media & offer mapping table used by the Media Link widget."""

    __tablename__ = "media_offer_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    campaign_code: Mapped[str] = mapped_column(String(64), index=True)
    media_code: Mapped[str] = mapped_column(String(64), default="DM_LETTER_A")
    offer_code: Mapped[str] = mapped_column(String(64), default="OFFER_STD")
    package_name: Mapped[str] = mapped_column(String(128), default="Standard Direct Mail Package")


class SeedDecoyAddress(Base):
    """Controlled seed/decoy test addresses injected by the Seed / Decoy QA widget."""

    __tablename__ = "seed_decoy_addresses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    partner_id: Mapped[int | None] = mapped_column(ForeignKey("partners.id"), nullable=True, index=True)
    first_name: Mapped[str] = mapped_column(String(64), default="QA")
    last_name: Mapped[str] = mapped_column(String(64), default="SEED")
    address_line_1: Mapped[str] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(8))
    zip5: Mapped[str] = mapped_column(String(10))
    seed_tag: Mapped[str] = mapped_column(String(64), default="SEED_QA")


class ArchivedVersionRecord(Base):
    """Audit & snapshot table in Company RDS recording archived and deleted versions of pipelines, rulesets, and suppression lists."""

    __tablename__ = "archived_version_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(32), index=True)  # pipeline | rule_set | suppression_list
    entity_id: Mapped[int] = mapped_column(Integer, index=True)
    partner_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    version: Mapped[int] = mapped_column(Integer, default=1)
    action: Mapped[str] = mapped_column(String(24), default="ARCHIVED")  # ARCHIVED | DELETED
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    actor_email: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
