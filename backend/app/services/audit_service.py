from typing import Any

from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import User


def log_audit_event(
    db: Session,
    *,
    actor: User | None,
    action: str,
    entity_type: str,
    entity_id: str | int,
    partner_id: int | None = None,
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    actor_email_override: str | None = None,
    actor_role_override: str | None = None,
) -> AuditLog:
    """Append an immutable audit log entry inside the current DB transaction."""
    entry = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_email=actor.email if actor else (actor_email_override or "system"),
        actor_role=actor.role.value if actor else (actor_role_override or "System"),
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        partner_id=partner_id,
        old_value=old_value,
        new_value=new_value,
    )
    db.add(entry)
    return entry
