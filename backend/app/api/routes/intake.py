from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.user import RoleEnum, User
from app.models.widgets import IntakeCheck, IntakeCheckStatusEnum
from app.schemas.widgets import IntakeCheckResponse, IntakeConfigureRequest
from app.services.audit_service import log_audit_event
from app.services.widget_service import run_intake_precheck

router = APIRouter(prefix="/api/v1/intake", tags=["file-intake"])


class AiColumnMapRequest(BaseModel):
    headers: list[str]
    confidence_threshold: float = 0.85


@router.post("/ai-map")
def ai_suggest_column_mapping(
    payload: AiColumnMapRequest,
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)),
) -> dict[str, object]:
    """AI-assisted column mapping with confidence scores & human-review flags."""
    exact_aliases: dict[str, tuple[str, float]] = {
        "id": ("external_customer_id", 0.96),
        "cust_id": ("external_customer_id", 0.98),
        "customer_id": ("external_customer_id", 0.99),
        "cust_ref": ("external_customer_id", 0.92),
        "external_customer_id": ("external_customer_id", 1.0),
        "fname": ("first_name", 0.97),
        "first": ("first_name", 0.94),
        "first_name": ("first_name", 1.0),
        "firstname": ("first_name", 0.99),
        "lname": ("last_name", 0.97),
        "last": ("last_name", 0.94),
        "surname": ("last_name", 0.93),
        "last_name": ("last_name", 1.0),
        "lastname": ("last_name", 0.99),
        "addr1": ("address_line_1", 0.97),
        "addr": ("address_line_1", 0.90),
        "address": ("address_line_1", 0.95),
        "address_line_1": ("address_line_1", 1.0),
        "street_addr": ("address_line_1", 0.94),
        "street": ("address_line_1", 0.91),
        "city": ("city", 1.0),
        "town": ("city", 0.89),
        "st": ("state", 0.96),
        "state": ("state", 1.0),
        "state_code": ("state", 0.98),
        "zip": ("zip", 1.0),
        "zip5": ("zip", 0.98),
        "zip_cd": ("zip", 0.91),
        "zipcode": ("zip", 0.98),
        "postal": ("zip", 0.82),
        "postal_code": ("zip", 0.95),
        "dob": ("dob", 1.0),
        "birth_date": ("dob", 0.97),
        "birthdate": ("dob", 0.97),
        "date_of_birth": ("dob", 0.99),
    }
    suggestions: list[dict[str, object]] = []
    auto_map: dict[str, str] = {}
    for h in payload.headers:
        norm = h.strip().lower().replace("-", "_").replace(" ", "_")
        if norm in exact_aliases:
            target, conf = exact_aliases[norm]
        elif "first" in norm:
            target, conf = "first_name", 0.78
        elif "last" in norm or "sur" in norm:
            target, conf = "last_name", 0.78
        elif "addr" in norm or "street" in norm:
            target, conf = "address_line_1", 0.76
        elif "zip" in norm or "post" in norm:
            target, conf = "zip", 0.79
        elif "dob" in norm or "birth" in norm:
            target, conf = "dob", 0.80
        else:
            target, conf = "", 0.0
        needs_review = bool(target) and conf < payload.confidence_threshold
        if target:
            auto_map[h] = target
        suggestions.append(
            {
                "source_column": h,
                "target_field": target,
                "confidence": conf,
                "needs_review": needs_review,
            }
        )
    return {"suggestions": suggestions, "auto_map": auto_map}


@router.post("/check", response_model=IntakeCheckResponse, status_code=status.HTTP_201_CREATED)
async def check_file_for_intake(
    partner_id: int = Form(...),
    campaign_code: str | None = Form(default=None),
    received_date: str | None = Form(default=None),
    valid_hours: int | None = Form(default=48),
    expected_pattern: str | None = Form(default=None),
    delimiter: str | None = Form(default=None),
    encoding: str | None = Form(default=None),
    expected_column_count: int = Form(default=0),
    max_size_mb: int = Form(default=250),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)),
) -> IntakeCheck:
    """Validate an uploaded file and stage it for job creation ('File ready for intake' vs rejected)."""
    check_partner_access(current_user, partner_id)
    raw = await file.read()
    rec = run_intake_precheck(
        db,
        partner_id=partner_id,
        file_name=file.filename or "upload.csv",
        raw_bytes=raw,
        campaign_code=campaign_code,
        received_date=received_date,
        valid_hours=valid_hours,
        expected_pattern=expected_pattern,
        delimiter=delimiter,
        encoding=encoding,
        expected_column_count=expected_column_count,
        max_size_mb=max_size_mb,
        actor=current_user,
    )
    log_audit_event(
        db,
        actor=current_user,
        action="INTAKE_PRECHECK",
        entity_type="intake_check",
        entity_id=rec.id,
        new_value={"partner_id": partner_id, "file_name": rec.file_name, "status": rec.status.value},
    )
    db.commit()
    return rec


@router.get("/ready", response_model=list[IntakeCheckResponse])
def list_ready_intake_files(
    partner_id: int | None = Query(default=None),
    campaign_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)),
) -> list[IntakeCheck]:
    """List files that passed intake validation and are staged for job creation (partner-scoped)."""
    if partner_id is not None:
        check_partner_access(current_user, partner_id)
    now = datetime.now(timezone.utc)
    q = db.query(IntakeCheck).filter(
        IntakeCheck.status == IntakeCheckStatusEnum.READY_FOR_INTAKE,
        IntakeCheck.staged_storage_key.is_not(None),
        IntakeCheck.is_configured_ready.is_(True),
        (IntakeCheck.expires_at.is_(None)) | (IntakeCheck.expires_at > now),
    )
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        q = q.filter(IntakeCheck.partner_id.in_(allowed))
    if partner_id is not None:
        q = q.filter(IntakeCheck.partner_id == partner_id)
    if campaign_code and campaign_code.strip():
        q = q.filter(
            (IntakeCheck.campaign_code.is_(None))
            | (IntakeCheck.campaign_code == campaign_code.upper().strip())
        )
    return q.order_by(IntakeCheck.id.desc()).limit(50).all()


@router.get("/checks", response_model=list[IntakeCheckResponse])
def list_intake_checks(
    partner_id: int | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)),
) -> list[IntakeCheck]:
    """List recent file intake pre-check results (partner-scoped)."""
    if partner_id is not None:
        check_partner_access(current_user, partner_id)
    q = db.query(IntakeCheck)
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        q = q.filter(IntakeCheck.partner_id.in_(allowed))
    if partner_id is not None:
        q = q.filter(IntakeCheck.partner_id == partner_id)
    return q.order_by(IntakeCheck.id.desc()).limit(limit).all()


@router.patch("/checks/{check_id}/configure", response_model=IntakeCheckResponse)
def configure_intake_check(
    check_id: int,
    payload: IntakeConfigureRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)),
) -> IntakeCheck:
    """Renew time limit / campaign for a staged intake file; Ready status is gated by active layout mapping."""
    from app.services.widget_service import is_layout_mapping_complete

    rec = db.query(IntakeCheck).filter(IntakeCheck.id == check_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Intake record not found")
    check_partner_access(current_user, rec.partner_id)
    if rec.status == IntakeCheckStatusEnum.REJECTED:
        raise HTTPException(status_code=400, detail="Rejected files cannot be marked ready; upload a valid file.")
    if payload.campaign_code is not None:
        rec.campaign_code = payload.campaign_code.upper().strip() or None
    if payload.valid_hours is not None:
        rec.expires_at = datetime.now(timezone.utc) + timedelta(hours=int(payload.valid_hours))
    else:
        rec.expires_at = None
    mapping_ok, missing = is_layout_mapping_complete(db, rec.partner_id, rec.detected_headers)
    if payload.is_configured_ready and not mapping_ok:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot mark Ready until required columns are mapped: {', '.join(missing)}",
        )
    rec.is_configured_ready = bool(mapping_ok and payload.is_configured_ready)
    log_audit_event(
        db,
        actor=current_user,
        action="INTAKE_CONFIGURED",
        entity_type="intake_check",
        entity_id=rec.id,
        new_value={
            "configured_name": rec.configured_name,
            "is_configured_ready": rec.is_configured_ready,
            "expires_at": rec.expires_at.isoformat() if rec.expires_at else None,
        },
    )
    db.commit()
    db.refresh(rec)
    return rec
