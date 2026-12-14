from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.ingestion import RunSchedule
from app.models.user import RoleEnum, User
from app.services.audit_service import log_audit_event
from app.services.intake_service import poll_all_partners_landing
from app.services.operations_service import (
    cleanup_expired_records,
    execute_retention_purge,
    get_operational_metrics,
)

router = APIRouter(prefix="/api/v1/operations", tags=["operations"])


class RunScheduleCreate(BaseModel):
    partner_id: int
    campaign_code: str = Field(min_length=2, max_length=64)
    product_code: str = Field(default="DEFAULT", min_length=2, max_length=64)
    cron_expr: str = Field(default="0 6 * * 1", min_length=5, max_length=64)


class PurgeRequest(BaseModel):
    retention_days_override: int | None = Field(default=None, ge=0)


@router.get("/health")
def deep_health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verify database connectivity for readiness probes."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


@router.get("/metrics")
def metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> dict[str, Any]:
    """Return operational run and record throughput metrics scoped to caller's partner access."""
    allowed = get_accessible_partner_ids(current_user)
    return get_operational_metrics(db, allowed_partner_ids=allowed)


@router.post("/poll-intake")
def trigger_landing_poll(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> dict[str, int]:
    """Manually or webhook-triggered poll of partner S3 landing prefixes."""
    runs = poll_all_partners_landing(db)
    return {"runs_triggered": len(runs)}


@router.post("/schedules", status_code=status.HTTP_201_CREATED)
def create_run_schedule(
    payload: RunScheduleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> dict[str, Any]:
    """Add a scheduled drop to the campaign run calendar."""
    check_partner_access(current_user, payload.partner_id)
    sched = RunSchedule(
        partner_id=payload.partner_id,
        campaign_code=payload.campaign_code,
        product_code=payload.product_code,
        cron_expr=payload.cron_expr,
    )
    db.add(sched)
    db.flush()
    log_audit_event(
        db,
        actor=current_user,
        action="RUN_SCHEDULE_CREATED",
        entity_type="run_schedule",
        entity_id=sched.id,
        partner_id=payload.partner_id,
        new_value={"campaign_code": sched.campaign_code, "cron_expr": sched.cron_expr},
    )
    db.commit()
    db.refresh(sched)
    return {"id": sched.id, "partner_id": sched.partner_id, "cron_expr": sched.cron_expr}


@router.post("/purge")
def purge_expired_data(
    payload: PurgeRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(RoleEnum.ADMIN)),
) -> dict[str, int]:
    """Admin-only: purge expired raw files & PII while auditing the purge."""
    return execute_retention_purge(
        db,
        actor=admin_user,
        retention_days_override=payload.retention_days_override,
    )


@router.post("/cleanup-expired")
def cleanup_expired_rds_records(
    campaign_grace_days: int = 7,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> dict[str, int]:
    """Delete expired staged intake files and expired campaigns (past end_date + grace days) from RDS."""
    return cleanup_expired_records(
        db,
        actor=current_user,
        campaign_grace_days=campaign_grace_days,
    )
