from datetime import datetime
from typing import Literal
from uuid import UUID

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from backend.app.schemas.common import ORMModel


class SiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    site_type: str = Field(pattern="^(domestic|industrial)$")
    timezone_name: str = Field(default="UTC", max_length=64)
    owner_email: EmailStr | None = None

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


class DomesticSiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    timezone_name: str = Field(default="UTC", max_length=64)
    connection_mode: Literal["hardware", "simulation"]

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


class IndustrialSiteRequestCreate(DomesticSiteCreate):
    """Request creation is always industrial; requesters cannot select a role."""


class SiteProvisioningDecision(BaseModel):
    review_note: str | None = Field(default=None, max_length=1000)


class SiteProvisioningRequestOut(ORMModel):
    id: UUID
    requester_user_id: UUID
    requester_email: EmailStr | None = None
    requester_display_name: str | None = None
    site_type: Literal["industrial"]
    site_name: str
    timezone_name: str
    connection_mode: Literal["hardware", "simulation"]
    status: Literal["pending", "approved", "rejected"]
    requested_at: datetime
    reviewed_at: datetime | None
    reviewed_by_user_id: UUID | None
    review_note: str | None
    approved_site_id: UUID | None


class MembershipCreate(BaseModel):
    user_id: UUID | None = None
    user_email: EmailStr | None = None
    role_code: Literal["operator", "viewer"]

    @model_validator(mode="after")
    def require_one_user_identifier(self) -> "MembershipCreate":
        if (self.user_id is None) == (self.user_email is None):
            raise ValueError("Provide exactly one of user_id or user_email")
        return self


class MembershipOut(ORMModel):
    id: UUID
    site_id: UUID
    user_id: UUID
    role_id: UUID
    granted_at: datetime
    user_email: EmailStr
    display_name: str
    role_code: Literal["owner", "operator", "viewer"]
