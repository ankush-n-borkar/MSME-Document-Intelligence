from datetime import datetime
from pydantic import BaseModel


class StatusCount(BaseModel):
    status: str
    count: int


class TypeCount(BaseModel):
    type_name: str
    count: int


class DashboardStatistics(BaseModel):
    total_documents: int
    total_invoices: int
    total_purchase_orders: int
    total_delivery_challans: int
    total_suppliers: int
    total_products: int
    avg_confidence_score: float
    total_invoice_spend: float
    documents_by_status: list[StatusCount]
    documents_by_type: list[TypeCount]
    documents_by_review_status: list[StatusCount]


class MonthlyActivity(BaseModel):
    month: str
    total_documents: int
    invoices: int
    purchase_orders: int


class SupplierSpend(BaseModel):
    supplier_name: str
    spend: float
    invoice_count: int


class BusinessAnalytics(BaseModel):
    business_id: int
    business_name: str
    document_count: int
    invoice_spend: float


class ConfidenceBucket(BaseModel):
    range: str
    count: int


class DashboardAnalytics(BaseModel):
    success_rate: float
    completed_documents: int
    total_documents: int
    total_invoice_spend: float
    invoice_count: int
    average_confidence_score: float
    supplier_count: int
    business_count: int
    monthly_activity: list[MonthlyActivity]
    supplier_spend: list[SupplierSpend]
    business_summary: list[BusinessAnalytics]
    confidence_distribution: list[ConfidenceBucket]


class RecentDocumentRead(BaseModel):
    document_id: int
    file_name: str
    file_type: str
    type_name: str | None = None
    status: str
    confidence_score: float | None = None
    upload_date: datetime
    uploaded_by: str | None = None
    business_name: str | None = None
    total_amount: float | None = None
