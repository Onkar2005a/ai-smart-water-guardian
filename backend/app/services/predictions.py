"""ML integration boundary. Artifacts and model training are owned by ``ml/``."""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import ModelVersion, Prediction, PredictionProbability, ReadingBatch, SensorCatalog


class Predictor(Protocol):
    def predict(self, features: dict[str, Any]) -> dict[str, Any]: ...


@dataclass(frozen=True)
class RegisteredModel:
    name: str
    version: str
    feature_schema_version: str
    predictor: Predictor


class ModelRegistry(Protocol):
    def load_validated(self, model_name: str, version: str | None = None) -> RegisteredModel | None: ...


class PredictionRepository(Protocol):
    def persist(self, *, site_id: UUID, model_name: str, model_version: str, result: dict[str, Any], provenance: dict[str, Any]) -> UUID: ...


class ModelArtifactError(RuntimeError):
    pass


class SqlAlchemyModelRegistry:
    """Load only checksum-matched, validated local artifacts under the configured directory."""

    def __init__(self, db: Session, model_dir: Path, artifact_loader: Callable[[Path], Predictor]):
        self.db = db
        self.model_dir = model_dir.resolve()
        self.artifact_loader = artifact_loader

    def load_validated(self, model_name: str, version: str | None = None) -> RegisteredModel | None:
        query = select(ModelVersion).where(ModelVersion.model_name == model_name, ModelVersion.status == "validated")
        if version is not None:
            query = query.where(ModelVersion.version == version)
        else:
            query = query.order_by(ModelVersion.updated_at.desc())
        record = self.db.scalar(query)
        if record is None:
            return None
        if not record.artifact_uri or not record.artifact_checksum_sha256:
            raise ModelArtifactError("validated model is missing artifact metadata")
        candidate = (self.model_dir / record.artifact_uri).resolve()
        if not candidate.is_relative_to(self.model_dir) or not candidate.is_file():
            raise ModelArtifactError("model artifact path is missing or outside the configured directory")
        checksum = hashlib.sha256()
        try:
            with candidate.open("rb") as artifact:
                for block in iter(lambda: artifact.read(1024 * 1024), b""):
                    checksum.update(block)
        except OSError as exc:
            raise ModelArtifactError("model artifact could not be read") from exc
        digest = checksum.hexdigest()
        if digest.casefold() != record.artifact_checksum_sha256.casefold():
            raise ModelArtifactError("model artifact checksum does not match registry metadata")
        try:
            predictor = self.artifact_loader(candidate)
        except Exception as exc:
            raise ModelArtifactError("model artifact could not be loaded") from exc
        return RegisteredModel(record.model_name, record.version, record.feature_schema_version, predictor)


class SqlAlchemyPredictionRepository:
    def __init__(self, db: Session):
        self.db = db

    def persist(self, *, site_id: UUID, model_name: str, model_version: str, result: dict[str, Any], provenance: dict[str, Any]) -> UUID:
        model = self.db.scalar(select(ModelVersion).where(ModelVersion.model_name == model_name,
                                                           ModelVersion.version == model_version,
                                                           ModelVersion.status == "validated"))
        if model is None:
            raise ValueError("model version is not registered as validated")
        input_batch_id = provenance.get("input_reading_batch_id")
        if input_batch_id:
            input_batch_id = UUID(str(input_batch_id))
            if self.db.scalar(select(ReadingBatch.id).where(ReadingBatch.id == input_batch_id, ReadingBatch.site_id == site_id)) is None:
                raise ValueError("prediction input batch does not belong to the requested site")
        target_sensor_id = result.get("target_sensor_catalog_id")
        if target_sensor_id:
            target_sensor_id = UUID(str(target_sensor_id))
            if self.db.get(SensorCatalog, target_sensor_id) is None:
                raise ValueError("prediction target sensor is not registered")
        prediction = Prediction(
            site_id=site_id, model_version_id=model.id, target_sensor_catalog_id=target_sensor_id,
            input_reading_batch_id=input_batch_id, output_kind=result["output_kind"],
            predicted_value=Decimal(str(result["predicted_value"])) if result.get("predicted_value") is not None else None,
            predicted_unit=result.get("predicted_unit"), predicted_label=result.get("predicted_label"),
            confidence=Decimal(str(result["confidence"])) if result.get("confidence") is not None else None,
            generated_at=datetime.now(timezone.utc), limitations=result.get("limitations"),
            input_window_start=provenance.get("input_window_start"), input_window_end=provenance.get("input_window_end"),
        )
        self.db.add(prediction)
        self.db.flush()
        for label, probability in result.get("probabilities", {}).items():
            self.db.add(PredictionProbability(prediction_id=prediction.id, class_label=label, probability=Decimal(str(probability))))
        self.db.commit()
        return prediction.id


@dataclass(frozen=True)
class PredictionRequest:
    site_id: UUID
    model_name: str
    features: dict[str, Any]
    feature_schema_version: str | None = None
    model_version: str | None = None
    input_reading_batch_id: UUID | None = None
    input_window_start: datetime | None = None
    input_window_end: datetime | None = None


@dataclass(frozen=True)
class PredictionService:
    model_dir: Path
    registry: ModelRegistry | None = None
    repository: PredictionRepository | None = None

    def status(self, model_name: str | None = None) -> dict[str, str | None]:
        if self.registry is None or model_name is None:
            return {"status": "model_unavailable", "model_name": model_name, "model_version": None,
                    "message": "No validated model artifact is registered."}
        try:
            loaded = self.registry.load_validated(model_name)
        except ModelArtifactError:
            loaded = None
        if loaded is None:
            return {"status": "model_unavailable", "model_name": model_name, "model_version": None,
                    "message": "No validated model artifact is registered."}
        return {"status": "available", "model_name": loaded.name, "model_version": loaded.version,
                "message": "Validated model is available."}

    def predict(self, request: PredictionRequest) -> dict[str, Any]:
        if self.registry is None or self.repository is None:
            return self._unavailable(request.model_name)
        try:
            registered = self.registry.load_validated(request.model_name, request.model_version)
        except ModelArtifactError:
            return self._unavailable(request.model_name)
        if registered is None:
            return self._unavailable(request.model_name)
        if request.feature_schema_version != registered.feature_schema_version:
            raise ValueError("feature schema version does not match the registered model")
        if request.input_window_start and request.input_window_end and request.input_window_end < request.input_window_start:
            raise ValueError("input window end cannot precede its start")
        validate_feature_payload(request.features)
        output = validate_prediction_output(registered.predictor.predict(request.features))
        prediction_id = self.repository.persist(
            site_id=request.site_id, model_name=registered.name, model_version=registered.version,
            result=output, provenance={"input_reading_batch_id": str(request.input_reading_batch_id) if request.input_reading_batch_id else None,
                                      "input_window_start": request.input_window_start, "input_window_end": request.input_window_end},
        )
        return {"status": "available", "id": prediction_id, "model_name": registered.name,
                "model_version": registered.version, "result": output}

    @staticmethod
    def _unavailable(model_name: str) -> dict[str, Any]:
        return {"status": "model_unavailable", "model_name": model_name, "model_version": None,
                "message": "No validated model artifact is registered."}


def validate_feature_payload(features: dict[str, Any]) -> None:
    if not isinstance(features, dict) or not features:
        raise ValueError("features must be a non-empty object")
    def visit(value: Any) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if not isinstance(key, str):
                    raise ValueError("feature names must be strings")
                visit(child)
        elif isinstance(value, (list, tuple)):
            for child in value:
                visit(child)
        elif isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
            if not math.isfinite(float(value)):
                raise ValueError("features must contain only finite numbers")
        elif value is not None and not isinstance(value, (str, bool)):
            raise ValueError("features contain an unsupported value")
    visit(features)


def validate_prediction_output(output: dict[str, Any]) -> dict[str, Any]:
    """Reject malformed, non-finite and out-of-range outputs before persistence."""
    if not isinstance(output, dict) or output.get("output_kind") not in {"numeric", "classification", "anomaly"}:
        raise ValueError("prediction output_kind is not supported")
    result = dict(output)
    for name in ("predicted_value", "confidence"):
        value = result.get(name)
        if value is not None:
            number = float(value)
            if not math.isfinite(number):
                raise ValueError(f"{name} must be finite")
            if name == "confidence" and not 0 <= number <= 1:
                raise ValueError("confidence must be between 0 and 1")
    probabilities = result.get("probabilities", {})
    if not isinstance(probabilities, dict):
        raise ValueError("probabilities must be an object")
    if any(not isinstance(label, str) or not label for label in probabilities):
        raise ValueError("probability labels must be non-empty strings")
    if probabilities:
        values = [float(value) for value in probabilities.values()]
        if any(not math.isfinite(value) or not 0 <= value <= 1 for value in values):
            raise ValueError("class probabilities must be finite values between 0 and 1")
        if not math.isclose(sum(values), 1.0, rel_tol=1e-5, abs_tol=1e-5):
            raise ValueError("class probabilities must sum to 1")
    return result
