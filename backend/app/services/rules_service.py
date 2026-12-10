from datetime import date
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.approval import ApprovalTypeEnum
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule
from app.models.user import User
from app.schemas.rules import RuleSetCreate
from app.services.approval_service import create_approval_request
from app.services.audit_service import log_audit_event

DEFAULT_RULE_CONFIG: dict[str, Any] = {
    "validation": {
        "required_fields": ["first_name", "last_name", "address_line_1", "city", "state", "zip"],
        "min_age": 18,
        "max_age": 85,
        "junk_tokens": ["TEST", "N/A", "UNKNOWN", "DUMMY", "NONE", "XXX"],
    },
    "postal": {
        "ncoa_move_window_months": 48,
        "reject_missing_unit": False,
    },
    "deduplication": {
        "level": "household",
        "match_key_preset": "strict",
        "match_key": ["std_last_name", "std_first_name", "std_address_line_1", "zip9"],
        "survivorship": "most_recent_then_most_complete",
    },
    "suppression": {
        "state_product_exclusions": {},
    },
    "selection": {
        "max_mail_quantity": None,
        "control_holdout_pct": 0.0,
        "scoring_weights": {"dpv_confirmed": 40, "age_prime": 30, "ncoa_stable": 20, "base": 10},
    },
}


def create_rule_set(
    db: Session,
    *,
    payload: RuleSetCreate,
    creator: User,
) -> RuleSet:
    """Create a new versioned RuleSet (with tolerances) and optionally submit for approval."""
    max_ver = (
        db.query(func.max(RuleSet.version))
        .filter(RuleSet.partner_id == payload.partner_id)
        .scalar()
        or 0
    )
    merged_config = {
        key: (
            {**DEFAULT_RULE_CONFIG[key], **payload.config[key]}
            if isinstance(DEFAULT_RULE_CONFIG.get(key), dict) and isinstance(payload.config.get(key), dict)
            else payload.config.get(key, DEFAULT_RULE_CONFIG[key])
        )
        for key in DEFAULT_RULE_CONFIG
    }
    for extra_key, extra_val in payload.config.items():
        if extra_key not in merged_config:
            merged_config[extra_key] = extra_val
    rule_set = RuleSet(
        version=max_ver + 1,
        name=payload.name,
        partner_id=payload.partner_id,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        status=(
            RuleSetStatusEnum.PENDING_APPROVAL
            if payload.submit_for_approval
            else RuleSetStatusEnum.DRAFT
        ),
        config=merged_config,
        created_by_user_id=creator.id,
    )
    for tol in payload.tolerances:
        rule_set.tolerances.append(
            ToleranceRule(
                step_name=tol.step_name,
                metric_name=tol.metric_name,
                warn_pct=tol.warn_pct,
                stop_pct=tol.stop_pct,
            )
        )

    db.add(rule_set)
    db.flush()

    log_audit_event(
        db,
        actor=creator,
        action="RULE_SET_CREATED",
        entity_type="rule_set",
        entity_id=rule_set.id,
        partner_id=rule_set.partner_id,
        new_value={"version": rule_set.version, "name": rule_set.name, "status": rule_set.status.value},
    )

    if payload.submit_for_approval:
        create_approval_request(
            db,
            maker=creator,
            request_type=ApprovalTypeEnum.RULE_CHANGE,
            entity_type="rule_set",
            entity_id=rule_set.id,
            partner_id=rule_set.partner_id,
            payload={"version": rule_set.version, "name": rule_set.name},
            comment=f"Submit RuleSet v{rule_set.version} ({rule_set.name}) for activation",
        )
    else:
        db.commit()

    db.refresh(rule_set)
    return rule_set


def activate_rule_set(db: Session, *, rule_set_id: int, actor: User | None) -> RuleSet:
    """Activate an approved RuleSet and archive previously active sets for the same scope."""
    rule_set = db.query(RuleSet).filter(RuleSet.id == rule_set_id).first()
    if rule_set is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="RuleSet not found")

    prior_active = (
        db.query(RuleSet)
        .filter(
            RuleSet.partner_id == rule_set.partner_id,
            RuleSet.status == RuleSetStatusEnum.ACTIVE,
            RuleSet.id != rule_set.id,
        )
        .all()
    )
    for prior in prior_active:
        prior.status = RuleSetStatusEnum.ARCHIVED

    old_status = rule_set.status.value
    rule_set.status = RuleSetStatusEnum.ACTIVE
    log_audit_event(
        db,
        actor=actor,
        action="RULE_SET_ACTIVATED",
        entity_type="rule_set",
        entity_id=rule_set.id,
        partner_id=rule_set.partner_id,
        old_value={"status": old_status},
        new_value={"status": RuleSetStatusEnum.ACTIVE.value, "version": rule_set.version},
    )
    db.flush()
    return rule_set


def resolve_effective_rule_set(
    db: Session,
    *,
    partner_id: int | None,
    as_of_date: date | None = None,
) -> RuleSet | None:
    """Resolve the active RuleSet for partner_id (falling back to global) on as_of_date."""
    target_date = as_of_date or date.today()
    for scope_partner_id in ([partner_id, None] if partner_id is not None else [None]):
        rs = (
            db.query(RuleSet)
            .options(joinedload(RuleSet.tolerances))
            .filter(
                RuleSet.partner_id == scope_partner_id,
                RuleSet.status == RuleSetStatusEnum.ACTIVE,
                RuleSet.effective_from <= target_date,
                (RuleSet.effective_to.is_(None)) | (RuleSet.effective_to >= target_date),
            )
            .order_by(RuleSet.version.desc())
            .first()
        )
        if rs is not None:
            return rs
    return None
