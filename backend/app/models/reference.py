import enum
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReferenceDatasetTypeEnum(str, enum.Enum):
    ADDRESS_CASS = "ADDRESS_CASS"
    MOVERS_NCOA = "MOVERS_NCOA"


class ReferenceDatasetStatusEnum(str, enum.Enum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


class ReferenceDataset(Base):
    """Versioned metadata for CASS address and NCOA movers reference tables."""

    __tablename__ = "reference_datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_type: Mapped[ReferenceDatasetTypeEnum] = mapped_column(
        Enum(ReferenceDatasetTypeEnum, name="reference_dataset_type_enum"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[ReferenceDatasetStatusEnum] = mapped_column(
        Enum(ReferenceDatasetStatusEnum, name="reference_dataset_status_enum"),
        nullable=False,
        default=ReferenceDatasetStatusEnum.ACTIVE,
        index=True,
    )
    uploaded_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class AddressReference(Base):
    """Simulated USPS CASS/DPV address reference table."""

    __tablename__ = "address_reference"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reference_datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    std_address_line_1: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    std_city: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    std_state: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    zip5: Mapped[str] = mapped_column(String(5), nullable=False, index=True)
    zip4: Mapped[str] = mapped_column(String(4), nullable=False)
    is_multi_unit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    valid_units: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)


class MoversReference(Base):
    """Simulated USPS NCOALink movers reference table."""

    __tablename__ = "movers_reference"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reference_datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    std_first_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    std_last_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    old_std_address: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    old_zip5: Mapped[str] = mapped_column(String(5), nullable=False, index=True)
    new_address_line_1: Mapped[str] = mapped_column(String(255), nullable=False)
    new_city: Mapped[str] = mapped_column(String(128), nullable=False)
    new_state: Mapped[str] = mapped_column(String(2), nullable=False)
    new_zip5: Mapped[str] = mapped_column(String(5), nullable=False)
    new_zip4: Mapped[str] = mapped_column(String(4), nullable=False)
    move_date: Mapped[date] = mapped_column(Date, nullable=False)
