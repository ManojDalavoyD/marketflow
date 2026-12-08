from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.rules import RuleSet
from app.models.user import RoleEnum, User
from app.schemas.rules import RuleSetCreate, RuleSetResponse
from app.services.rules_service import create_rule_set, resolve_effective_rule_set
from app.services.sandbox_service import run_rules_sandbox

router = APIRouter(prefix="/api/v1/rules", tags=["rules"])


class SandboxRequest(BaseModel):
    run_id: int
    draft_config: dict[str, Any] | None = None
    draft_tolerances: list[dict[str, Any]] | None = None


@router.post("/rule-sets", response_model=RuleSetResponse, status_code=status.HTTP_201_CREATED)
def create_versioned_rule_set(
    payload: RuleSetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> RuleSet:
    """Create a versioned RuleSet + tolerances (submits for maker-checker approval by default)."""
    check_partner_access(current_user, payload.partner_id)
    return create_rule_set(db, payload=payload, creator=current_user)


@router.get("/rule-sets", response_model=list[RuleSetResponse])
def list_rule_sets(
    partner_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[RuleSet]:
    """List rule set versions (partner-scoped)."""
    if partner_id is not None:
        check_partner_access(current_user, partner_id)
    query = db.query(RuleSet).options(joinedload(RuleSet.tolerances))
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        query = query.filter((RuleSet.partner_id.is_(None)) | (RuleSet.partner_id.in_(allowed)))
    if partner_id is not None:
        query = query.filter(RuleSet.partner_id == partner_id)
    return query.order_by(RuleSet.id.desc()).all()


@router.get("/effective", response_model=RuleSetResponse)
def get_effective_rules(
    partner_id: int | None = None,
    as_of_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> RuleSet:
    """Resolve the exact active RuleSet + tolerances for a partner and date."""
    if partner_id is not None:
        check_partner_access(current_user, partner_id)
    rs = resolve_effective_rule_set(db, partner_id=partner_id, as_of_date=as_of_date)
    if rs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active RuleSet found for the requested partner/date",
        )
    return rs


@router.post("/sandbox")
def execute_rules_sandbox(
    payload: SandboxRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> dict[str, Any]:
    """Dry-run draft rules/tolerances against a past run without modifying production data."""
    from app.models.run import Run

    target = db.query(Run).filter(Run.id == payload.run_id).first()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    check_partner_access(current_user, target.partner_id)
    return run_rules_sandbox(
        db,
        run_id=payload.run_id,
        draft_config=payload.draft_config,
        draft_tolerances=payload.draft_tolerances,
    )
