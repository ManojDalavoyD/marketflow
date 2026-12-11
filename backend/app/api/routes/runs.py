import json
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.dbm import DbmJobReport
from app.models.partner import Partner
from app.models.rules import RuleSet, RuleSetStatusEnum, ToleranceRule
from app.models.run import Run
from app.models.suppression import (
    SuppressionEntry,
    SuppressionList,
    SuppressionListTypeEnum,
    SuppressionStatusEnum,
)
from app.models.user import RoleEnum, User
from app.schemas.run import RunResponse, RunReviewAction
from app.services.certificate_service import generate_run_certificate_pdf
from app.services.rules_service import DEFAULT_RULE_CONFIG
from app.services.run_service import (
    build_mid_layer_report_csv,
    create_run_from_bytes,
    execute_pipeline_for_run,
    export_run_csv_for_user,
    handle_run_review,
    retry_failed_run,
)

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])


@router.post("/upload", response_model=RunResponse, status_code=status.HTTP_201_CREATED)
async def upload_and_run(
    partner_id: int = Form(...),
    campaign_code: str = Form(...),
    product_code: str = Form("DEFAULT"),
    received_date: date = Form(...),
    suppress_existing_customers: bool = Form(True),
    suppress_prior_responders: bool = Form(True),
    rule_set_id: int | None = Form(default=None),
    job_rule_set_json: str | None = Form(default=None),
    job_suppression_list_id: int | None = Form(default=None),
    job_suppression_list_ids_json: str | None = Form(default=None),
    job_suppression_json: str | None = Form(default=None),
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

    resolved_rule_set_id = rule_set_id
    if job_rule_set_json and job_rule_set_json.strip():
        try:
            jr = json.loads(job_rule_set_json)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid job_rule_set_json: {exc}",
            ) from exc
        max_ver = (
            db.query(func.max(RuleSet.version))
            .filter(RuleSet.partner_id == partner_id)
            .scalar()
            or 0
        )
        preset = str(jr.get("match_key_preset", "strict"))
        match_key_cols = {
            "strict": ["std_last_name", "std_first_name", "std_address_line_1", "zip9"],
            "standard": ["std_last_name", "std_first_name", "std_address_line_1", "zip5"],
            "relaxed": ["std_last_name", "first_initial", "std_address_line_1", "zip5"],
        }.get(preset, DEFAULT_RULE_CONFIG["deduplication"]["match_key"])
        cfg = {
            **DEFAULT_RULE_CONFIG,
            "validation": {
                **DEFAULT_RULE_CONFIG["validation"],
                "min_age": int(jr.get("min_age", 18)),
                "max_age": int(jr.get("max_age", 85)),
            },
            "postal": {
                **DEFAULT_RULE_CONFIG["postal"],
                "ncoa_move_window_months": int(jr.get("ncoa_move_window_months", 48)),
                "reject_missing_unit": bool(jr.get("reject_missing_unit", False)),
            },
            "deduplication": {
                **DEFAULT_RULE_CONFIG["deduplication"],
                "level": str(jr.get("dedupe_level", "household")),
                "match_key_preset": preset,
                "match_key": match_key_cols,
                "survivorship": str(jr.get("survivorship", "most_recent_then_most_complete")),
            },
            "selection": {
                **DEFAULT_RULE_CONFIG["selection"],
                "max_mail_quantity": int(jr["max_mail_quantity"]) if jr.get("max_mail_quantity") else None,
            },
        }
        job_rs = RuleSet(
            version=max_ver + 1,
            name=str(jr.get("name") or f"Job RuleSet ({campaign_code})"),
            partner_id=partner_id,
            effective_from=received_date,
            status=RuleSetStatusEnum.DRAFT,
            config=cfg,
            created_by_user_id=current_user.id,
        )
        job_rs.tolerances = [
            ToleranceRule(
                step_name="validation",
                metric_name="rejected_pct",
                warn_pct=float(jr.get("val_warn_pct", 3.0)),
                stop_pct=float(jr.get("val_stop_pct", 7.0)),
            ),
            ToleranceRule(
                step_name="postal_cass",
                metric_name="not_deliverable_pct",
                warn_pct=float(jr.get("cass_warn_pct", 5.0)),
                stop_pct=float(jr.get("cass_stop_pct", 8.0)),
            ),
            ToleranceRule(
                step_name="deduplication",
                metric_name="duplicate_pct",
                warn_pct=float(jr.get("dedupe_warn_pct", 5.0)),
                stop_pct=float(jr.get("dedupe_stop_pct", 15.0)),
            ),
            ToleranceRule(
                step_name="suppression",
                metric_name="suppressed_pct",
                warn_pct=float(jr.get("supp_warn_pct", 20.0)),
                stop_pct=float(jr.get("supp_stop_pct", 40.0)),
            ),
        ]
        db.add(job_rs)
        db.flush()
        resolved_rule_set_id = job_rs.id

    resolved_supp_id = job_suppression_list_id
    if job_suppression_json and job_suppression_json.strip():
        try:
            js = json.loads(job_suppression_json)
            ltype = SuppressionListTypeEnum(js.get("list_type", "EXISTING_CUSTOMER"))
            entries = js.get("entries") or []
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid job_suppression_json: {exc}",
            ) from exc
        if entries:
            max_sver = (
                db.query(func.max(SuppressionList.version))
                .filter(SuppressionList.list_type == ltype)
                .scalar()
                or 0
            )
            job_sl = SuppressionList(
                list_type=ltype,
                version=max_sver + 1,
                name=str(js.get("name") or f"Job Suppression ({campaign_code})"),
                product_code=product_code.upper().strip() if product_code else None,
                status=SuppressionStatusEnum.ARCHIVED,
                record_count=len(entries),
                uploaded_by_user_id=current_user.id,
            )
            db.add(job_sl)
            db.flush()
            db.add_all(
                [
                    SuppressionEntry(
                        list_id=job_sl.id,
                        match_key=(
                            f"{e['std_first_name'].upper().strip()}|"
                            f"{e['std_last_name'].upper().strip()}|"
                            f"{e['std_address_line_1'].upper().strip()}|"
                            f"{e['zip5'].strip()[:5]}"
                        ),
                        std_first_name=e["std_first_name"].upper().strip(),
                        std_last_name=e["std_last_name"].upper().strip(),
                        std_address_line_1=e["std_address_line_1"].upper().strip(),
                        zip5=e["zip5"].strip()[:5],
                        reason_detail="Job-level suppression entry",
                    )
                    for e in entries
                ]
            )
            resolved_supp_id = job_sl.id

    extra_supp_ids: list[int] = []
    if job_suppression_list_ids_json and job_suppression_list_ids_json.strip():
        try:
            parsed_ids = json.loads(job_suppression_list_ids_json)
            if isinstance(parsed_ids, list):
                extra_supp_ids = [int(x) for x in parsed_ids]
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid job_suppression_list_ids_json: {exc}",
            ) from exc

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
        suppress_existing_customers=suppress_existing_customers,
        suppress_prior_responders=suppress_prior_responders,
        rule_set_id=resolved_rule_set_id,
        job_suppression_list_id=resolved_supp_id,
        job_suppression_list_ids=extra_supp_ids,
    )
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


@router.post("/{run_id}/retry", response_model=RunResponse)
def retry_run_from_checkpoint(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> Run:
    """Retry a FAILED run from its latest stage Parquet checkpoint without re-uploading."""
    run = db.query(Run).filter(Run.id == run_id).first()
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    check_partner_access(current_user, run.partner_id)
    return retry_failed_run(db, run=run, actor=current_user)


@router.get("/{run_id}/download/certificate")
def download_run_certificate(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> Response:
    """Download a PDF Compliance & Audit Certificate for a Run."""
    run = (
        db.query(Run)
        .options(joinedload(Run.step_metrics))
        .filter(Run.id == run_id)
        .first()
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    check_partner_access(current_user, run.partner_id)

    partner = db.query(Partner).filter(Partner.id == run.partner_id).first()
    rule_set = db.query(RuleSet).filter(RuleSet.id == run.rule_set_id).first() if run.rule_set_id else None
    dbm_report = db.query(DbmJobReport).filter(DbmJobReport.run_id == run.id).first()

    pdf_bytes = generate_run_certificate_pdf(
        run=run,
        partner=partner,
        rule_set=rule_set,
        dbm_report=dbm_report,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="marketflow_certificate_job_{run.id}.pdf"'},
    )


@router.get("/{run_id}/download/mid-layer-report")
def download_mid_layer_report(
    run_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> Response:
    """Download mid-layer interception & CASS conversion CSV report (works even when paused at NEEDS_REVIEW)."""
    run = (
        db.query(Run)
        .options(joinedload(Run.step_metrics))
        .filter(Run.id == run_id)
        .first()
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    check_partner_access(current_user, run.partner_id)
    csv_bytes = build_mid_layer_report_csv(db, run=run, user=current_user)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="job_{run.id}_mid_layer_report.csv"'},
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
