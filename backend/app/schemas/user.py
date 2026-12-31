from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class UserRead(BaseModel):
    user_id: int
    business_id: int
    name: str
    email: str
    role: str
    phone: str | None = None
    business_name: str
    is_active: bool = True
    last_login_at: datetime | None = None
    created_at: datetime | None = None
    permissions: list[str] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    business_id: int = Field(..., ge=1)
    name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="staff", pattern="^(admin|manager|reviewer|staff)$")
    phone: str | None = Field(default=None, max_length=20)


class UserUpdate(BaseModel):
    business_id: int | None = Field(default=None, ge=1)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    email: str | None = Field(default=None, min_length=5, max_length=200)
    role: str | None = Field(default=None, pattern="^(admin|manager|reviewer|staff)$")
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None
