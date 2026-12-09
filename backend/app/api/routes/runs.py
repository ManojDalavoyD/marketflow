import json
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.partner import PartnerLayout
from app.models.run import Run
from app.models.user import RoleEnum, User
from app.schemas.run import RunResponse, RunReviewAction
from app.services.run_service import (
    create_run_from_bytes,
    execute_pipeline_for_run,
    export_run_csv_for_user,
    handle_run_review,
)

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])


@router.post("/upload", response_model=RunResponse, status_code=status.HTTP_201_CREATED)
async def upload_and_run(
    partner_id: int = Form(...),
    campaign_code: str = Form(...),
    product_code: str = Form("DEFAULT"),
    received_date: date = Form(...),
    column_map_json: str | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> Run:
    """Upload a CSV or Excel partner file and execute the MarketFlow pipeline."""
    check_partner_access(current_user, partner_id)
    filename = file.filename or "upload.csv"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "csv"
    raw_bytes = await file.read()

    layout_id: int | None = None
    if column_map_json and column_map_json.strip():
        try:
            parsed_map = json.loads(column_map_json)
            if not isinstance(parsed_map, dict) or not parsed_map:
                raise ValueError("column_map_json must be a non-empty JSON object")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid column_map_json: {exc}",
            ) from exc

        max_ver = (
            db.query(func.max(PartnerLayout.version))
            .filter(PartnerLayout.partner_id == partner_id)
            .scalar()
            or 0
        )
        mandatory = [
            src
            for src, target in parsed_map.items()
            if target in {"first_name", "last_name", "address_line_1"}
        ]
        custom_layout = PartnerLayout(
            partner_id=partner_id,
            version=max_ver + 1,
            name=f"Job Layout ({campaign_code}) v{max_ver + 1}",
            file_format=ext if ext in {"csv", "xlsx"} else "csv",
            column_map=parsed_map,
            mandatory_source_columns=mandatory,
            is_active=False,
            created_by_user_id=current_user.id,
        )
        db.add(custom_layout)
        db.flush()
        layout_id = custom_layout.id

    run = create_run_from_bytes(
        db,
        partner_id=partner_id,
        campaign_code=campaign_code,
        product_code=product_code,
        file_name=filename,
        file_format=ext,
        received_date=received_date,
        raw_bytes=raw_bytes,
        actor=current_user,
    )
    if layout_id is not None:
        run.layout_id = layout_id
        db.commit()
        db.refresh(run)
    return execute_pipeline_for_run(db, run=run, actor=current_user)


@router.get("", response_model=list[RunResponse])
def list_runs(
    partner_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[Run]:
    """List pipeline runs scoped to the caller's partner permissions."""
    if partner_id is not None:
        check_partner_access(current_user, partner_id)
    query = db.query(Run).options(joinedload(Run.step_metrics))
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        query = query.filter(Run.partner_id.in_(allowed))
    if partner_id is not None:
        query = query.filter(Run.partner_id == partner_id)
    return query.order_by(Run.id.desc()).all()


@router.get("/{run_id}", response_model=RunResponse)
def get_run_detail(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> Run:
    """Get full waterfall step metrics and tolerance status for a run."""
    run = db.query(Run).options(joinedload(Run.step_metrics)).filter(Run.id == run_id).first()
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    check_partner_access(current_user, run.partner_id)
    return run


@router.post("/{run_id}/review", response_model=RunResponse)
def review_paused_run(
    run_id: int,
    payload: RunReviewAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> Run:
    """Reject a NEEDS_REVIEW run back to partner or submit maker-checker approval to resume."""
    run = db.query(Run).filter(Run.id == run_id).first()
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    check_partner_access(current_user, run.partner_id)
    return handle_run_review(
        db,
        run=run,
        action=payload.action,
        comment=payload.comment,
        actor=current_user,
    )


@router.get("/{run_id}/download/{file_type}")
def download_run_output(
    run_id: int,
    file_type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> Response:
    """Download final mail file or rejects file (applying role-based PII masking)."""
    if file_type not in {"mail", "rejects"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="file_type must be mail or rejects")
    run = db.query(Run).filter(Run.id == run_id).first()
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    check_partner_access(current_user, run.partner_id)

    csv_bytes = export_run_csv_for_user(db, run=run, file_type=file_type, user=current_user)
    filename = "final_mail_file.csv" if file_type == "mail" else "rejects_with_reasons.csv"
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
