from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.user import RoleEnum, User
from app.schemas.audit import AuditLogResponse

router = APIRouter(prefix="/api/v1/audit-logs", tags=["audit"])


@router.get("", response_model=list[AuditLogResponse])
def list_audit_logs(
    entity_type: str | None = None,
    entity_id: str | None = None,
    action: str | None = None,
    partner_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> list[AuditLog]:
    """Query immutable audit logs (partner-scoped for restricted users)."""
    if partner_id is not None:
        check_partner_access(current_user, partner_id)

    query = db.query(AuditLog)
    allowed_partners = get_accessible_partner_ids(current_user)
    if allowed_partners is not None:
        query = query.filter(AuditLog.partner_id.in_(allowed_partners))
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)
    if entity_id:
        query = query.filter(AuditLog.entity_id == entity_id)
    if action:
        query = query.filter(AuditLog.action == action)
    if partner_id is not None:
        query = query.filter(AuditLog.partner_id == partner_id)

    return query.order_by(AuditLog.id.desc()).offset(offset).limit(limit).all()
