from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.user import RoleEnum, User
from app.models.widgets import IntakeCheck
from app.schemas.widgets import IntakeCheckResponse
from app.services.audit_service import log_audit_event
from app.services.widget_service import run_intake_precheck

router = APIRouter(prefix="/api/v1/intake", tags=["file-intake"])


@router.post("/check", response_model=IntakeCheckResponse, status_code=status.HTTP_201_CREATED)
async def check_file_for_intake(
    partner_id: int = Form(...),
    expected_pattern: str | None = Form(default=None),
    delimiter: str = Form(default=","),
    encoding: str = Form(default="utf-8"),
    expected_column_count: int = Form(default=0),
    max_size_mb: int = Form(default=250),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)),
) -> IntakeCheck:
    """Validate an uploaded file before pipeline execution ('File ready for intake' vs rejected)."""
    check_partner_access(current_user, partner_id)
    raw = await file.read()
    rec = run_intake_precheck(
        db,
        partner_id=partner_id,
        file_name=file.filename or "upload.csv",
        raw_bytes=raw,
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
