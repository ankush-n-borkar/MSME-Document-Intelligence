from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
import psycopg

from app.api.deps import get_current_user, require_roles
from app.core.security import hash_password
from app.repositories.postgresql.user_repo import UserRepository
from app.schemas.user import UserCreate, UserRead, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=list[UserRead], summary="List registered users")
def list_users(
    business_id: int | None = Query(None, ge=1),
    _current_user: dict[str, Any] = Depends(get_current_user),
):
    """Return user directory fields without exposing password hashes."""
    return [UserRead(**row) for row in UserRepository.list_users(business_id)]


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED, summary="Create a user account")
def create_user(
    payload: UserCreate,
    _admin: dict[str, Any] = Depends(require_roles("admin")),
):
    """Administrator-only endpoint to create a new user with a hashed password and role."""
    if UserRepository.get_user_by_email(payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A user with email '{payload.email}' already exists.",
        )
    try:
        created = UserRepository.create_user(
            business_id=payload.business_id,
            name=payload.name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            role=payload.role,
            phone=payload.phone,
        )
    except psycopg.errors.ForeignKeyViolation as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Invalid business_id {payload.business_id}.",
        ) from exc
    return UserRead(**created)


@router.put("/{user_id}", response_model=UserRead, summary="Update user details, role, or status")
def update_user(
    user_id: int,
    payload: UserUpdate,
    admin: dict[str, Any] = Depends(require_roles("admin")),
):
    """Administrator-only endpoint to edit user details, assign roles, or activate/deactivate accounts."""
    existing = UserRepository.get_user_by_id(user_id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found.")
    if int(admin["user_id"]) == user_id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own administrator account.",
        )
    if payload.email and payload.email.strip().lower() != existing["email"].lower():
        conflict = UserRepository.get_user_by_email(payload.email)
        if conflict and int(conflict["user_id"]) != user_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A user with email '{payload.email}' already exists.",
            )
    updated = UserRepository.update_user(
        user_id,
        business_id=payload.business_id,
        name=payload.name,
        email=payload.email,
        role=payload.role,
        phone=payload.phone,
        is_active=payload.is_active,
    )
    return UserRead(**updated)  # type: ignore[arg-type]
