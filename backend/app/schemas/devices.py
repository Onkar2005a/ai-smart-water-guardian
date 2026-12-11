from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from backend.app.schemas.common import ORMModel


class DeviceCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)
    firmware_version: str | None = Field(default=None, max_length=64)

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Display name is required")
        return value


class DeviceUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    enabled: bool | None = None

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Display name is required")
        return value


class DeviceOut(ORMModel):
    id: UUID
    site_id: UUID
    device_key_id: str
    display_name: str
    status: str
    firmware_version: str | None
    last_seen_at: datetime | None


class DeviceProvisioned(DeviceOut):
    device_secret: str


class SensorConfiguration(BaseModel):
    sensor_code: str = Field(pattern="^(ph|tds|turbidity|temperature|water_level)$")
    sensor_slot: str = Field(default="default", min_length=1, max_length=64)
    model: str | None = Field(default=None, max_length=128)
    serial_number: str | None = Field(default=None, max_length=128)

    @field_validator("sensor_slot")
    @classmethod
    def clean_sensor_slot(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Sensor slot is required")
        return value


class DeviceSensorOut(BaseModel):
    id: UUID
    sensor_catalog_id: UUID
    sensor_code: str
    canonical_unit: str
    sensor_slot: str
    model: str | None
    serial_number: str | None
    installed_at: datetime


class DeviceHeartbeatOut(BaseModel):
    device_id: UUID
    status: str
    last_seen_at: datetime


class DeviceHeartbeat(BaseModel):
    firmware_version: str | None = Field(default=None, max_length=64)
    observed_at: AwareDatetime


class DeviceCommandOut(ORMModel):
    id: UUID
    command_type: str
    status: str
    created_at: datetime
    expires_at: datetime | None


class DeviceCommandAcknowledgementInput(BaseModel):
    device_sequence: int | None = Field(default=None, ge=0)
    acknowledged_at: AwareDatetime
    result_code: str = Field(min_length=1, max_length=64)
    response: dict | None = None
