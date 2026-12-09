from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.approval import ApprovalRequest, ApprovalStatusEnum, ApprovalTypeEnum
from app.models.user import User
from app.services.audit_service import log_audit_event


def create_approval_request(
    db: Session,
    *,
    maker: User,
    request_type: ApprovalTypeEnum,
    entity_type: str,
    entity_id: str | int,
    partner_id: int | None = None,
    payload: dict[str, Any] | None = None,
    comment: str | None = None,
) -> ApprovalRequest:
    """Create a pending maker-checker approval request and record an audit event."""
    req = ApprovalRequest(
        request_type=request_type,
        entity_type=entity_type,
        entity_id=str(entity_id),
        partner_id=partner_id,
        payload=payload or {},
        status=ApprovalStatusEnum.PENDING,
        maker_user_id=maker.id,
        maker_email=maker.email,
        maker_comment=comment,
    )
    db.add(req)
    db.flush()

    log_audit_event(
        db,
        actor=maker,
        action="APPROVAL_REQUESTED",
        entity_type="approval_request",
        entity_id=req.id,
        partner_id=partner_id,
        new_value={
            "request_type": request_type.value,
            "target_entity": f"{entity_type}:{entity_id}",
            "comment": comment,
        },
    )
    db.commit()
    db.refresh(req)
    return req


def decide_approval_request(
    db: Session,
    *,
    approval: ApprovalRequest,
    checker: User,
    approve: bool,
    comment: str | None = None,
) -> ApprovalRequest:
    """Approve or reject a pending request, strictly blocking self-approval."""
    if approval.status != ApprovalStatusEnum.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request is already {approval.status.value}",
        )
    if approval.maker_user_id == checker.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Maker-checker policy forbids approving or rejecting your own request",
        )

    old_status = approval.status.value
    approval.status = ApprovalStatusEnum.APPROVED if approve else ApprovalStatusEnum.REJECTED
    approval.checker_user_id = checker.id
    approval.checker_email = checker.email
    approval.checker_comment = comment
    approval.decided_at = datetime.now(timezone.utc)

    log_audit_event(
        db,
        actor=checker,
        action="APPROVAL_APPROVED" if approve else "APPROVAL_REJECTED",
        entity_type="approval_request",
        entity_id=approval.id,
        partner_id=approval.partner_id,
        old_value={"status": old_status},
        new_value={
            "status": approval.status.value,
            "request_type": approval.request_type.value,
            "target_entity": f"{approval.entity_type}:{approval.entity_id}",
            "checker_comment": comment,
        },
    )

    if approve and approval.request_type in {
        ApprovalTypeEnum.RULE_CHANGE,
        ApprovalTypeEnum.TOLERANCE_CHANGE,
    } and approval.entity_type == "rule_set":
        from app.services.rules_service import activate_rule_set

        activate_rule_set(db, rule_set_id=int(approval.entity_id), actor=checker)

    if (
        approve
        and approval.request_type == ApprovalTypeEnum.SUPPRESSION_UPLOAD
        and approval.entity_type == "suppression_list"
    ):
        from app.models.suppression import SuppressionList, SuppressionStatusEnum

        supp_list = (
            db.query(SuppressionList)
            .filter(SuppressionList.id == int(approval.entity_id))
            .first()
        )
        if supp_list is not None:
            supp_list.status = SuppressionStatusEnum.ACTIVE
            log_audit_event(
                db,
                actor=checker,
                action="SUPPRESSION_LIST_ACTIVATED",
                entity_type="suppression_list",
                entity_id=supp_list.id,
                new_value={"list_type": supp_list.list_type.value, "version": supp_list.version},
            )

    if (
        approve
        and approval.request_type == ApprovalTypeEnum.STOPPED_RUN_OVERRIDE
        and approval.entity_type == "run"
    ):
        from app.models.run import Run
        from app.services.run_service import execute_pipeline_for_run

        target_run = db.query(Run).filter(Run.id == int(approval.entity_id)).first()
        if target_run is not None:
            execute_pipeline_for_run(db, run=target_run, actor=checker, override_stop=True)

    db.commit()
    db.refresh(approval)
    return approval
