from datetime import datetime
from uuid import UUID

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from backend.app.schemas.common import ORMModel


class RegisterRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Display name is required")
        return value

    @field_validator("password")
    @classmethod
    def reject_common_passwords(cls, value: str) -> str:
        if value.strip().lower() in {"password12345", "changeme12345", "qwerty123456"}:
            raise ValueError("Choose a less common password")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    csrf_token: str


class UserProfile(ORMModel):
    id: UUID
    email: EmailStr
    display_name: str
    is_active: bool


class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class SiteRole(BaseModel):
    site_id: UUID
    role_code: Literal["owner", "operator", "viewer"]


class CurrentUser(UserProfile):
    global_roles: list[str]
    site_ids: list[UUID]
    site_roles: list[SiteRole]
    created_at: datetime
