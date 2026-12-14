from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.core.pii import decrypt_pii, format_pii_record
from app.db.session import get_db
from app.models.run import RecordLineage
from app.models.user import RoleEnum, User
from app.pipeline.reason_codes import explain_reason_code
from app.schemas.run import RecordLineageResponse

router = APIRouter(prefix="/api/v1/lineage", tags=["lineage"])


@router.get("", response_model=list[RecordLineageResponse])
def query_record_lineage(
    run_id: int | None = None,
    partner_id: int | None = None,
    external_customer_id: str | None = None,
    final_status: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[RecordLineageResponse]:
    """Query record-level lineage with partner isolation and role-based PII masking."""
    if partner_id is not None:
        check_partner_access(current_user, partner_id)

    query = db.query(RecordLineage)
    allowed = get_accessible_partner_ids(current_user)
    if allowed is not None:
        query = query.filter(RecordLineage.partner_id.in_(allowed))
    if run_id is not None:
        query = query.filter(RecordLineage.run_id == run_id)
    if partner_id is not None:
        query = query.filter(RecordLineage.partner_id == partner_id)
    if external_customer_id is not None:
        query = query.filter(RecordLineage.external_customer_id == external_customer_id)
    if final_status is not None:
        query = query.filter(RecordLineage.final_status == final_status)

    rows = query.order_by(RecordLineage.id).limit(limit).all()
    results: list[RecordLineageResponse] = []
    for row in rows:
        raw_pii = {
            "first_name": decrypt_pii(row.encrypted_first_name),
            "last_name": decrypt_pii(row.encrypted_last_name),
            "address_line_1": decrypt_pii(row.encrypted_address_1),
            "dob": decrypt_pii(row.encrypted_dob),
        }
        masked = format_pii_record(raw_pii, current_user.role)
        results.append(
            RecordLineageResponse(
                id=row.id,
                run_id=row.run_id,
                partner_id=row.partner_id,
                source_row_id=row.source_row_id,
                external_customer_id=row.external_customer_id,
                first_name=masked["first_name"],
                last_name=masked["last_name"],
                address_line_1=masked["address_line_1"],
                dob=masked["dob"],
                city=row.city,
                state=row.state,
                zip5=row.zip5,
                zip4=row.zip4,
                dpv_status=row.dpv_status,
                ncoa_updated=row.ncoa_updated,
                final_status=row.final_status,
                reason_code=row.reason_code,
                reason_explanation=explain_reason_code(row.reason_code),
                propensity_score=row.propensity_score,
                decile=row.decile,
                key_code=row.key_code,
                step_trail=row.step_trail,
            )
        )
    return results
