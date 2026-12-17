from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, get_current_user, require_roles
from app.core.pii import decrypt_pii, format_pii_record
from app.db.session import get_db
from app.models.dbm import DbmJobReport, DbmVerificationStatusEnum
from app.models.run import RecordLineage
from app.models.user import RoleEnum, User
from app.pipeline.reason_codes import explain_reason_code
from app.services.ai_propensity_service import (
    compute_age_from_dob,
    evaluate_experimental_us_state_ml,
    predict_record_conversion,
)
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/v1/dbm", tags=["dbm-reports"])


class DbmReportSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    partner_id: int
    partner_code: str
    campaign_code: str
    job_status: str
    recipient_email: str
    total_in: int
    total_mailable: int
    total_rejected: int
    stage_breakdown: list[dict[str, Any]]
    ai_conversion_summary: dict[str, Any]
    email_dispatched: bool
    verification_status: DbmVerificationStatusEnum
    verified_by_email: str | None
    verification_notes: str | None
    verified_at: datetime | None
    created_at: datetime


class DbmRecordPrediction(BaseModel):
    source_row_id: int
    external_customer_id: str | None
    first_name: str | None
    last_name: str | None
    city: str | None
    state: str | None
    zip5: str | None
    final_status: str
    reject_reason_code: str | None
    reject_reason_explanation: str | None = None
    propensity_score: float | None
    decile: int | None
    conversion_probability: float
    likely_to_convert: bool
    conversion_tier: str
    ai_rationale: str
    ml_probability: float | None = None
    ml_likely: bool | None = None
    ml_reason: str | None = None


class DbmReportDetailResponse(DbmReportSummaryResponse):
    record_predictions: list[DbmRecordPrediction]
    experimental_ml_summary: dict[str, Any] = {}


class DbmVerifyRequest(BaseModel):
    status: DbmVerificationStatusEnum
    notes: str | None = Field(default=None, max_length=1000)


@router.get("/reports", response_model=list[DbmReportSummaryResponse])
def list_dbm_reports(
    partner_code: str | None = None,
    verification_status: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DbmJobReport]:
    """List DBM job filtering & AI conversion reports scoped to caller's partner access."""
    query = db.query(DbmJobReport)
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        query = query.filter(DbmJobReport.partner_id.in_(allowed))
    if partner_code and partner_code.strip():
        query = query.filter(DbmJobReport.partner_code == partner_code.strip().upper())
    if verification_status and verification_status.strip() and verification_status.upper() != "ALL":
        query = query.filter(DbmJobReport.verification_status == verification_status.strip().upper())
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (DbmJobReport.partner_code.ilike(term))
            | (DbmJobReport.campaign_code.ilike(term))
        )
    return query.order_by(DbmJobReport.id.desc()).all()


@router.get("/reports/{run_id}", response_model=DbmReportDetailResponse)
def get_dbm_report_detail(
    run_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DbmReportDetailResponse:
    """Return full DBM report with stage breakdown and role-masked AI conversion predictions."""
    report = db.query(DbmJobReport).filter(DbmJobReport.run_id == run_id).first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DBM report not found")
    check_partner_access(current_user, report.partner_id)

    lineage_rows = (
        db.query(RecordLineage)
        .filter(RecordLineage.run_id == run_id)
        .order_by(RecordLineage.source_row_id)
        .limit(limit)
        .all()
    )
    predictions: list[DbmRecordPrediction] = []
    ml_inputs: list[dict[str, Any]] = []
    for row in lineage_rows:
        raw_pii = {
            "first_name": decrypt_pii(row.encrypted_first_name),
            "last_name": decrypt_pii(row.encrypted_last_name),
        }
        masked_pii = format_pii_record(raw_pii, current_user.role)
        age_val = compute_age_from_dob(decrypt_pii(row.encrypted_dob))
        ml_inputs.append({"age": age_val, "state": row.state, "final_status": row.final_status})
        ai = predict_record_conversion(
            dpv_status=row.dpv_status,
            ncoa_updated=row.ncoa_updated,
            propensity_score=row.propensity_score,
            decile=row.decile,
            key_code=row.key_code,
            final_status=row.final_status,
        )
        predictions.append(
            DbmRecordPrediction(
                source_row_id=row.source_row_id,
                external_customer_id=row.external_customer_id,
                first_name=masked_pii.get("first_name"),
                last_name=masked_pii.get("last_name"),
                city=row.city,
                state=row.state,
                zip5=row.zip5,
                final_status=row.final_status,
                reject_reason_code=row.reason_code,
                reject_reason_explanation=explain_reason_code(row.reason_code),
                propensity_score=row.propensity_score,
                decile=row.decile,
                conversion_probability=ai["conversion_probability"],
                likely_to_convert=ai["likely_to_convert"],
                conversion_tier=ai["conversion_tier"],
                ai_rationale=ai["ai_rationale"],
            )
        )

    ml_preds, ml_summary = evaluate_experimental_us_state_ml(ml_inputs)
    for pred_obj, ml_res in zip(predictions, ml_preds):
        pred_obj.ml_probability = ml_res["ml_probability"]
        pred_obj.ml_likely = ml_res["ml_likely"]
        pred_obj.ml_reason = ml_res["ml_reason"]

    base = DbmReportSummaryResponse.model_validate(report)
    return DbmReportDetailResponse(
        **base.model_dump(),
        record_predictions=predictions,
        experimental_ml_summary=ml_summary,
    )


@router.post("/reports/{run_id}/verify", response_model=DbmReportSummaryResponse)
def verify_dbm_report(
    run_id: int,
    payload: DbmVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> DbmJobReport:
    """Verify or flag a DBM job report for audit sign-off."""
    report = db.query(DbmJobReport).filter(DbmJobReport.run_id == run_id).first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DBM report not found")
    check_partner_access(current_user, report.partner_id)

    if payload.status == DbmVerificationStatusEnum.PENDING_VERIFICATION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification status must be VERIFIED or FLAGGED",
        )

    old_status = report.verification_status.value
    report.verification_status = payload.status
    report.verified_by_email = current_user.email
    report.verification_notes = payload.notes
    report.verified_at = datetime.now(timezone.utc)

    log_audit_event(
        db,
        actor=current_user,
        action=f"DBM_REPORT_{payload.status.value}",
        entity_type="dbm_job_report",
        entity_id=report.id,
        partner_id=report.partner_id,
        old_value={"verification_status": old_status},
        new_value={"verification_status": payload.status.value, "notes": payload.notes},
    )
    db.commit()
    db.refresh(report)
    return report


class DbmOutcomeCalibrationRequest(BaseModel):
    actual_conversions: int = Field(ge=0)
    notes: str | None = Field(default=None, max_length=1000)


@router.post("/reports/{run_id}/outcomes", response_model=DbmReportSummaryResponse)
def record_dbm_actual_outcomes(
    run_id: int,
    payload: DbmOutcomeCalibrationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)),
) -> DbmJobReport:
    """Record actual campaign conversion outcomes for ML model calibration."""
    report = db.query(DbmJobReport).filter(DbmJobReport.run_id == run_id).first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DBM report not found")
    check_partner_access(current_user, report.partner_id)

    summary = dict(report.ai_conversion_summary or {})
    mailable = max(1, report.total_mailable or 1)
    actual_rate = round((payload.actual_conversions / mailable) * 100.0, 2)
    summary["actual_conversions"] = payload.actual_conversions
    summary["actual_conversion_rate_pct"] = actual_rate
    summary["calibrated_by"] = current_user.email
    report.ai_conversion_summary = summary
    if payload.notes:
        report.verification_notes = payload.notes

    log_audit_event(
        db,
        actor=current_user,
        action="DBM_OUTCOME_CALIBRATED",
        entity_type="dbm_job_report",
        entity_id=report.id,
        partner_id=report.partner_id,
        new_value={"actual_conversions": payload.actual_conversions, "actual_rate_pct": actual_rate},
    )
    db.commit()
    db.refresh(report)
    return report
