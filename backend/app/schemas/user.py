from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserRead(BaseModel):
    user_id: int
    business_id: int
    name: str
    email: str
    role: str
    phone: str | None = None
    business_name: str
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
