from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.api.deps import get_current_user
from app.repositories.postgresql.supplier_repo import SupplierRepository
from app.schemas.supplier import SupplierRead

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.get("", response_model=list[SupplierRead], summary="List suppliers")
def list_suppliers(
    business_id: int | None = Query(None, description="Filter by business ID"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """Retrieve suppliers registered in the system, optionally filtered by business."""
    rows = SupplierRepository.list_suppliers(
        business_id=business_id,
        limit=limit,
        offset=offset
    )
    return [SupplierRead(**r) for r in rows]


@router.get("/{supplier_id}", response_model=SupplierRead, summary="Get supplier by ID")
def get_supplier(
    supplier_id: int,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """Retrieve supplier details by primary key."""
    row = SupplierRepository.get_supplier_by_id(supplier_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier with ID {supplier_id} not found"
        )
    return SupplierRead(**row)
