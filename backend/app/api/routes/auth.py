from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import RoleEnum, User
from app.schemas.auth import LoginRequest, TokenResponse, UserCreate, UserResponse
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
