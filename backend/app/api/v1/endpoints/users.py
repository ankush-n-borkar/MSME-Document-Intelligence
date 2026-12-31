from fastapi import APIRouter, Query

from app.repositories.postgresql.user_repo import UserRepository
from app.schemas.user import UserRead

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=list[UserRead], summary="List registered users")
def list_users(business_id: int | None = Query(None, ge=1)):
    """Return user directory fields without exposing password hashes."""
    return [UserRead(**row) for row in UserRepository.list_users(business_id)]
