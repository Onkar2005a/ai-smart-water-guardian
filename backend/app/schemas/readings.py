from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, model_validator

from backend.app.schemas.common import ORMModel, Page

SensorCode = Literal["ph", "tds", "turbidity", "temperature", "water_level"]
QualityStatus = Literal["valid", "missing", "invalid", "out_of_range", "sensor_error", "uncalibrated"]


class ReadingInput(BaseModel):
    sensor_code: SensorCode
    sensor_slot: str = Field(default="default", max_length=64)
    value: Decimal | None = Field(default=None, max_digits=18, decimal_places=6, allow_inf_nan=False)
    unit: str | None = Field(default=None, max_length=32)
    sensor_status: QualityStatus = "valid"

    @model_validator(mode="after")
    def missing_is_null(self) -> "ReadingInput":
        if self.sensor_status == "missing" and self.value is not None:
            raise ValueError("Missing readings must have a null value")
        if self.sensor_status == "valid" and self.value is None:
            raise ValueError("Valid readings require a value")
        return self


class ReadingBatchInput(BaseModel):
    schema_version: str = Field(default="1", max_length=32)
    device_id: UUID
    sequence: int | None = Field(default=None, ge=0)
    observed_at: AwareDatetime
    readings: list[ReadingInput] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def unique_sensor_slots(self) -> "ReadingBatchInput":
        keys = [(r.sensor_code, r.sensor_slot) for r in self.readings]
        if len(keys) != len(set(keys)):
            raise ValueError("Each configured sensor slot may appear only once per batch")
        return self


class SiteReadingBatchInput(BaseModel):
    """Explicit manual/imported/simulated observations; never hardware telemetry."""
    schema_version: str = Field(default="1", max_length=32)
    source_kind: Literal["manual", "simulated", "imported"]
    source_reference: str = Field(min_length=1, max_length=256)
    observed_at: AwareDatetime
    readings: list[ReadingInput] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def unique_sensor_slots(self) -> "SiteReadingBatchInput":
        keys = [(r.sensor_code, r.sensor_slot) for r in self.readings]
        if len(keys) != len(set(keys)):
            raise ValueError("Each sensor code/slot may appear only once per batch")
        return self


class WaterReadingOut(ORMModel):
    id: UUID
    reading_batch_id: UUID
    device_sensor_id: UUID | None
    sensor_catalog_id: UUID
    observed_at: datetime
    raw_value: Decimal | None
    raw_unit: str | None
    normalized_value: Decimal | None
    normalized_unit: str | None
    quality_status: str
    sensor_code: str | None = None
    sensor_slot: str | None = None


class ReadingBatchOut(ORMModel):
    id: UUID
    site_id: UUID
    device_id: UUID | None
    source_kind: str
    observed_at: datetime
    received_at: datetime
    payload_schema_version: str
    readings: list[WaterReadingOut]


class ReadingPage(Page[ReadingBatchOut]):
    pass


class SensorValue(BaseModel):
    sensor_code: str
    value: Decimal | None
    unit: str
    quality_status: str
    observed_at: datetime
    source_kind: str


class DashboardSummary(BaseModel):
    site_id: UUID
    generated_at: datetime
    latest_observed_at: datetime | None
    readings: list[SensorValue]
    open_alert_count: int
    online_device_count: int
    total_device_count: int
    note: str = "Observed telemetry summary only; not a water safety assessment."


class ReadingStatistics(BaseModel):
    sensor_code: str
    unit: str
    count: int
    minimum: Decimal | None
    maximum: Decimal | None
    mean: Decimal | None
