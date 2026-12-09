from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.approval import ApprovalTypeEnum
from app.models.suppression import (
    StateProductExclusion,
    SuppressionEntry,
    SuppressionList,
    SuppressionStatusEnum,
)
from app.models.user import RoleEnum, User
from app.schemas.reference import (
    StateProductExclusionCreate,
    StateProductExclusionResponse,
    SuppressionListCreate,
    SuppressionListResponse,
)
from app.services.approval_service import create_approval_request
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/v1/suppression", tags=["suppression"])


def build_suppression_match_key(first_name: str, last_name: str, address: str, zip5: str) -> str:
    return f"{first_name.upper().strip()}|{last_name.upper().strip()}|{address.upper().strip()}|{zip5.strip()}"


@router.post("/lists", response_model=SuppressionListResponse, status_code=status.HTTP_201_CREATED)
def upload_suppression_list(
    payload: SuppressionListCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> SuppressionList:
    """Upload a suppression list and submit for second-person maker-checker approval."""
    max_ver = (
        db.query(func.max(SuppressionList.version))
        .filter(SuppressionList.list_type == payload.list_type)
        .scalar()
        or 0
    )
    norm_product = (
        payload.product_code.upper().strip()
        if payload.product_code and payload.product_code.strip()
        else None
    )
    supp_list = SuppressionList(
        list_type=payload.list_type,
        version=max_ver + 1,
        name=payload.name,
        product_code=norm_product,
        status=SuppressionStatusEnum.PENDING_APPROVAL,
        record_count=len(payload.entries),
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
                zip5=e.zip5,
                reason_detail=e.reason_detail,
            )
            for e in payload.entries
        ]
    )

    log_audit_event(
        db,
        actor=current_user,
        action="SUPPRESSION_LIST_UPLOADED",
        entity_type="suppression_list",
        entity_id=supp_list.id,
        new_value={
            "list_type": supp_list.list_type.value,
            "version": supp_list.version,
            "record_count": supp_list.record_count,
        },
    )
    create_approval_request(
        db,
        maker=current_user,
        request_type=ApprovalTypeEnum.SUPPRESSION_UPLOAD,
        entity_type="suppression_list",
        entity_id=supp_list.id,
        payload={"list_type": supp_list.list_type.value, "name": supp_list.name},
        comment=f"Approve {supp_list.list_type.value} list v{supp_list.version}",
    )
    db.refresh(supp_list)
    return supp_list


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
        new_value={"product_code": excl.product_code, "excluded_state": excl.excluded_state},
    )
    db.commit()
    db.refresh(excl)
    return excl


@router.get("/exclusions", response_model=list[StateProductExclusionResponse])
def list_state_product_exclusions(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST, RoleEnum.READ_ONLY)
    ),
) -> list[StateProductExclusion]:
    """List all active state/product regulatory exclusions."""
    return db.query(StateProductExclusion).order_by(StateProductExclusion.id).all()
