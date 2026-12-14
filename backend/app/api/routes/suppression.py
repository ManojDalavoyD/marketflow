import io

import polars as pl
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_acxiom_db, get_db
from app.models.approval import ApprovalTypeEnum
from app.models.suppression import (
    AcxiomSuppressionFeed,
    CrmCustomerFeed,
    StateProductExclusion,
    SuppressionEntry,
    SuppressionList,
    SuppressionListTypeEnum,
    SuppressionStatusEnum,
)
from app.models.user import RoleEnum, User
from app.schemas.reference import (
    StateProductExclusionBulkCreate,
    StateProductExclusionCreate,
    StateProductExclusionResponse,
    SuppressionEntryItem,
    SuppressionListCreate,
    SuppressionListResponse,
)
from app.services.approval_service import create_approval_request
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/v1/suppression", tags=["suppression"])


def build_suppression_match_key(first_name: str, last_name: str, address: str, zip5: str) -> str:
    return f"{first_name.upper().strip()}|{last_name.upper().strip()}|{address.upper().strip()}|{zip5.strip()}"


def _create_suppression_list_with_entries(
    db: Session,
    *,
    list_type: SuppressionListTypeEnum,
    name: str,
    product_code: str | None,
    entries: list[SuppressionEntryItem],
    current_user: User,
    source_system: str = "MANUAL_CSV",
    job_only: bool = False,
) -> SuppressionList:
    """Persist a new suppression list + entries (global maker-checker or job-only)."""
    max_ver = (
        db.query(func.max(SuppressionList.version))
        .filter(SuppressionList.list_type == list_type)
        .scalar()
        or 0
    )
    norm_product = product_code.upper().strip() if product_code and product_code.strip() else None
    supp_list = SuppressionList(
        list_type=list_type,
        version=max_ver + 1,
        name=name,
        product_code=norm_product,
        source_system=source_system,
        status=SuppressionStatusEnum.ARCHIVED if job_only else SuppressionStatusEnum.PENDING_APPROVAL,
        record_count=len(entries),
        uploaded_by_user_id=current_user.id,
    )
    db.add(supp_list)
    db.flush()

    db.add_all(
        [
            SuppressionEntry(
                list_id=supp_list.id,
                match_key=build_suppression_match_key(
                    e.std_first_name, e.std_last_name, e.std_address_line_1, e.zip5
                ),
                std_first_name=e.std_first_name.upper().strip(),
                std_last_name=e.std_last_name.upper().strip(),
                std_address_line_1=e.std_address_line_1.upper().strip(),
                zip5=e.zip5.strip()[:5],
                reason_detail=e.reason_detail,
            )
            for e in entries
        ]
    )

    log_audit_event(
        db,
        actor=current_user,
        action="JOB_ONLY_SUPPRESSION_CREATED" if job_only else "SUPPRESSION_LIST_UPLOADED",
        entity_type="suppression_list",
        entity_id=supp_list.id,
        new_value={
            "list_type": supp_list.list_type.value,
            "version": supp_list.version,
            "product_code": supp_list.product_code,
            "source_system": supp_list.source_system,
            "record_count": supp_list.record_count,
            "job_only": job_only,
        },
    )
    if not job_only:
        create_approval_request(
            db,
            maker=current_user,
            request_type=ApprovalTypeEnum.SUPPRESSION_UPLOAD,
            entity_type="suppression_list",
            entity_id=supp_list.id,
            payload={"list_type": supp_list.list_type.value, "name": supp_list.name},
            comment=f"Approve {supp_list.list_type.value} list v{supp_list.version}",
        )
    else:
        db.commit()
    db.refresh(supp_list)
    return supp_list


@router.post("/lists", response_model=SuppressionListResponse, status_code=status.HTTP_201_CREATED)
def upload_suppression_list(
    payload: SuppressionListCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> SuppressionList:
    """Upload a suppression list and submit for second-person maker-checker approval."""
    return _create_suppression_list_with_entries(
        db,
        list_type=payload.list_type,
        name=payload.name,
        product_code=payload.product_code,
        entries=payload.entries,
        current_user=current_user,
    )


def _pick_col(cols: dict[str, str], candidates: tuple[str, ...]) -> str | None:
    for c in candidates:
        if c in cols:
            return cols[c]
    return None


def _parse_suppression_csv_bytes(raw: bytes) -> list[SuppressionEntryItem]:
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded CSV file is empty")
    try:
        df = pl.read_csv(io.BytesIO(raw), infer_schema_length=0)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid CSV: {exc}") from exc

    col_lookup = {c.strip().lower(): c for c in df.columns}
    fn_col = _pick_col(col_lookup, ("first_name", "std_first_name", "first", "fname"))
    ln_col = _pick_col(col_lookup, ("last_name", "std_last_name", "last", "lname"))
    addr_col = _pick_col(col_lookup, ("address_line_1", "std_address_line_1", "address", "addr1"))
    zip_col = _pick_col(col_lookup, ("zip5", "zip", "postal_code"))
    reason_col = _pick_col(col_lookup, ("reason", "reason_detail"))

    if not all([fn_col, ln_col, addr_col, zip_col]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV must include columns for first name, last name, address, and zip5",
        )

    entries: list[SuppressionEntryItem] = []
    for row in df.iter_rows(named=True):
        fn = str(row.get(fn_col) or "").strip()
        ln = str(row.get(ln_col) or "").strip()
        addr = str(row.get(addr_col) or "").strip()
        z5 = str(row.get(zip_col) or "").strip()[:5]
        if not (fn and ln and addr and z5.isdigit() and len(z5) == 5):
            continue
        entries.append(
            SuppressionEntryItem(
                std_first_name=fn,
                std_last_name=ln,
                std_address_line_1=addr,
                zip5=z5,
                reason_detail=str(row.get(reason_col)).strip() if reason_col and row.get(reason_col) else None,
            )
        )
    if not entries:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid suppression rows found in CSV (requires non-empty name, address, and 5-digit ZIP)",
        )
    return entries


def _load_rds_feed_entries(
    db: Session,
    acxiom_db: Session,
    list_type: SuppressionListTypeEnum,
    product_code: str | None,
) -> tuple[list[SuppressionEntryItem], str, str | None]:
    if list_type in {SuppressionListTypeEnum.DO_NOT_MAIL, SuppressionListTypeEnum.DECEASED}:
        rows = acxiom_db.query(AcxiomSuppressionFeed).filter(AcxiomSuppressionFeed.list_type == list_type).all()
        source_system = "ACXIOM_VENDOR"
        effective_product = None
    else:
        q = db.query(CrmCustomerFeed).filter(CrmCustomerFeed.list_type == list_type)
        effective_product = product_code.upper().strip() if product_code and product_code.strip() else None
        if effective_product:
            q = q.filter(CrmCustomerFeed.product_code == effective_product)
        rows = q.all()
        source_system = "LBG_CRM"

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No records found in {source_system} RDS feed for {list_type.value}",
        )
    entries = [
        SuppressionEntryItem(
            std_first_name=r.std_first_name,
            std_last_name=r.std_last_name,
            std_address_line_1=r.std_address_line_1,
            zip5=r.zip5,
            reason_detail=r.reason_detail,
        )
        for r in rows
    ]
    return entries, source_system, effective_product


@router.post("/lists/upload", response_model=SuppressionListResponse, status_code=status.HTTP_201_CREATED)
async def upload_suppression_csv(
    list_type: SuppressionListTypeEnum = Form(...),
    name: str = Form(...),
    product_code: str | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> SuppressionList:
    """Bulk-upload a suppression CSV file (FIRST,LAST,ADDRESS,ZIP5) for maker-checker approval."""
    raw = await file.read()
    entries = _parse_suppression_csv_bytes(raw)
    return _create_suppression_list_with_entries(
        db,
        list_type=list_type,
        name=name,
        product_code=product_code,
        entries=entries,
        current_user=current_user,
    )


@router.post("/sync-source", response_model=SuppressionListResponse, status_code=status.HTTP_201_CREATED)
def sync_suppression_from_rds_source(
    list_type: SuppressionListTypeEnum = Form(...),
    name: str = Form(...),
    product_code: str | None = Form(default=None),
    db: Session = Depends(get_db),
    acxiom_db: Session = Depends(get_acxiom_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> SuppressionList:
    """Pull suppression records from Acxiom Vendor RDS (DNM/Deceased) or LBG CRM RDS (Existing/Prior)."""
    entries, source_system, effective_product = _load_rds_feed_entries(
        db, acxiom_db, list_type, product_code
    )
    return _create_suppression_list_with_entries(
        db,
        list_type=list_type,
        name=name,
        product_code=effective_product,
        entries=entries,
        current_user=current_user,
        source_system=source_system,
    )


@router.post("/job-only", response_model=SuppressionListResponse, status_code=status.HTTP_201_CREATED)
async def create_job_only_suppression_list(
    list_type: SuppressionListTypeEnum = Form(...),
    name: str = Form(...),
    source_mode: str = Form(...),
    product_code: str | None = Form(default=None),
    entries_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    acxiom_db: Session = Depends(get_acxiom_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> SuppressionList:
    """Create a job-only suppression list (from LBG CRM RDS, CSV, or entries) without affecting other jobs."""
    if source_mode == "database":
        entries, source_system, effective_product = _load_rds_feed_entries(
            db, acxiom_db, list_type, product_code
        )
    elif source_mode == "csv":
        if file is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="CSV file is required")
        entries = _parse_suppression_csv_bytes(await file.read())
        source_system = "MANUAL_CSV"
        effective_product = product_code.upper().strip() if product_code and product_code.strip() else None
    elif source_mode == "entries":
        entries = []
        for line in (entries_text or "").splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 4 and all(parts[:4]):
                entries.append(
                    SuppressionEntryItem(
                        std_first_name=parts[0],
                        std_last_name=parts[1],
                        std_address_line_1=parts[2],
                        zip5=parts[3][:5],
                    )
                )
        if not entries:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide at least one FIRST,LAST,ADDRESS,ZIP5 row")
        source_system = "JOB_MANUAL"
        effective_product = product_code.upper().strip() if product_code and product_code.strip() else None
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="source_mode must be database, csv, or entries")

    return _create_suppression_list_with_entries(
        db,
        list_type=list_type,
        name=name,
        product_code=effective_product,
        entries=entries,
        current_user=current_user,
        source_system=source_system,
        job_only=True,
    )


@router.get("/lists", response_model=list[SuppressionListResponse])
def list_suppression_lists(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[SuppressionList]:
    """List all suppression lists and their approval/active status."""
    return db.query(SuppressionList).order_by(SuppressionList.id.desc()).all()


@router.post(
    "/exclusions",
    response_model=StateProductExclusionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_state_product_exclusion(
    payload: StateProductExclusionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> StateProductExclusion:
    """Create a regulatory state/product exclusion rule."""
    existing = (
        db.query(StateProductExclusion)
        .filter(
            StateProductExclusion.product_code == payload.product_code.upper(),
            StateProductExclusion.excluded_state == payload.excluded_state.upper(),
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Exclusion already exists for this product and state",
        )
    excl = StateProductExclusion(
        product_code=payload.product_code.upper(),
        excluded_state=payload.excluded_state.upper(),
        reason=payload.reason,
        valid_until=payload.valid_until,
        created_by_user_id=current_user.id,
    )
    db.add(excl)
    db.flush()
    log_audit_event(
        db,
        actor=current_user,
        action="STATE_EXCLUSION_CREATED",
        entity_type="state_product_exclusion",
        entity_id=excl.id,
        new_value={
            "product_code": excl.product_code,
            "excluded_state": excl.excluded_state,
            "valid_until": excl.valid_until.isoformat() if excl.valid_until else None,
        },
    )
    db.commit()
    db.refresh(excl)
    return excl


@router.post(
    "/exclusions/bulk",
    response_model=list[StateProductExclusionResponse],
    status_code=status.HTTP_201_CREATED,
)
def bulk_upsert_state_product_exclusions(
    payload: StateProductExclusionBulkCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> list[StateProductExclusion]:
    """Create or update regulatory exclusions for multiple US states at once."""
    prod = payload.product_code.upper().strip()
    states = sorted({s.upper().strip() for s in payload.excluded_states if len(s.strip()) == 2})
    if not states:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select at least one valid 2-letter US state")

    saved: list[StateProductExclusion] = []
    for st in states:
        existing = (
            db.query(StateProductExclusion)
            .filter(
                StateProductExclusion.product_code == prod,
                StateProductExclusion.excluded_state == st,
            )
            .first()
        )
        if existing:
            existing.reason = payload.reason
            existing.valid_until = payload.valid_until
            existing.is_active = True
            saved.append(existing)
        else:
            excl = StateProductExclusion(
                product_code=prod,
                excluded_state=st,
                reason=payload.reason,
                valid_until=payload.valid_until,
                created_by_user_id=current_user.id,
            )
            db.add(excl)
            saved.append(excl)
    db.flush()
    log_audit_event(
        db,
        actor=current_user,
        action="STATE_EXCLUSIONS_BULK_SAVED",
        entity_type="state_product_exclusion",
        entity_id=saved[0].id,
        new_value={"product_code": prod, "states": states, "count": len(states)},
    )
    db.commit()
    for item in saved:
        db.refresh(item)
    return saved


@router.delete("/exclusions/{exclusion_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_state_product_exclusion(
    exclusion_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> None:
    """Remove a state/product regulatory exclusion rule."""
    excl = db.query(StateProductExclusion).filter(StateProductExclusion.id == exclusion_id).first()
    if excl is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="State exclusion not found")
    log_audit_event(
        db,
        actor=current_user,
        action="STATE_EXCLUSION_DELETED",
        entity_type="state_product_exclusion",
        entity_id=excl.id,
        old_value={"product_code": excl.product_code, "excluded_state": excl.excluded_state},
    )
    db.delete(excl)
    db.commit()


@router.get("/exclusions", response_model=list[StateProductExclusionResponse])
def list_state_product_exclusions(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[StateProductExclusion]:
    """List all active state/product regulatory exclusions."""
    return (
        db.query(StateProductExclusion)
        .filter(StateProductExclusion.is_active.is_(True))
        .order_by(StateProductExclusion.id)
        .all()
    )
