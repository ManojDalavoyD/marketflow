from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.approval import ApprovalStatusEnum, ApprovalTypeEnum


class ApprovalCreate(BaseModel):
    request_type: ApprovalTypeEnum
    entity_type: str = Field(min_length=1, max_length=100)
    entity_id: str = Field(min_length=1, max_length=128)
    partner_id: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    comment: str | None = None


class ApprovalDecision(BaseModel):
    approve: bool
    comment: str | None = None


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_type: ApprovalTypeEnum
    entity_type: str
    entity_id: str
    partner_id: int | None
    payload: dict[str, Any]
    status: ApprovalStatusEnum
    maker_user_id: int
    maker_email: str
    maker_comment: str | None
    checker_user_id: int | None
    checker_email: str | None
    checker_comment: str | None
    created_at: datetime
    decided_at: datetime | None
