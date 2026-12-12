import json
from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, field_validator
from backend.app.schemas.common import ORMModel


class AlertCreate(BaseModel):
    alert_type: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    severity: str = Field(pattern="^(info|warning|critical)$")
    source_reading_id: UUID | None = None
    source_prediction_id: UUID | None = None
    policy_version: str | None = Field(default=None, max_length=64)

    @field_validator("alert_type", "title")
    @classmethod
    def clean_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value must not be blank")
        return value


class AlertOut(ORMModel):
    id: UUID
    site_id: UUID
    severity: str
    status: str
    alert_type: str
    title: str
    description: str | None
    created_at: datetime
    resolved_at: datetime | None


class CycleCreate(BaseModel):
    device_id: UUID | None = None
    started_at: AwareDatetime
    ended_at: AwareDatetime | None = None
    status: str = Field(pattern="^(planned|running|completed|aborted)$")
    treatment_method: str | None = Field(default=None, max_length=128)
    before_reading_batch_id: UUID | None = None
    after_reading_batch_id: UUID | None = None
    notes: str | None = Field(default=None, max_length=2000)


class CycleOut(ORMModel):
    id: UUID
    site_id: UUID
    device_id: UUID | None
    started_at: datetime
    ended_at: datetime | None
    status: str
    treatment_method: str | None
    before_reading_batch_id: UUID | None
    after_reading_batch_id: UUID | None


class FilterMaintenanceCreate(BaseModel):
    device_id: UUID
    filter_type: str = Field(min_length=1, max_length=128)
    filter_serial_number: str | None = Field(default=None, max_length=128)
    installed_at: AwareDatetime
    performed_at: AwareDatetime
    action: str = Field(pattern="^(inspection|replacement|cleaning|other)$")
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("filter_type")
    @classmethod
    def clean_filter_type(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Filter type is required")
        return value


class FilterMaintenanceOut(ORMModel):
    id: UUID
    filter_assembly_id: UUID
    performed_at: datetime
    action: str
    notes: str | None


class FilterAssemblyOut(BaseModel):
    id: UUID
    device_id: UUID
    device_name: str
    filter_type: str
    serial_number: str | None
    installed_at: datetime
    last_maintenance_at: datetime | None
    last_maintenance_action: str | None


class CalibrationCreate(BaseModel):
    calibrated_at: AwareDatetime
    valid_from: AwareDatetime
    valid_until: AwareDatetime | None = None
    method: str = Field(min_length=1, max_length=128)
    reference: str | None = Field(default=None, max_length=256)
    record_uri: str | None = Field(default=None, max_length=512)
    notes: str | None = Field(default=None, max_length=2000)


class CalibrationOut(ORMModel):
    id: UUID
    device_sensor_id: UUID
    calibrated_at: datetime
    valid_from: datetime
    valid_until: datetime | None
    method: str
    reference: str | None
    notes: str | None


class PreferenceUpdate(BaseModel):
    value: dict | list | str | int | float | bool | None

    @field_validator("value")
    @classmethod
    def require_json_value(cls, value):
        try:
            json.dumps(value, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("Preference must contain valid JSON values") from exc
        return value


class PreferenceOut(BaseModel):
    preference_key: str
    value: dict | list | str | int | float | bool | None
    updated_at: datetime
