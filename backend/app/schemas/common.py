from typing import Generic, TypeVar, Any
from pydantic import BaseModel

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    success: bool = True
    message: str = "Operation successful"
    data: T | None = None


class PaginatedResponse(BaseModel, Generic[T]):
    total: int
    items: list[T]
    page: int = 1
    page_size: int = 50
