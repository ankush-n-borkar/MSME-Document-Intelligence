from app.repositories.postgresql.dashboard_repo import DashboardRepository
from app.schemas.dashboard import DashboardAnalytics, DashboardStatistics, RecentDocumentRead


class DashboardService:
    @staticmethod
    def get_statistics(business_id: int | None = None) -> DashboardStatistics:
        stats = DashboardRepository.get_statistics(business_id=business_id)
        return DashboardStatistics(**stats)

    @staticmethod
    def get_recent_documents(limit: int = 10, business_id: int | None = None) -> list[RecentDocumentRead]:
        rows = DashboardRepository.get_recent_documents(limit=limit, business_id=business_id)
        return [RecentDocumentRead(**r) for r in rows]

    @staticmethod
    def get_analytics(business_id: int | None = None) -> DashboardAnalytics:
        return DashboardAnalytics(**DashboardRepository.get_analytics(business_id=business_id))
