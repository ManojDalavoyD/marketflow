from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.reference import ReferenceDatasetStatusEnum, ReferenceDatasetTypeEnum
from app.models.suppression import SuppressionListTypeEnum, SuppressionStatusEnum


class AddressReferenceItem(BaseModel):
    std_address_line_1: str = Field(min_length=1, max_length=255)
    std_city: str = Field(min_length=1, max_length=128)
    std_state: str = Field(min_length=2, max_length=2)
    zip5: str = Field(pattern=r"^\d{5}$")
    zip4: str = Field(pattern=r"^\d{4}$")
    is_multi_unit: bool = False
    valid_units: list[str] = Field(default_factory=list)


class MoversReferenceItem(BaseModel):
    std_first_name: str = Field(min_length=1, max_length=128)
    std_last_name: str = Field(min_length=1, max_length=128)
    old_std_address: str = Field(min_length=1, max_length=255)
    old_zip5: str = Field(pattern=r"^\d{5}$")
    new_address_line_1: str = Field(min_length=1, max_length=255)
    new_city: str = Field(min_length=1, max_length=128)
    new_state: str = Field(min_length=2, max_length=2)
    new_zip5: str = Field(pattern=r"^\d{5}$")
    new_zip4: str = Field(pattern=r"^\d{4}$")
    move_date: date


class ReferenceDatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_type: ReferenceDatasetTypeEnum
    version: int
    name: str
    record_count: int
    status: ReferenceDatasetStatusEnum
    created_at: datetime


class SuppressionEntryItem(BaseModel):
    std_first_name: str = Field(min_length=1, max_length=128)
    std_last_name: str = Field(min_length=1, max_length=128)
    std_address_line_1: str = Field(min_length=1, max_length=255)
    zip5: str = Field(pattern=r"^\d{5}$")
    reason_detail: str | None = None


class SuppressionListCreate(BaseModel):
    list_type: SuppressionListTypeEnum
    name: str = Field(min_length=2, max_length=128)
    product_code: str | None = Field(default=None, max_length=64)
    entries: list[SuppressionEntryItem] = Field(min_length=1)


class SuppressionListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    list_type: SuppressionListTypeEnum
    version: int
    name: str
    product_code: str | None = None
    source_system: str = "MANUAL_CSV"
    status: SuppressionStatusEnum
    record_count: int
    created_at: datetime


class StateProductExclusionCreate(BaseModel):
    product_code: str = Field(min_length=2, max_length=64)
    excluded_state: str = Field(min_length=2, max_length=2, pattern=r"^[A-Z]{2}$")
    reason: str = Field(min_length=2, max_length=255)
    valid_until: date | None = None


class StateProductExclusionBulkCreate(BaseModel):
    product_code: str = Field(min_length=2, max_length=64)
    excluded_states: list[str] = Field(min_length=1)
    reason: str = Field(min_length=2, max_length=255)
    valid_until: date | None = None


class StateProductExclusionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_code: str
    excluded_state: str
    reason: str
    valid_until: date | None = None
    is_active: bool
    created_at: datetime
