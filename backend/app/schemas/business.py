from datetime import datetime
from pydantic import BaseModel, ConfigDict


class BusinessBase(BaseModel):
    business_name: str
    gstin: str | None = None
    industry_type: str | None = None
    phone: str | None = None
    address: str | None = None


class BusinessRead(BusinessBase):
    business_id: int
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
