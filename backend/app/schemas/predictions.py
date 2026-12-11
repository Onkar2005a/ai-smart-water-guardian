from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class PredictionOut(BaseModel):
    id: UUID
    model_name: str
    model_version: str
    output_kind: str
    predicted_value: Decimal | None
    predicted_unit: str | None
    predicted_label: str | None
    confidence: Decimal | None
    generated_at: datetime
    limitations: str | None
    probabilities: dict[str, Decimal]


class InferenceStatus(BaseModel):
    status: Literal["available", "model_unavailable"]
    model_name: str | None = None
    model_version: str | None = None
    message: str
