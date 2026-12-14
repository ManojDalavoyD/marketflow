import logging

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.core.config import get_settings
from app.db.session import get_db
from app.models.campaign import Campaign, CampaignStatusEnum
from app.models.partner import Partner, PartnerLayout
from app.models.run import Run
from app.models.user import RoleEnum, User
from app.models.widgets import IntakeCheck, IntakeCheckStatusEnum
from app.schemas.partner import (
    PartnerCreate,
    PartnerLayoutCreate,
    PartnerLayoutResponse,
    PartnerResponse,
    PublicPartnerOption,
)
from app.services.audit_service import log_audit_event
from app.services.intake_service import poll_s3_landing_for_partner
from app.services.storage import get_storage_backend
from app.services.widget_service import get_effective_pipeline_for_partner

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/partners", tags=["partners"])


@router.post("", response_model=PartnerResponse, status_code=status.HTTP_201_CREATED)
def create_partner(
    payload: PartnerCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(RoleEnum.ADMIN)),
) -> Partner:
    """Admin-only: onboard a new partner bank/credit union."""
    if db.query(Partner).filter(Partner.code == payload.code).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Partner with code '{payload.code}' already exists",
        )
    s3_prefix = payload.s3_landing_prefix or f"partners/{payload.code.lower()}/inbox/"
    if not s3_prefix.endswith("/"):
        s3_prefix = f"{s3_prefix}/"
    partner = Partner(
        code=payload.code,
        name=payload.name,
        contact_email=payload.contact_email,
        s3_landing_prefix=s3_prefix,
        sftp_folder=payload.sftp_folder or f"/inbox/{payload.code.lower()}",
        delivery_schedule_cron=payload.delivery_schedule_cron,
    )
    db.add(partner)
    db.flush()

    try:
        settings = get_settings()
        get_storage_backend().put_bytes(
            settings.s3_bucket_landing,
            s3_prefix,
            b"",
            "application/x-directory",
        )
    except Exception as exc:
        logger.warning("Could not auto-create landing prefix %s: %s", s3_prefix, exc)
    log_audit_event(
        db,
        actor=admin_user,
        action="PARTNER_ONBOARDED",
        entity_type="partner",
        entity_id=partner.id,
        partner_id=partner.id,
        new_value={"code": partner.code, "name": partner.name, "s3_prefix": partner.s3_landing_prefix},
    )
    db.commit()
    db.refresh(partner)
    return partner


@router.get("/public", response_model=list[PublicPartnerOption])
def list_public_active_partners(db: Session = Depends(get_db)) -> list[Partner]:
    """Public signup helper: return active partner IDs, codes, and names (no sensitive metadata)."""
    return (
        db.query(Partner)
        .filter(Partner.is_active.is_(True))
        .order_by(Partner.name, Partner.id)
        .all()
    )


@router.get("", response_model=list[PartnerResponse])
def list_partners(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[Partner]:
    """List partners accessible to the current user."""
    query = db.query(Partner)
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        query = query.filter(Partner.id.in_(allowed))
    return query.order_by(Partner.id).all()


@router.post(
    "/{partner_id}/layouts",
    response_model=PartnerLayoutResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_partner_layout(
    partner_id: int,
    payload: PartnerLayoutCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> PartnerLayout:
    """Save a new versioned column layout map for a partner."""
    check_partner_access(current_user, partner_id)
    partner = db.query(Partner).filter(Partner.id == partner_id).first()
    if partner is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Partner not found")

    # Deactivate prior active layouts for this partner
    db.query(PartnerLayout).filter(
        PartnerLayout.partner_id == partner_id,
        PartnerLayout.is_active.is_(True),
    ).update({"is_active": False})

    max_ver = (
        db.query(func.max(PartnerLayout.version))
        .filter(PartnerLayout.partner_id == partner_id)
        .scalar()
        or 0
    )
    layout = PartnerLayout(
        partner_id=partner_id,
        version=max_ver + 1,
        name=payload.name,
        file_format=payload.file_format,
        column_map=payload.column_map,
        mandatory_source_columns=payload.mandatory_source_columns,
        is_active=True,
        created_by_user_id=current_user.id,
    )
    db.add(layout)
    db.flush()
    from app.services.widget_service import recheck_incomplete_intakes_for_partner

    recheck_incomplete_intakes_for_partner(db, partner_id)
    log_audit_event(
        db,
        actor=current_user,
        action="PARTNER_LAYOUT_CREATED",
        entity_type="partner_layout",
        entity_id=layout.id,
        partner_id=partner_id,
        new_value={"version": layout.version, "name": layout.name, "file_format": layout.file_format},
    )
    db.commit()
    db.refresh(layout)
    return layout


@router.get("/{partner_id}/layouts", response_model=list[PartnerLayoutResponse])
def list_partner_layouts(
    partner_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[PartnerLayout]:
    """List saved layout maps for a partner."""
    check_partner_access(current_user, partner_id)
    return (
        db.query(PartnerLayout)
        .filter(PartnerLayout.partner_id == partner_id)
        .order_by(PartnerLayout.version.desc())
        .all()
    )


@router.get("/pipeline-hub")
def get_bank_pipeline_hub(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> dict[str, object]:
    """Return every accessible bank with its active RDS pipeline, layout, campaign, and S3 auto-run status."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    cutoff_date = date.today() - timedelta(days=7)

    q = db.query(Partner).filter(Partner.is_active.is_(True))
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        q = q.filter(Partner.id.in_(allowed))
    partners = q.order_by(Partner.id).all()

    banks: list[dict[str, object]] = []
    for p in partners:
        pipe = get_effective_pipeline_for_partner(db, p.id)
        layout = (
            db.query(PartnerLayout)
            .filter(PartnerLayout.partner_id == p.id, PartnerLayout.is_active.is_(True))
            .order_by(PartnerLayout.version.desc())
            .first()
        )
        campaign = (
            db.query(Campaign)
            .filter(Campaign.partner_id == p.id, Campaign.status == CampaignStatusEnum.ACTIVE)
            .order_by(Campaign.id.desc())
            .first()
        )
        staged_ready_count = (
            db.query(func.count(IntakeCheck.id))
            .filter(
                IntakeCheck.partner_id == p.id,
                IntakeCheck.status == IntakeCheckStatusEnum.READY_FOR_INTAKE,
                IntakeCheck.is_configured_ready.is_(True),
                (IntakeCheck.expires_at.is_(None)) | (IntakeCheck.expires_at > now),
            )
            .scalar()
            or 0
        )
        last_run = (
            db.query(Run)
            .filter(Run.partner_id == p.id)
            .order_by(Run.id.desc())
            .first()
        )
        total_runs = db.query(func.count(Run.id)).filter(Run.partner_id == p.id).scalar() or 0
        enabled_nodes = [n for n in (pipe.nodes_json or []) if n.get("enabled", True)] if pipe else []

        banks.append(
            {
                "partner_id": p.id,
                "code": p.code,
                "name": p.name,
                "s3_landing_bucket": settings.s3_bucket_landing,
                "s3_landing_prefix": p.s3_landing_prefix,
                "delivery_schedule_cron": p.delivery_schedule_cron,
                "active_pipeline": (
                    {
                        "id": pipe.id,
                        "name": pipe.name,
                        "version": pipe.version,
                        "status": pipe.status.value,
                        "active_steps_count": len(enabled_nodes),
                        "is_global_fallback": pipe.partner_id is None,
                    }
                    if pipe
                    else None
                ),
                "active_layout": (
                    {
                        "id": layout.id,
                        "name": layout.name,
                        "version": layout.version,
                        "column_count": len(layout.column_map or {}),
                    }
                    if layout
                    else None
                ),
                "active_campaign": (
                    {
                        "id": campaign.id,
                        "campaign_code": campaign.campaign_code,
                        "name": campaign.name,
                        "product_code": campaign.product_code,
                        "end_date": campaign.end_date.isoformat() if campaign.end_date else None,
                    }
                    if campaign
                    else None
                ),
                "staged_ready_count": int(staged_ready_count),
                "total_runs": int(total_runs),
                "last_run": (
                    {
                        "id": last_run.id,
                        "status": last_run.status.value,
                        "campaign_code": last_run.campaign_code,
                        "total_in": last_run.total_in,
                        "total_mailable": last_run.total_mailable,
                        "created_at": last_run.created_at.isoformat(),
                    }
                    if last_run
                    else None
                ),
            }
        )

    expired_intake_count = (
        db.query(func.count(IntakeCheck.id))
        .filter(IntakeCheck.expires_at.is_not(None), IntakeCheck.expires_at < now)
        .scalar()
        or 0
    )
    expired_campaign_count = (
        db.query(func.count(Campaign.id))
        .filter(Campaign.end_date.is_not(None), Campaign.end_date < cutoff_date)
        .scalar()
        or 0
    )
    return {
        "banks": banks,
        "expired_intake_count": int(expired_intake_count),
        "expired_campaign_count": int(expired_campaign_count),
    }


@router.post("/{partner_id}/s3-auto-run")
def trigger_partner_s3_auto_run(
    partner_id: int,
    campaign_code: str | None = Query(default=None),
    product_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> dict[str, object]:
    """Poll this partner bank's S3 landing prefix and run new files through its active RDS pipeline."""
    check_partner_access(current_user, partner_id)
    partner = db.query(Partner).filter(Partner.id == partner_id, Partner.is_active.is_(True)).first()
    if partner is None:
        raise HTTPException(status_code=404, detail="Partner not found")
    runs = poll_s3_landing_for_partner(
        db,
        partner=partner,
        campaign_code=campaign_code or "AUTO_WEEKLY",
        product_code=product_code or "DEFAULT",
    )
    log_audit_event(
        db,
        actor=current_user,
        action="PARTNER_S3_AUTO_RUN",
        entity_type="partner",
        entity_id=partner.id,
        partner_id=partner.id,
        new_value={"runs_triggered": len(runs), "run_ids": [r.id for r in runs]},
    )
    db.commit()
    return {
        "partner_id": partner.id,
        "partner_code": partner.code,
        "runs_triggered": len(runs),
        "run_ids": [r.id for r in runs],
    }
