from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
import psycopg
from app.api.deps import get_current_user, require_roles
from app.repositories.postgresql.business_repo import BusinessRepository, DuplicateBusinessError
from app.schemas.business import BusinessCreate, BusinessRead

router = APIRouter(prefix="/businesses", tags=["Business"])


@router.get("", response_model=list[BusinessRead], summary="List all registered businesses")
def list_businesses(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """Retrieve list of MSME enterprises registered in the system."""
    rows = BusinessRepository.list_businesses(limit=limit, offset=offset)
    return [BusinessRead(**r) for r in rows]


@router.post(
    "",
    response_model=BusinessRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new MSME enterprise"
)
def create_business(
    payload: BusinessCreate,
    _user: dict[str, Any] = Depends(require_roles("admin", "manager")),
):
    """Register a new MSME enterprise and its primary admin user in PostgreSQL."""
    try:
        created = BusinessRepository.create_business(**payload.model_dump())
        return BusinessRead(**created)
    except DuplicateBusinessError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A business with this GSTIN or email already exists.",
        ) from exc


@router.get("/{business_id}", response_model=BusinessRead, summary="Get business by ID")
def get_business(
    business_id: int,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """Retrieve detailed business entity by primary key."""
    row = BusinessRepository.get_business_by_id(business_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business with ID {business_id} not found"
        )
    return BusinessRead(**row)
