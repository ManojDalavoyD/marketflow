import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.core.config import get_settings
from app.db.session import get_db
from app.models.partner import Partner, PartnerLayout
from app.models.user import RoleEnum, User
from app.schemas.partner import (
    PartnerCreate,
    PartnerLayoutCreate,
    PartnerLayoutResponse,
    PartnerResponse,
    PublicPartnerOption,
)
from app.services.audit_service import log_audit_event
from app.services.storage import get_storage_backend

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
