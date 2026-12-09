from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import check_partner_access, get_accessible_partner_ids, require_roles
from app.db.session import get_db
from app.models.approval import ApprovalRequest, ApprovalStatusEnum
from app.models.user import RoleEnum, User
from app.schemas.approval import ApprovalCreate, ApprovalDecision, ApprovalResponse
from app.services.approval_service import create_approval_request, decide_approval_request

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])


@router.post("", response_model=ApprovalResponse, status_code=status.HTTP_201_CREATED)
def submit_approval(
    payload: ApprovalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> ApprovalRequest:
    """Submit a sensitive action for second-person maker-checker approval."""
    check_partner_access(current_user, payload.partner_id)
    return create_approval_request(
        db,
        maker=current_user,
        request_type=payload.request_type,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        partner_id=payload.partner_id,
        payload=payload.payload,
        comment=payload.comment,
    )


@router.get("", response_model=list[ApprovalResponse])
def list_approvals(
    status_filter: ApprovalStatusEnum | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS, RoleEnum.ANALYST)
    ),
) -> list[ApprovalRequest]:
    """List approval requests scoped to the caller's partner permissions."""
    query = db.query(ApprovalRequest)
    allowed_partners = get_accessible_partner_ids(current_user)
    if allowed_partners is not None:
        query = query.filter(
            (ApprovalRequest.partner_id.is_(None))
            | (ApprovalRequest.partner_id.in_(allowed_partners))
        )
    if status_filter is not None:
        query = query.filter(ApprovalRequest.status == status_filter)
    return query.order_by(ApprovalRequest.id.desc()).all()


@router.post("/{approval_id}/decide", response_model=ApprovalResponse)
def decide_approval(
    approval_id: int,
    decision: ApprovalDecision,
    db: Session = Depends(get_db),
    checker: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.DATA_OPS)),
) -> ApprovalRequest:
    """Approve or reject a pending request (self-approval is blocked)."""
    approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found",
        )
    check_partner_access(checker, approval.partner_id)
    return decide_approval_request(
        db,
        approval=approval,
        checker=checker,
        approve=decision.approve,
        comment=decision.comment,
    )
