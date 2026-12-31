from fastapi import APIRouter, HTTPException, Query, status
from app.repositories.postgresql.business_repo import BusinessRepository
from app.schemas.business import BusinessRead

router = APIRouter(prefix="/businesses", tags=["Business"])


@router.get("", response_model=list[BusinessRead], summary="List all registered businesses")
def list_businesses(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """Retrieve list of MSME enterprises registered in the system."""
    rows = BusinessRepository.list_businesses(limit=limit, offset=offset)
    return [BusinessRead(**r) for r in rows]


@router.get("/{business_id}", response_model=BusinessRead, summary="Get business by ID")
def get_business(business_id: int):
    """Retrieve detailed business entity by primary key."""
    row = BusinessRepository.get_business_by_id(business_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business with ID {business_id} not found"
        )
    return BusinessRead(**row)
