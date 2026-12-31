from datetime import datetime
from pydantic import BaseModel, ConfigDict


class SupplierBase(BaseModel):
    business_id: int
    supplier_name: str
    gstin: str | None = None
    contact_person: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None


class SupplierRead(SupplierBase):
    supplier_id: int
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
