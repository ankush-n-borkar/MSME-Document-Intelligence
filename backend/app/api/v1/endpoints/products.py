from typing import Any
from fastapi import APIRouter, Depends, Query
from app.api.deps import get_current_user
from app.repositories.postgresql.product_repo import ProductRepository
from app.schemas.product import ProductRead

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=list[ProductRead], summary="List products")
def list_products(
    supplier_id: int | None = Query(None, description="Filter by supplier ID"),
    category: str | None = Query(None, description="Filter by category"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """Retrieve product catalog with optional supplier or category filtering."""
    rows = ProductRepository.list_products(
        supplier_id=supplier_id,
        category=category,
        limit=limit,
        offset=offset
    )
    return [ProductRead(**r) for r in rows]
