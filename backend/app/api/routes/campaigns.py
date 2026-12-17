import io

import polars as pl
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_accessible_partner_ids, require_roles
from app.core.pii import format_pii_record
from app.db.session import get_db
from app.models.campaign import Campaign, CampaignMailedPool
from app.models.run import Run
from app.models.user import RoleEnum, User
from app.schemas.campaign import CampaignCreate, CampaignResponse, CampaignStatusUpdate
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/v1/campaigns", tags=["campaigns"])


def _build_campaign_response(db: Session, camp: Campaign) -> CampaignResponse:
    run_count = db.query(func.count(Run.id)).filter(Run.campaign_id == camp.id).scalar() or 0
    mailed_count = (
        db.query(func.count(CampaignMailedPool.id))
        .filter(CampaignMailedPool.campaign_id == camp.id)
        .scalar()
        or 0
    )
    remaining = (
        max(0, camp.target_mail_volume - mailed_count)
        if camp.target_mail_volume is not None
        else None
    )
    return CampaignResponse(
        id=camp.id,
        campaign_code=camp.campaign_code,
        name=camp.name,
        partner_id=camp.partner_id,
        product_code=camp.product_code,
        offer_code=camp.offer_code or f"OFR_{camp.product_code[:6]}_{camp.campaign_code}"[:64],
        spoken_key=camp.spoken_key or f"SPK_{camp.campaign_code}"[:64],
        start_date=camp.start_date,
        end_date=camp.end_date,
        target_mail_volume=camp.target_mail_volume,
        budget_usd=camp.budget_usd,
        cost_per_piece_usd=camp.cost_per_piece_usd,
        control_holdout_pct=camp.control_holdout_pct,
        allowed_states=camp.allowed_states or [],
        status=camp.status,
        created_at=camp.created_at,
        run_count=run_count,
        mailed_count=mailed_count,
        remaining_volume=remaining,
        estimated_spend_usd=round(mailed_count * camp.cost_per_piece_usd, 2),
    )


@router.get("", response_model=list[CampaignResponse])
def list_campaigns(
    partner_id: int | None = None,
    active_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[CampaignResponse]:
    """List managed campaigns with live pooled mail counts, remaining caps, and spend."""
    q = db.query(Campaign).order_by(Campaign.id.desc())
    accessible = get_accessible_partner_ids(current_user)
    if accessible is not None:
        q = q.filter((Campaign.partner_id.is_(None)) | (Campaign.partner_id.in_(accessible)))
    if partner_id is not None:
        q = q.filter((Campaign.partner_id.is_(None)) | (Campaign.partner_id == partner_id))
    if active_only:
        q = q.filter(Campaign.status == "ACTIVE")
    return [_build_campaign_response(db, c) for c in q.all()]


@router.post("", response_model=CampaignResponse, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> CampaignResponse:
    """Create a managed direct-mail campaign with volume cap, budget, and optional state allow-list."""
    if payload.start_date and payload.end_date and payload.end_date < payload.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End date cannot be earlier than start date",
        )
    code = payload.campaign_code.upper().strip()
    if db.query(Campaign).filter(Campaign.campaign_code == code).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Campaign '{code}' already exists",
        )
    allowed = sorted({s.upper().strip() for s in payload.allowed_states if len(s.strip()) == 2})
    prod = payload.product_code.upper().strip()
    auto_offer = (
        payload.offer_code.upper().strip()
        if payload.offer_code and payload.offer_code.strip()
        else f"OFR_{prod[:6]}_{code}"[:64]
    )
    auto_spoken = (
        payload.spoken_key.upper().strip()
        if payload.spoken_key and payload.spoken_key.strip()
        else f"SPK_{code}"[:64]
    )
    camp = Campaign(
        campaign_code=code,
        name=payload.name.strip(),
        partner_id=payload.partner_id,
        product_code=prod,
        offer_code=auto_offer,
        spoken_key=auto_spoken,
        start_date=payload.start_date,
        end_date=payload.end_date,
        target_mail_volume=payload.target_mail_volume,
        budget_usd=payload.budget_usd,
        cost_per_piece_usd=payload.cost_per_piece_usd,
        control_holdout_pct=payload.control_holdout_pct,
        allowed_states=allowed,
        created_by_user_id=current_user.id,
    )
    db.add(camp)
    db.flush()
    log_audit_event(
        db,
        actor=current_user,
        action="CAMPAIGN_CREATED",
        entity_type="campaign",
        entity_id=camp.id,
        partner_id=camp.partner_id,
        new_value={"campaign_code": camp.campaign_code, "target_mail_volume": camp.target_mail_volume},
    )
    db.commit()
    db.refresh(camp)
    return _build_campaign_response(db, camp)


@router.patch("/{campaign_id}/status", response_model=CampaignResponse)
def update_campaign_status(
    campaign_id: int,
    payload: CampaignStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> CampaignResponse:
    """Pause, activate, or complete a managed campaign."""
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if camp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
    old_status = camp.status.value
    camp.status = payload.status
    log_audit_event(
        db,
        actor=current_user,
        action="CAMPAIGN_STATUS_UPDATED",
        entity_type="campaign",
        entity_id=camp.id,
        old_value={"status": old_status},
        new_value={"status": camp.status.value},
    )
    db.commit()
    db.refresh(camp)
    return _build_campaign_response(db, camp)


@router.get("/{campaign_id}/export")
def export_campaign_mail_pool(
    campaign_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> Response:
    """Download combined mail-ready CSV pooled across all completed jobs in this campaign."""
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if camp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

    q = db.query(CampaignMailedPool).filter(CampaignMailedPool.campaign_id == camp.id)
    accessible = get_accessible_partner_ids(current_user)
    if accessible is not None:
        q = q.filter(CampaignMailedPool.partner_id.in_(accessible))
    rows = q.order_by(CampaignMailedPool.id).all()

    formatted_rows = []
    for r in rows:
        masked = format_pii_record(
            {
                "first_name": r.std_first_name,
                "last_name": r.std_last_name,
                "address_line_1": r.std_address_line_1,
            },
            current_user.role,
        )
        formatted_rows.append(
            {
                "campaign_code": camp.campaign_code,
                "run_id": r.run_id,
                "partner_id": r.partner_id,
                "external_customer_id": r.external_customer_id or "",
                "first_name": masked["first_name"],
                "last_name": masked["last_name"],
                "address_line_1": masked["address_line_1"],
                "city": r.std_city,
                "state": r.std_state,
                "zip5": r.zip5,
                "zip4": r.zip4 or "",
                "propensity_score": r.propensity_score,
                "decile": r.decile,
                "key_code": r.key_code or "",
                "offer_code": r.offer_code or camp.offer_code or "",
                "spoken_key": r.spoken_key or camp.spoken_key or "",
            }
        )
    csv_bytes = (
        pl.DataFrame(formatted_rows).write_csv().encode("utf-8")
        if formatted_rows
        else b"campaign_code,run_id,partner_id,external_customer_id,first_name,last_name,address_line_1,city,state,zip5,zip4,propensity_score,decile,key_code\n"
    )
    buf = io.BytesIO(csv_bytes)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{camp.campaign_code}_mail_pool.csv"'},
    )


@router.get("/lookup-spoken-key")
def lookup_by_spoken_key(
    spoken_key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> dict[str, object]:
    """Look up campaign, job, and onboarded customer(s) by exact or campaign-level spoken_key."""
    sk = spoken_key.strip().upper()
    q = db.query(CampaignMailedPool).filter(CampaignMailedPool.spoken_key.ilike(f"{sk}%"))
    accessible = get_accessible_partner_ids(current_user)
    if accessible is not None:
        q = q.filter(CampaignMailedPool.partner_id.in_(accessible))
    matches = q.order_by(CampaignMailedPool.id.desc()).limit(50).all()
    return {
        "query": sk,
        "count": len(matches),
        "matches": [
            {
                "campaign_id": m.campaign_id,
                "run_id": m.run_id,
                "partner_id": m.partner_id,
                "external_customer_id": m.external_customer_id,
                "offer_code": m.offer_code,
                "spoken_key": m.spoken_key,
                "city": m.std_city,
                "state": m.std_state,
                "zip5": m.zip5,
            }
            for m in matches
        ],
    }


@router.delete("/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> dict[str, object]:
    """Delete a managed campaign while preserving historical run records."""
    camp = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if camp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
    accessible = get_accessible_partner_ids(current_user)
    if accessible is not None and camp.partner_id is not None and camp.partner_id not in accessible:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Partner access denied")

    code = camp.campaign_code
    pid = camp.partner_id
    db.query(Run).filter(Run.campaign_id == camp.id).update({"campaign_id": None})
    db.query(CampaignMailedPool).filter(CampaignMailedPool.campaign_id == camp.id).delete()
    db.delete(camp)
    log_audit_event(
        db,
        actor=current_user,
        action="CAMPAIGN_DELETED",
        entity_type="campaign",
        entity_id=campaign_id,
        partner_id=pid,
        old_value={"campaign_code": code},
    )
    db.commit()
    return {"deleted": True, "id": campaign_id, "campaign_code": code}
