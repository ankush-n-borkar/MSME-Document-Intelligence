from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ProductBase(BaseModel):
    product_name: str
    supplier_id: int | None = None
    hsn_code: str | None = None
    unit: str | None = None
    category: str | None = None


class ProductRead(ProductBase):
    product_id: int
    supplier_name: str | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
