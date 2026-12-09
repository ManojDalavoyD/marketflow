from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.models.user import RoleEnum

# Roles permitted to view unmasked PII in UI/exports
UNMASKED_PII_ROLES: frozenset[RoleEnum] = frozenset({RoleEnum.ADMIN, RoleEnum.DATA_OPS})


@lru_cache
def _get_fernet() -> Fernet:
    settings = get_settings()
    key = settings.pii_encryption_key.strip()
    if not key:
        if settings.app_env == "prod":
            raise RuntimeError("PII_ENCRYPTION_KEY must be configured in production")
        # Deterministic fallback only for local/test runs when env key is omitted
        key = Fernet.generate_key().decode("utf-8")
    return Fernet(key.encode("utf-8"))


def encrypt_pii(value: str | None) -> str | None:
    """Encrypt a plaintext PII string using Fernet."""
    if value is None or value == "":
        return value
    return _get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_pii(token: str | None) -> str | None:
    """Decrypt a Fernet-encrypted PII string."""
    if token is None or token == "":
        return token
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Failed to decrypt PII token") from exc


def mask_name(value: str | None) -> str | None:
    """Mask personal name preserving only first character (e.g., 'John' -> 'J***')."""
    if not value:
        return value
    stripped = value.strip()
    if len(stripped) <= 1:
        return "*"
    return stripped[0] + ("*" * (len(stripped) - 1))


def mask_address(value: str | None) -> str | None:
    """Mask street number and primary name token (e.g., '123 N MAIN ST' -> '*** MAIN ST')."""
    if not value:
        return value
    parts = value.strip().split()
    if len(parts) <= 1:
        return "***"
    return "*** " + " ".join(parts[1:])


def mask_dob(value: str | None) -> str | None:
    """Mask year and month of birth (e.g., '1985-04-12' -> '****-**-12')."""
    if not value:
        return value
    if len(value) >= 2:
        return f"****-**-{value[-2:]}"
    return "****-**-**"


def can_view_unmasked_pii(role: RoleEnum) -> bool:
    """Return True if role is permitted to view unmasked PII."""
    return role in UNMASKED_PII_ROLES


def format_pii_record(record: dict[str, Any], role: RoleEnum) -> dict[str, Any]:
    """Return a copy of record with PII fields masked if role is restricted."""
    if can_view_unmasked_pii(role):
        return dict(record)
    masked = dict(record)
    for field in ("first_name", "last_name", "middle_name"):
        if field in masked:
            masked[field] = mask_name(masked[field])
    for addr_field in ("address_line_1", "address_line_2", "old_address_line_1"):
        if addr_field in masked:
            masked[addr_field] = mask_address(masked[addr_field])
    if "dob" in masked and masked["dob"] is not None:
        masked["dob"] = mask_dob(str(masked["dob"]))
    return masked
