from typing import Any
from fastapi import APIRouter, Depends, Query
from app.api.deps import get_current_user
from app.services.dashboard_service import DashboardService
from app.schemas.dashboard import DashboardAnalytics, DashboardStatistics, RecentDocumentRead

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/statistics",
    response_model=DashboardStatistics,
    summary="Get aggregated dashboard statistics"
)
def get_dashboard_statistics(
    business_id: int | None = Query(None, ge=1),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """
    Retrieve real-time metrics: document counts, invoice totals,
    breakdowns by classification type, processing statuses, and average confidence score.
    """
    return DashboardService.get_statistics(business_id=business_id)


@router.get(
    "/recent-documents",
    response_model=list[RecentDocumentRead],
    summary="Get recently uploaded documents"
)
def get_recent_documents(
    limit: int = Query(10, ge=1, le=50),
    business_id: int | None = Query(None, ge=1),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """Retrieve the latest uploaded documents with processing status and enterprise metadata."""
    return DashboardService.get_recent_documents(limit=limit, business_id=business_id)


@router.get(
    "/analytics",
    response_model=DashboardAnalytics,
    summary="Get SQL-aggregated analytics for dashboard charts"
)
def get_dashboard_analytics(
    business_id: int | None = Query(None, ge=1),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """Return monthly activity, business/supplier totals, and confidence buckets."""
    return DashboardService.get_analytics(business_id=business_id)
