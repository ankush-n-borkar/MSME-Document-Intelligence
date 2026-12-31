from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
import psycopg

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.mongodb.user_auth_repo import MongoUserAuthRepository
from app.repositories.postgresql.user_repo import UserRepository
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    SetupAdminRequest,
    SetupStatusResponse,
    TokenResponse,
)
from app.schemas.user import UserRead

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/setup-status", response_model=SetupStatusResponse, summary="Check initial admin setup status")
def get_setup_status():
    """Return whether initial administrator setup is required."""
    needs_setup = not UserRepository.has_configured_admin()
    return SetupStatusResponse(
        needs_setup=needs_setup,
        message=(
            "Initial administrator setup is required before signing in."
            if needs_setup
            else "Administrator account is configured."
        ),
    )


@router.post(
    "/setup-admin",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create the initial administrator account",
)
def setup_initial_admin(payload: SetupAdminRequest):
    """Create the first administrator account when no login-enabled admin exists yet."""
    if UserRepository.has_configured_admin():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An administrator account is already configured. Sign in or ask an admin to create users.",
        )
    pwd_hash = hash_password(payload.password)
    existing = UserRepository.get_user_by_email(payload.email)
    if existing:
        UserRepository.update_password(int(existing["user_id"]), pwd_hash)
        user = UserRepository.update_user(
            int(existing["user_id"]),
            name=payload.name,
            role="admin",
            phone=payload.phone,
            is_active=True,
        )
    else:
        try:
            user = UserRepository.create_user(
                business_id=payload.business_id,
                name=payload.name,
                email=payload.email,
                password_hash=pwd_hash,
                role="admin",
                phone=payload.phone,
            )
        except psycopg.errors.ForeignKeyViolation as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid business_id {payload.business_id}.",
            ) from exc

    assert user is not None
    UserRepository.record_login(int(user["user_id"]))
    token, expires_at = create_access_token(
        {"sub": str(user["user_id"]), "email": user["email"], "role": user["role"]},
        settings.JWT_SECRET_KEY,
        expires_minutes=settings.JWT_EXPIRE_MINUTES,
    )
    return TokenResponse(access_token=token, expires_at=expires_at, user=UserRead(**user))


@router.post("/login", response_model=TokenResponse, summary="Authenticate with email and password")
def login(payload: LoginRequest):
    """Verify email and password hash and issue a signed JWT."""
    user = UserRepository.get_user_by_email(payload.email, include_password_hash=True)
    if not user or not verify_password(payload.password, user.get("password_hash") or ""):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )
    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact an administrator.",
        )

    UserRepository.record_login(int(user["user_id"]))
    ttl = settings.JWT_REMEMBER_EXPIRE_MINUTES if payload.remember_me else settings.JWT_EXPIRE_MINUTES
    token, expires_at = create_access_token(
        {"sub": str(user["user_id"]), "email": user["email"], "role": user["role"]},
        settings.JWT_SECRET_KEY,
        expires_minutes=ttl,
    )
    safe_user = {k: v for k, v in user.items() if k != "password_hash"}
    return TokenResponse(access_token=token, expires_at=expires_at, user=UserRead(**safe_user))


@router.post("/logout", summary="Sign out and revoke current session token")
def logout(current_user: dict[str, Any] = Depends(get_current_user)):
    claims = current_user.get("_token_claims") or {}
    jti = claims.get("jti")
    exp = claims.get("exp")
    if jti and exp:
        try:
            MongoUserAuthRepository.revoke_token(str(jti), int(exp))
        except Exception:
            pass
    return {"success": True, "message": "Signed out successfully."}


@router.get("/me", response_model=UserRead, summary="Get authenticated user profile")
def get_me(current_user: dict[str, Any] = Depends(get_current_user)):
    safe_user = {k: v for k, v in current_user.items() if k != "_token_claims"}
    return UserRead(**safe_user)


@router.put("/profile", response_model=UserRead, summary="Update current user profile")
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    updated = UserRepository.update_user(
        int(current_user["user_id"]),
        name=payload.name,
        phone=payload.phone,
    )
    return UserRead(**updated)  # type: ignore[arg-type]


@router.post("/change-password", summary="Change current user password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    user_with_hash = UserRepository.get_user_by_id(
        int(current_user["user_id"]),
        include_password_hash=True,
    )
    if not user_with_hash or not verify_password(
        payload.current_password,
        user_with_hash.get("password_hash") or "",
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    UserRepository.update_password(int(current_user["user_id"]), hash_password(payload.new_password))
    return {"success": True, "message": "Password updated successfully."}
