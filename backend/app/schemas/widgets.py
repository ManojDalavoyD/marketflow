from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.widgets import IntakeCheckStatusEnum, WidgetExecutionModeEnum, WidgetStatusEnum


class WidgetSettingField(BaseModel):
    key: str
    label: str
    field_type: str = "text"  # text | number | boolean | select | list
    options: list[str] = Field(default_factory=list)
    help_text: str = ""


class WidgetCreateRequest(BaseModel):
    key: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=128)
    stage_number: int = Field(ge=1, le=7)
    stage_name: str = Field(min_length=2, max_length=64)
    description: str = ""
    inputs_summary: str = ""
    outputs_summary: str = ""
    data_owner: str = "MarketFlow Platform"
    execution_mode: WidgetExecutionModeEnum = WidgetExecutionModeEnum.BUILTIN
    settings_schema_json: list[dict[str, Any]] = Field(default_factory=list)
    default_settings_json: dict[str, Any] = Field(default_factory=dict)
    custom_code: str | None = None
    is_active_default: bool = True


class WidgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    name: str
    stage_number: int
    stage_name: str
    description: str
    inputs_summary: str
    outputs_summary: str
    data_owner: str
    execution_mode: WidgetExecutionModeEnum
    settings_schema_json: list[dict[str, Any]]
    default_settings_json: dict[str, Any]
    custom_code: str | None
    version: int
    status: WidgetStatusEnum
    is_active_default: bool
    created_at: datetime


class PipelineNode(BaseModel):
    node_id: str
    widget_key: str
    enabled: bool = True
    order: int
    settings_override: dict[str, Any] = Field(default_factory=dict)


class PartnerPipelineCreate(BaseModel):
    partner_id: int
    name: str = Field(default="Custom Partner Pipeline", min_length=2, max_length=128)
    nodes_json: list[PipelineNode]


class PartnerPipelineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    partner_id: int
    name: str
    version: int
    status: WidgetStatusEnum
    nodes_json: list[dict[str, Any]]
    created_at: datetime
    published_at: datetime | None


class CsiFlagItem(BaseModel):
    flag_key: str = Field(min_length=2, max_length=64)
    flag_value: Any
    description: str = ""


class CsiFlagsUpdateRequest(BaseModel):
    flags: list[CsiFlagItem]


class PartnerCsiFlagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    partner_id: int
    flag_key: str
    flag_value: Any
    description: str
    version: int
    updated_at: datetime


class IntakeCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    partner_id: int
    campaign_code: str | None = None
    file_name: str
    configured_name: str | None = None
    expires_at: datetime | None = None
    is_configured_ready: bool = True
    file_size_bytes: int
    encoding: str
    delimiter: str
    column_count: int
    row_count_preview: int
    detected_headers: list[str]
    sha256_hash: str
    staged_storage_key: str | None = None
    status: IntakeCheckStatusEnum
    message: str
    checks_json: list[dict[str, Any]]
    created_at: datetime


class IntakeConfigureRequest(BaseModel):
    configured_name: str = Field(min_length=1, max_length=128)
    valid_hours: int | None = Field(default=None, ge=1, le=2160)
    campaign_code: str | None = None
    is_configured_ready: bool = True


class WidgetCodeValidateRequest(BaseModel):
    execution_mode: WidgetExecutionModeEnum
    code: str = Field(min_length=1)
    stage_number: int = Field(default=5, ge=1, le=7)


class WidgetCodeValidateResponse(BaseModel):
    valid: bool
    execution_mode: WidgetExecutionModeEnum
    runtime_target: str
    message: str
    warnings: list[str] = Field(default_factory=list)
