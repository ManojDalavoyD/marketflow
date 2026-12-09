from fastapi import APIRouter, Depends, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_acxiom_db, get_db
from app.models.reference import (
    AddressReference,
    MoversReference,
    ReferenceDataset,
    ReferenceDatasetStatusEnum,
    ReferenceDatasetTypeEnum,
)
from app.models.user import RoleEnum, User
from app.schemas.reference import (
    AddressReferenceItem,
    MoversReferenceItem,
    ReferenceDatasetResponse,
)
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/v1/reference", tags=["reference-data"])


def _create_versioned_dataset(
    db: Session,
    *,
    dataset_type: ReferenceDatasetTypeEnum,
    name: str,
    record_count: int,
    user: User,
) -> ReferenceDataset:
    db.query(ReferenceDataset).filter(
        ReferenceDataset.dataset_type == dataset_type,
        ReferenceDataset.status == ReferenceDatasetStatusEnum.ACTIVE,
    ).update({"status": ReferenceDatasetStatusEnum.ARCHIVED})

    max_ver = (
        db.query(func.max(ReferenceDataset.version))
        .filter(ReferenceDataset.dataset_type == dataset_type)
        .scalar()
        or 0
    )
    ds = ReferenceDataset(
        dataset_type=dataset_type,
        version=max_ver + 1,
        name=name,
        record_count=record_count,
        status=ReferenceDatasetStatusEnum.ACTIVE,
        uploaded_by_user_id=user.id,
    )
    db.add(ds)
    db.flush()
    return ds


@router.post(
    "/addresses",
    response_model=ReferenceDatasetResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_address_reference(
    name: str,
    rows: list[AddressReferenceItem],
    db: Session = Depends(get_db),
    acxiom_db: Session = Depends(get_acxiom_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> ReferenceDataset:
    """Upload and activate a new versioned CASS/DPV address reference table in Acxiom RDS."""
    ds = _create_versioned_dataset(
        acxiom_db,
        dataset_type=ReferenceDatasetTypeEnum.ADDRESS_CASS,
        name=name,
        record_count=len(rows),
        user=current_user,
    )
    acxiom_db.add_all(
        [
            AddressReference(
                dataset_id=ds.id,
                std_address_line_1=r.std_address_line_1.upper().strip(),
                std_city=r.std_city.upper().strip(),
                std_state=r.std_state.upper().strip(),
                zip5=r.zip5,
                zip4=r.zip4,
                is_multi_unit=r.is_multi_unit,
                valid_units=[u.upper().strip() for u in r.valid_units],
            )
            for r in rows
        ]
    )
    acxiom_db.commit()
    acxiom_db.refresh(ds)
    log_audit_event(
        db,
        actor=current_user,
        action="ADDRESS_REFERENCE_UPLOADED",
        entity_type="reference_dataset",
        entity_id=ds.id,
        new_value={"version": ds.version, "record_count": ds.record_count},
    )
    db.commit()
    return ds


@router.post(
    "/movers",
    response_model=ReferenceDatasetResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_movers_reference(
    name: str,
    rows: list[MoversReferenceItem],
    db: Session = Depends(get_db),
    acxiom_db: Session = Depends(get_acxiom_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> ReferenceDataset:
    """Upload and activate a new versioned NCOA movers reference table in Acxiom RDS."""
    ds = _create_versioned_dataset(
        acxiom_db,
        dataset_type=ReferenceDatasetTypeEnum.MOVERS_NCOA,
        name=name,
        record_count=len(rows),
        user=current_user,
    )
    acxiom_db.add_all(
        [
            MoversReference(
                dataset_id=ds.id,
                std_first_name=r.std_first_name.upper().strip(),
                std_last_name=r.std_last_name.upper().strip(),
                old_std_address=r.old_std_address.upper().strip(),
                old_zip5=r.old_zip5,
                new_address_line_1=r.new_address_line_1.upper().strip(),
                new_city=r.new_city.upper().strip(),
                new_state=r.new_state.upper().strip(),
                new_zip5=r.new_zip5,
                new_zip4=r.new_zip4,
                move_date=r.move_date,
            )
            for r in rows
        ]
    )
    acxiom_db.commit()
    acxiom_db.refresh(ds)
    log_audit_event(
        db,
        actor=current_user,
        action="MOVERS_REFERENCE_UPLOADED",
        entity_type="reference_dataset",
        entity_id=ds.id,
        new_value={"version": ds.version, "record_count": ds.record_count},
    )
    db.commit()
    return ds


@router.get("/datasets", response_model=list[ReferenceDatasetResponse])
def list_reference_datasets(
    acxiom_db: Session = Depends(get_acxiom_db),
    _: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[ReferenceDataset]:
    """List all versioned CASS/NCOA reference datasets from Acxiom RDS."""
    return acxiom_db.query(ReferenceDataset).order_by(ReferenceDataset.id.desc()).all()
