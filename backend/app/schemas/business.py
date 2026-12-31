import re
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
PIN_PATTERN = re.compile(r"^[1-9][0-9]{5}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^[+\d][\d\s\-()]{8,19}$")


class BusinessBase(BaseModel):
    business_name: str
    gstin: str | None = None
    industry_type: str | None = None
    phone: str | None = None
    address: str | None = None


class BusinessCreate(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=200)
    industry_type: str = Field(..., min_length=2, max_length=100)
    gstin: str | None = Field(default=None, max_length=15)
    address: str | None = Field(default=None, max_length=300)
    city: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    pin_code: str = Field(..., min_length=6, max_length=6)
    phone: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=200)

    @field_validator("business_name", "industry_type", "city", "state", mode="before")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("Field cannot be empty")
        return cleaned

    @field_validator("address", mode="before")
    @classmethod
    def normalize_optional_address(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("gstin", mode="before")
    @classmethod
    def validate_gstin(cls, value: str | None) -> str | None:
        if value is None or not str(value).strip():
            return None
        cleaned = str(value).strip().upper()
        if not GSTIN_PATTERN.match(cleaned):
            raise ValueError("GSTIN must be a valid 15-character Indian GSTIN (e.g. 27AABCU9603R1ZM)")
        return cleaned

    @field_validator("pin_code", mode="before")
    @classmethod
    def validate_pin(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not PIN_PATTERN.match(cleaned):
            raise ValueError("PIN Code must be a valid 6-digit Indian postal code")
        return cleaned

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is None or not str(value).strip():
            return None
        cleaned = str(value).strip()
        digits = re.sub(r"\D", "", cleaned)
        if not PHONE_PATTERN.match(cleaned) or len(digits) < 10 or len(digits) > 15:
            raise ValueError("Contact number must contain 10 to 15 digits")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None or not str(value).strip():
            return None
        cleaned = str(value).strip().lower()
        if not EMAIL_PATTERN.match(cleaned):
            raise ValueError("Email address format is invalid")
        return cleaned


class BusinessRead(BusinessBase):
    business_id: int
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
