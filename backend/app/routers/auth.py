"""Authentication and user management routes (JWT + RBAC)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, TokenOut, UserCreate, UserOut
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/auth", tags=["Auth & Users"])


@router.post("/bootstrap-owner", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def bootstrap_owner(payload: UserCreate, db: Session = Depends(get_db)) -> TokenOut:
    """Create the initial Owner account once when the users table is empty."""
    user_count = db.scalar(select(func.count(User.id))) or 0
    if user_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Owner already bootstrapped. Use /auth/users as an authenticated owner.",
        )
    if payload.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Initial bootstrap account must have role='owner'.",
        )

    user = User(
        username=payload.username.strip(),
        full_name=payload.full_name.strip(),
        role="owner",
        assigned_stage=None,
        preferred_language=payload.preferred_language,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        user_id=user.id,
        action="owner_bootstrapped",
        entity_type="user",
        entity_id=user.id,
        details={"username": user.username},
    )
    db.commit()
    db.refresh(user)
    return TokenOut(access_token=create_access_token(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
        )
    return TokenOut(access_token=create_access_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("owner", "manager")),
) -> UserOut:
    """Create Manager or Stage Lead accounts (only Owner can create another Owner)."""
    if payload.role == "owner" and current_user.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an owner can create another owner account.",
        )

    existing = db.scalar(select(User).where(User.username == payload.username.strip()))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists.")

    user = User(
        username=payload.username.strip(),
        full_name=payload.full_name.strip(),
        role=payload.role,
        assigned_stage=payload.assigned_stage,
        preferred_language=payload.preferred_language,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="user_created",
        entity_type="user",
        entity_id=user.id,
        details={"username": user.username, "role": user.role},
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("owner", "manager")),
) -> list[UserOut]:
    users = db.scalars(select(User).order_by(User.id)).all()
    return [UserOut.model_validate(u) for u in users]
