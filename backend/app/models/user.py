import enum
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RoleEnum(str, enum.Enum):
    """Four enterprise RBAC roles required by Module 9."""

    ADMIN = "Admin"
    DATA_OPS = "Data Operations"
    ANALYST = "Analyst"
    READ_ONLY = "Read-only"


class User(Base):
    """Platform user with role and partner-level isolation scope."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[RoleEnum] = mapped_column(
        Enum(RoleEnum, name="role_enum"),
        nullable=False,
        default=RoleEnum.READ_ONLY,
    )
    # Empty list means global access (for Admin/global ops); non-empty restricts to those partner IDs
    partner_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class AccessRequestStatusEnum(str, enum.Enum):
    """Lifecycle states for user signup / access requests."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class AccessRequest(Base):
    """Pending user access/signup request requiring Admin approval and role assignment."""

    __tablename__ = "access_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    requested_role: Mapped[RoleEnum] = mapped_column(
        Enum(RoleEnum, name="role_enum"),
        nullable=False,
    )
    requested_partner_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[AccessRequestStatusEnum] = mapped_column(
        Enum(AccessRequestStatusEnum, name="access_request_status_enum"),
        nullable=False,
        default=AccessRequestStatusEnum.PENDING,
        index=True,
    )
    assigned_role: Mapped[RoleEnum | None] = mapped_column(
        Enum(RoleEnum, name="role_enum"),
        nullable=True,
    )
    assigned_partner_ids: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    reviewed_by_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
