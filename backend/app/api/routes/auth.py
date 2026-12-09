from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import AccessRequest, AccessRequestStatusEnum, RoleEnum, User
from app.schemas.auth import (
    AccessRequestCreate,
    AccessRequestDecision,
    AccessRequestResponse,
    LoginRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate user with email & password and issue a JWT."""
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )
    token = create_access_token(
        subject=user.email,
        extra_claims={"role": user.role.value, "user_id": user.id},
    )
    log_audit_event(
        db,
        actor=user,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's profile and role."""
    return current_user


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(RoleEnum.ADMIN)),
) -> User:
    """Admin-only: create a new user with an RBAC role and partner scope."""
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        partner_ids=payload.partner_ids,
    )
    db.add(user)
    db.flush()
    log_audit_event(
        db,
        actor=admin_user,
        action="USER_CREATED",
        entity_type="user",
        entity_id=user.id,
        new_value={
            "email": user.email,
            "role": user.role.value,
            "partner_ids": user.partner_ids,
        },
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/users", response_model=list[UserResponse])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN)),
) -> list[User]:
    """Admin-only: list all platform users."""
    return db.query(User).order_by(User.id).all()


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(RoleEnum.ADMIN)),
) -> User:
    """Admin-only: update a user's role, partner scope, or active/suspended status."""
    target = db.query(User).filter(User.id == user_id).first()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if target.id == admin_user.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin cannot suspend their own account",
        )
    if target.id == admin_user.id and payload.role is not None and payload.role != RoleEnum.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin cannot demote their own account",
        )

    old_value = {
        "full_name": target.full_name,
        "role": target.role.value,
        "partner_ids": target.partner_ids,
        "is_active": target.is_active,
    }
    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
    if payload.role is not None:
        target.role = payload.role
    if payload.partner_ids is not None:
        target.partner_ids = payload.partner_ids
    if payload.is_active is not None:
        target.is_active = payload.is_active

    log_audit_event(
        db,
        actor=admin_user,
        action="USER_UPDATED",
        entity_type="user",
        entity_id=target.id,
        old_value=old_value,
        new_value={
            "full_name": target.full_name,
            "role": target.role.value,
            "partner_ids": target.partner_ids,
            "is_active": target.is_active,
        },
    )
    db.commit()
    db.refresh(target)
    return target


@router.post(
    "/access-requests",
    response_model=AccessRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_access_request(
    payload: AccessRequestCreate,
    db: Session = Depends(get_db),
) -> AccessRequest:
    """Public signup request: queues an account request for Admin approval (no self-activation)."""
    normalized_email = payload.email.strip().lower()
    if db.query(User).filter(User.email == normalized_email).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )
    pending = (
        db.query(AccessRequest)
        .filter(
            AccessRequest.email == normalized_email,
            AccessRequest.status == AccessRequestStatusEnum.PENDING,
        )
        .first()
    )
    if pending is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending access request already exists for this email",
        )

    req = AccessRequest(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        requested_role=payload.requested_role,
        requested_partner_ids=payload.requested_partner_ids,
        justification=payload.justification.strip(),
        status=AccessRequestStatusEnum.PENDING,
    )
    db.add(req)
    db.flush()
    log_audit_event(
        db,
        actor=None,
        actor_email_override=normalized_email,
        actor_role_override="Public Signup",
        action="ACCESS_REQUEST_SUBMITTED",
        entity_type="access_request",
        entity_id=req.id,
        new_value={
            "email": req.email,
            "requested_role": req.requested_role.value,
            "requested_partner_ids": req.requested_partner_ids,
        },
    )
    db.commit()
    db.refresh(req)
    return req


@router.get("/access-requests", response_model=list[AccessRequestResponse])
def list_access_requests(
    status_filter: AccessRequestStatusEnum | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN)),
) -> list[AccessRequest]:
    """Admin-only: list access/signup requests."""
    query = db.query(AccessRequest)
    if status_filter is not None:
        query = query.filter(AccessRequest.status == status_filter)
    return query.order_by(AccessRequest.id.desc()).all()


@router.post("/access-requests/{request_id}/decide", response_model=AccessRequestResponse)
def decide_access_request(
    request_id: int,
    decision: AccessRequestDecision,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(RoleEnum.ADMIN)),
) -> AccessRequest:
    """Admin-only: approve (assigning permitted role & partner scope) or reject a signup request."""
    req = db.query(AccessRequest).filter(AccessRequest.id == request_id).first()
    if req is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Access request not found",
        )
    if req.status != AccessRequestStatusEnum.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Access request is already {req.status.value}",
        )

    now = datetime.now(timezone.utc)
    if decision.approve:
        if db.query(User).filter(User.email == req.email).first() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists",
            )
        final_role = decision.assigned_role or req.requested_role
        final_partner_ids = (
            decision.assigned_partner_ids
            if decision.assigned_partner_ids is not None
            else req.requested_partner_ids
        )
        new_user = User(
            email=req.email,
            full_name=req.full_name,
            hashed_password=req.hashed_password,
            role=final_role,
            partner_ids=final_partner_ids,
            is_active=True,
        )
        db.add(new_user)
        db.flush()

        req.status = AccessRequestStatusEnum.APPROVED
        req.assigned_role = final_role
        req.assigned_partner_ids = final_partner_ids
        req.reviewed_by_user_id = admin_user.id
        req.reviewed_by_email = admin_user.email
        req.review_comment = decision.comment
        req.reviewed_at = now

        log_audit_event(
            db,
            actor=admin_user,
            action="ACCESS_REQUEST_APPROVED",
            entity_type="access_request",
            entity_id=req.id,
            new_value={
                "email": req.email,
                "assigned_role": final_role.value,
                "assigned_partner_ids": final_partner_ids,
                "user_id": new_user.id,
            },
        )
        log_audit_event(
            db,
            actor=admin_user,
            action="USER_CREATED",
            entity_type="user",
            entity_id=new_user.id,
            new_value={
                "email": new_user.email,
                "role": new_user.role.value,
                "partner_ids": new_user.partner_ids,
                "source": f"access_request:{req.id}",
            },
        )
    else:
        req.status = AccessRequestStatusEnum.REJECTED
        req.reviewed_by_user_id = admin_user.id
        req.reviewed_by_email = admin_user.email
        req.review_comment = decision.comment
        req.reviewed_at = now
        log_audit_event(
            db,
            actor=admin_user,
            action="ACCESS_REQUEST_REJECTED",
            entity_type="access_request",
            entity_id=req.id,
            new_value={"email": req.email, "comment": decision.comment},
        )

    db.commit()
    db.refresh(req)
    return req
