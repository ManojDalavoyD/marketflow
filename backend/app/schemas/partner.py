from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PartnerCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    name: str = Field(min_length=2, max_length=255)
    contact_email: EmailStr | None = None
    s3_landing_prefix: str | None = None
    sftp_folder: str | None = None
    delivery_schedule_cron: str | None = None


class PartnerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    contact_email: EmailStr | None
    s3_landing_prefix: str
    sftp_folder: str | None
    delivery_schedule_cron: str | None
    is_active: bool
    created_at: datetime


class PublicPartnerOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str


class PartnerLayoutCreate(BaseModel):
    name: str = Field(min_length=2, max_length=128)
    file_format: str = Field(default="csv", pattern=r"^(csv|xlsx)$")
    column_map: dict[str, str] = Field(min_length=1)
    mandatory_source_columns: list[str] = Field(default_factory=list)


class PartnerLayoutResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    partner_id: int
    version: int
    name: str
    file_format: str
    column_map: dict[str, str]
    mandatory_source_columns: list[str]
    is_active: bool
    created_at: datetime
