from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import AccessRequestStatusEnum, RoleEnum


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: RoleEnum
    partner_ids: list[int] = Field(default_factory=list)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    role: RoleEnum | None = None
    partner_ids: list[int] | None = None
    is_active: bool | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: RoleEnum
    partner_ids: list[int]
    is_active: bool


class AccessRequestCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    requested_role: RoleEnum
    requested_partner_ids: list[int] = Field(default_factory=list)
    justification: str = Field(min_length=5, max_length=1000)


class AccessRequestDecision(BaseModel):
    approve: bool
    assigned_role: RoleEnum | None = None
    assigned_partner_ids: list[int] | None = None
    comment: str | None = Field(default=None, max_length=1000)


class AccessRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    requested_role: RoleEnum
    requested_partner_ids: list[int]
    justification: str
    status: AccessRequestStatusEnum
    assigned_role: RoleEnum | None
    assigned_partner_ids: list[int] | None
    reviewed_by_email: str | None
    review_comment: str | None
    created_at: datetime
    reviewed_at: datetime | None
