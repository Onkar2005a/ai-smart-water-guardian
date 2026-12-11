from datetime import datetime
from uuid import UUID

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.common import ORMModel


class SiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    site_type: str = Field(pattern="^(domestic|industrial)$")
    timezone_name: str = Field(default="UTC", max_length=64)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Site name is required")
        return value

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("timezone_name must be a recognized IANA timezone") from exc
        return value


class SiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Site name is required")
        return value


class SiteOut(ORMModel):
    id: UUID
    name: str
    site_type: str
    timezone_name: str
    is_active: bool
    created_at: datetime


class MembershipCreate(BaseModel):
    user_id: UUID
    role_code: str = Field(pattern="^(operator|viewer)$")


class MembershipOut(ORMModel):
    id: UUID
    site_id: UUID
    user_id: UUID
    role_id: UUID
    granted_at: datetime
