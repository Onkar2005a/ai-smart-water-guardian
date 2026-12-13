"""SQL Server persistence model for AI Smart Water Guardian.

All timestamps are timezone-aware UTC values. SQL Server stores them as
DATETIMEOFFSET through SQLAlchemy's DateTime(timezone=True) mapping.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.mssql import NVARCHAR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_server_default() -> Any:
    return text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')")


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now, server_default=utc_server_default()
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email_normalized", name="uq_users_email_normalized"),
        CheckConstraint("password_hash LIKE '$argon2id$%'", name="ck_users_password_hash_argon2id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    email_normalized: Mapped[str] = mapped_column(String(320), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("1"))
    roles: Mapped[list[UserRole]] = relationship(back_populates="user", cascade="all, delete-orphan")
    site_memberships: Mapped[list[SiteMembership]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    users: Mapped[list[UserRole]] = relationship(back_populates="role", cascade="all, delete-orphan")


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    user: Mapped[User] = relationship(back_populates="roles")
    role: Mapped[Role] = relationship(back_populates="users")


class Site(TimestampMixin, Base):
    __tablename__ = "sites"
    __table_args__ = (
        CheckConstraint("site_type IN ('domestic', 'industrial')", name="ck_sites_site_type"),
        Index("ix_sites_site_type", "site_type"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    site_type: Mapped[str] = mapped_column(String(16), nullable=False)
    timezone_name: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC", server_default=text("'UTC'"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("1"))
    memberships: Mapped[list[SiteMembership]] = relationship(back_populates="site", cascade="all, delete-orphan")
    devices: Mapped[list[Device]] = relationship(back_populates="site")


class SiteMembership(Base):
    """Explicit site-scoped role assignment used by backend authorization."""

    __tablename__ = "site_memberships"
    __table_args__ = (
        UniqueConstraint("site_id", "user_id", name="uq_site_memberships_site_user"),
        Index("ix_site_memberships_user", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sites.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    site: Mapped[Site] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship(back_populates="site_memberships")


class SiteProvisioningRequest(TimestampMixin, Base):
    """User-requested industrial site, reviewed by a global administrator."""

    __tablename__ = "site_provisioning_requests"
    __table_args__ = (
        CheckConstraint("site_type = 'industrial'", name="ck_site_provisioning_request_industrial_only"),
        CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_site_provisioning_request_status"),
        CheckConstraint("connection_mode IN ('hardware', 'simulation')", name="ck_site_provisioning_request_connection_mode"),
        Index("ix_site_provisioning_requests_status_requested", "status", "requested_at"),
        Index(
            "uq_site_provisioning_pending_requester",
            "requester_user_id",
            unique=True,
            mssql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    requester_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", name="fk_site_provisioning_request_requester_user"),
        nullable=False,
    )
    site_type: Mapped[str] = mapped_column(String(16), nullable=False, default="industrial", server_default=text("'industrial'"))
    site_name: Mapped[str] = mapped_column(String(160), nullable=False)
    timezone_name: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC", server_default=text("'UTC'"))
    connection_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", server_default=text("'pending'"))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", name="fk_site_provisioning_request_reviewer", ondelete="SET NULL")
    )
    review_note: Mapped[str | None] = mapped_column(String(1000))
    approved_site_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sites.id", name="fk_site_provisioning_request_approved_site", ondelete="SET NULL")
    )


class SensorCatalog(Base):
    __tablename__ = "sensor_catalog"
    __table_args__ = (
        CheckConstraint("code IN ('ph', 'tds', 'turbidity', 'temperature', 'water_level')", name="ck_sensor_catalog_supported_code"),
        UniqueConstraint("code", "schema_version", name="uq_sensor_catalog_code_schema"),
        UniqueConstraint("id", "canonical_unit", name="uq_sensor_catalog_id_unit"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    measurand: Mapped[str] = mapped_column(String(64), nullable=False)
    canonical_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())


class Device(TimestampMixin, Base):
    __tablename__ = "devices"
    __table_args__ = (
        UniqueConstraint("device_key_id", name="uq_devices_key_id"),
        UniqueConstraint("id", "site_id", name="uq_devices_id_site"),
        CheckConstraint("status <> 'active' OR credential_hash IS NOT NULL", name="ck_devices_active_credential_required"),
        Index("ix_devices_site_status", "site_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sites.id"), nullable=False)
    device_key_id: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="registered", server_default=text("'registered'"))
    firmware_version: Mapped[str | None] = mapped_column(String(64))
    credential_hash: Mapped[str | None] = mapped_column(String(512))
    credential_issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    site: Mapped[Site] = relationship(back_populates="devices")
    sensors: Mapped[list[DeviceSensor]] = relationship(back_populates="device", cascade="all, delete-orphan")


class DeviceSensor(TimestampMixin, Base):
    __tablename__ = "device_sensors"
    __table_args__ = (
        UniqueConstraint("device_id", "sensor_catalog_id", "sensor_slot", name="uq_device_sensors_slot"),
        UniqueConstraint("id", "sensor_catalog_id", name="uq_device_sensors_id_catalog"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    device_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    sensor_catalog_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sensor_catalog.id"), nullable=False)
    sensor_slot: Mapped[str] = mapped_column(String(64), nullable=False, default="default", server_default=text("'default'"))
    model: Mapped[str | None] = mapped_column(String(128))
    serial_number: Mapped[str | None] = mapped_column(String(128))
    installed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    device: Mapped[Device] = relationship(back_populates="sensors")


class SensorCalibration(Base):
    __tablename__ = "sensor_calibrations"
    __table_args__ = (
        CheckConstraint("valid_until IS NULL OR valid_until >= valid_from", name="ck_calibration_valid_range"),
        Index("ix_sensor_calibrations_sensor_time", "device_sensor_id", "valid_from"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    device_sensor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("device_sensors.id", ondelete="CASCADE"), nullable=False)
    calibrated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    method: Mapped[str] = mapped_column(String(128), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(256))
    performed_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    record_uri: Mapped[str | None] = mapped_column(String(512))
    notes: Mapped[str | None] = mapped_column(Text)


class ReadingBatch(Base):
    """One device/sample envelope; payload is retained for source provenance."""

    __tablename__ = "reading_batches"
    __table_args__ = (
        CheckConstraint("source_kind IN ('hardware', 'simulated', 'manual', 'imported')", name="ck_reading_batches_source_kind"),
        CheckConstraint("source_kind <> 'hardware' OR device_id IS NOT NULL", name="ck_reading_batches_hardware_device_required"),
        CheckConstraint("source_sequence IS NULL OR device_id IS NOT NULL", name="ck_reading_batches_sequence_device_required"),
        ForeignKeyConstraint(["device_id", "site_id"], ["devices.id", "devices.site_id"], name="fk_reading_batches_device_site"),
        UniqueConstraint("id", "site_id", name="uq_reading_batches_id_site"),
        Index(
            "uq_reading_batches_device_sequence", "device_id", "source_sequence", unique=True,
            mssql_where=text("source_sequence IS NOT NULL"),
        ),
        Index("ix_reading_batches_site_observed", "site_id", "observed_at"),
        Index("ix_reading_batches_device_observed", "device_id", "observed_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sites.id"), nullable=False)
    device_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    device_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    source_sequence: Mapped[int | None] = mapped_column(BigInteger)
    payload_schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    raw_payload: Mapped[str | None] = mapped_column(NVARCHAR(None))
    readings: Mapped[list[WaterReading]] = relationship(back_populates="batch", cascade="all, delete-orphan")


class WaterReading(Base):
    """One parameter reading. NULL value plus missing status preserves missing data."""

    __tablename__ = "water_readings"
    __table_args__ = (
        UniqueConstraint("reading_batch_id", "sensor_catalog_id", "sample_ordinal", name="uq_water_readings_batch_parameter_ordinal"),
        CheckConstraint("quality_status IN ('valid', 'missing', 'invalid', 'out_of_range', 'sensor_error', 'uncalibrated')", name="ck_water_readings_quality_status"),
        CheckConstraint("quality_status <> 'missing' OR (raw_value IS NULL AND normalized_value IS NULL)", name="ck_water_readings_missing_null"),
        CheckConstraint("quality_status <> 'valid' OR (raw_value IS NOT NULL AND normalized_value IS NOT NULL)", name="ck_water_readings_valid_values_required"),
        CheckConstraint("normalized_value IS NULL OR normalized_unit IS NOT NULL", name="ck_water_readings_normalized_unit_required"),
        ForeignKeyConstraint(["device_sensor_id", "sensor_catalog_id"], ["device_sensors.id", "device_sensors.sensor_catalog_id"], name="fk_water_readings_sensor_catalog"),
        ForeignKeyConstraint(["sensor_catalog_id", "normalized_unit"], ["sensor_catalog.id", "sensor_catalog.canonical_unit"], name="fk_water_readings_canonical_unit"),
        Index("ix_water_readings_sensor_observed", "device_sensor_id", "observed_at"),
        Index("ix_water_readings_parameter_observed", "sensor_catalog_id", "observed_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    reading_batch_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("reading_batches.id", ondelete="CASCADE"), nullable=False)
    device_sensor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    sensor_catalog_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sensor_catalog.id"), nullable=False)
    sample_ordinal: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    raw_unit: Mapped[str | None] = mapped_column(String(32))
    normalized_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    normalized_unit: Mapped[str | None] = mapped_column(String(32))
    quality_status: Mapped[str] = mapped_column(String(24), nullable=False)
    transformation_version: Mapped[str | None] = mapped_column(String(64))
    batch: Mapped[ReadingBatch] = relationship(back_populates="readings")


class TrainingDataset(TimestampMixin, Base):
    __tablename__ = "training_datasets"
    __table_args__ = (UniqueConstraint("dataset_key", "dataset_version", name="uq_training_datasets_version"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    dataset_key: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(128), nullable=False)
    source_organization: Mapped[str] = mapped_column(String(256), nullable=False)
    source_uri: Mapped[str | None] = mapped_column(String(1024))
    license_name: Mapped[str] = mapped_column(String(256), nullable=False)
    accessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(Text)


class TrainingRun(TimestampMixin, Base):
    __tablename__ = "training_runs"
    __table_args__ = (Index("ix_training_runs_started", "started_at"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    run_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    code_revision: Mapped[str | None] = mapped_column(String(64))
    python_version: Mapped[str | None] = mapped_column(String(32))
    feature_schema_version: Mapped[str] = mapped_column(String(64), nullable=False)
    preprocessing_version: Mapped[str | None] = mapped_column(String(64))
    split_strategy: Mapped[str] = mapped_column(String(128), nullable=False)
    random_seed: Mapped[int | None] = mapped_column(Integer)
    hyperparameters_json: Mapped[str | None] = mapped_column(NVARCHAR(None))
    library_versions_json: Mapped[str | None] = mapped_column(NVARCHAR(None))
    metrics_json: Mapped[str | None] = mapped_column(NVARCHAR(None))


class TrainingRunDataset(Base):
    __tablename__ = "training_run_datasets"

    training_run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("training_runs.id", ondelete="CASCADE"), primary_key=True)
    training_dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("training_datasets.id"), primary_key=True)
    data_role: Mapped[str] = mapped_column(String(32), nullable=False)
    split_reference: Mapped[str | None] = mapped_column(String(256))


class ModelVersion(TimestampMixin, Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("model_name", "version", name="uq_model_versions_name_version"),
        CheckConstraint("status IN ('registered', 'validated', 'retired')", name="ck_model_versions_status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False)
    feature_schema_version: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_uri: Mapped[str | None] = mapped_column(String(1024))
    artifact_checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    training_run_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("training_runs.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="registered", server_default=text("'registered'"))
    training_data_provenance: Mapped[str | None] = mapped_column(Text)


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("output_kind IN ('numeric', 'classification', 'anomaly')", name="ck_predictions_output_kind"),
        CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="ck_predictions_confidence_range"),
        CheckConstraint("input_window_end IS NULL OR input_window_start IS NULL OR input_window_end >= input_window_start", name="ck_predictions_input_window"),
        ForeignKeyConstraint(["input_reading_batch_id", "site_id"], ["reading_batches.id", "reading_batches.site_id"], name="fk_predictions_input_batch_site"),
        Index("ix_predictions_site_generated", "site_id", "generated_at"),
        Index("ix_predictions_model_generated", "model_version_id", "generated_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sites.id"), nullable=False)
    model_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("model_versions.id"), nullable=False)
    target_sensor_catalog_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("sensor_catalog.id"))
    input_reading_batch_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    output_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    predicted_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    predicted_unit: Mapped[str | None] = mapped_column(String(32))
    predicted_label: Mapped[str | None] = mapped_column(String(128))
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(7, 6))
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    input_window_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    input_window_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    limitations: Mapped[str | None] = mapped_column(Text)
    probabilities: Mapped[list[PredictionProbability]] = relationship(back_populates="prediction", cascade="all, delete-orphan")


class PredictionProbability(Base):
    __tablename__ = "prediction_probabilities"
    __table_args__ = (
        UniqueConstraint("prediction_id", "class_label", name="uq_prediction_probabilities_label"),
        CheckConstraint("probability >= 0 AND probability <= 1", name="ck_prediction_probabilities_range"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    prediction_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False)
    class_label: Mapped[str] = mapped_column(String(128), nullable=False)
    probability: Mapped[Decimal] = mapped_column(Numeric(7, 6), nullable=False)
    prediction: Mapped[Prediction] = relationship(back_populates="probabilities")


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("severity IN ('info', 'warning', 'critical')", name="ck_alerts_severity"),
        CheckConstraint("status IN ('open', 'acknowledged', 'resolved')", name="ck_alerts_status"),
        Index("ix_alerts_site_status_created", "site_id", "status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sites.id"), nullable=False)
    source_prediction_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("predictions.id", ondelete="SET NULL"))
    source_reading_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("water_readings.id", ondelete="SET NULL"))
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", server_default=text("'open'"))
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    policy_version: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_created", "user_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    alert_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("alerts.id", ondelete="SET NULL"))
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    channel: Mapped[str] = mapped_column(String(24), nullable=False, default="in_app", server_default=text("'in_app'"))
    delivery_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", server_default=text("'pending'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PurificationCycle(Base):
    __tablename__ = "purification_cycles"
    __table_args__ = (
        CheckConstraint("status IN ('planned', 'running', 'completed', 'aborted')", name="ck_purification_cycles_status"),
        CheckConstraint("ended_at IS NULL OR ended_at >= started_at", name="ck_purification_cycles_time_range"),
        ForeignKeyConstraint(["device_id", "site_id"], ["devices.id", "devices.site_id"], name="fk_purification_cycles_device_site"),
        ForeignKeyConstraint(["before_reading_batch_id", "site_id"], ["reading_batches.id", "reading_batches.site_id"], name="fk_purification_cycles_before_batch_site"),
        ForeignKeyConstraint(["after_reading_batch_id", "site_id"], ["reading_batches.id", "reading_batches.site_id"], name="fk_purification_cycles_after_batch_site"),
        Index("ix_purification_cycles_site_started", "site_id", "started_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sites.id"), nullable=False)
    device_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    treatment_method: Mapped[str | None] = mapped_column(String(128))
    before_reading_batch_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    after_reading_batch_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    initiated_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)


class FilterAssembly(TimestampMixin, Base):
    __tablename__ = "filter_assemblies"
    __table_args__ = (Index("ix_filter_assemblies_device_active", "device_id", "retired_at"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    device_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False)
    filter_type: Mapped[str] = mapped_column(String(128), nullable=False)
    serial_number: Mapped[str | None] = mapped_column(String(128))
    installed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    maintenance_events: Mapped[list[FilterMaintenance]] = relationship(back_populates="filter_assembly", cascade="all, delete-orphan")


class FilterMaintenance(Base):
    __tablename__ = "filter_maintenance"
    __table_args__ = (Index("ix_filter_maintenance_filter_time", "filter_assembly_id", "performed_at"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    filter_assembly_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("filter_assemblies.id", ondelete="CASCADE"), nullable=False)
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    performed_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)
    filter_assembly: Mapped[FilterAssembly] = relationship(back_populates="maintenance_events")


class DeviceCommand(Base):
    __tablename__ = "device_commands"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'sent', 'acknowledged', 'failed', 'expired', 'cancelled')", name="ck_device_commands_status"),
        ForeignKeyConstraint(["device_id", "site_id"], ["devices.id", "devices.site_id"], name="fk_device_commands_device_site"),
        Index("ix_device_commands_device_status_created", "device_id", "status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sites.id"), nullable=False)
    device_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    command_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued", server_default=text("'queued'"))
    requested_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledgement: Mapped[DeviceCommandAcknowledgement | None] = relationship(back_populates="command", cascade="all, delete-orphan", uselist=False)


class DeviceCommandAcknowledgement(Base):
    __tablename__ = "device_command_acknowledgements"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    command_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("device_commands.id", ondelete="CASCADE"), nullable=False, unique=True)
    device_sequence: Mapped[int | None] = mapped_column(BigInteger)
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    result_code: Mapped[str] = mapped_column(String(64), nullable=False)
    response_json: Mapped[str | None] = mapped_column(NVARCHAR(None))
    command: Mapped[DeviceCommand] = relationship(back_populates="acknowledgement")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_site_time", "site_id", "occurred_at"), Index("ix_audit_logs_actor_time", "actor_user_id", "occurred_at"))

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("sites.id", ondelete="SET NULL"))
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    request_id: Mapped[str | None] = mapped_column(String(128))
    details_json: Mapped[str | None] = mapped_column(NVARCHAR(None))


class UserPreference(Base):
    __tablename__ = "user_preferences"
    __table_args__ = (UniqueConstraint("user_id", "preference_key", name="uq_user_preferences_key"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    preference_key: Mapped[str] = mapped_column(String(96), nullable=False)
    preference_value: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now, server_default=utc_server_default())


class AuthSession(Base):
    """Revocable refresh-token session; only token digests are persisted."""

    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="ck_auth_sessions_expiry"),
        Index("ix_auth_sessions_user_expiry", "user_id", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    refresh_jti_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    csrf_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(String(64))

class TreatmentProfile(TimestampMixin, Base):
    __tablename__ = 'treatment_profiles'
    __table_args__ = (UniqueConstraint('id','site_id',name='uq_treatment_profile_site'), UniqueConstraint('site_id','version',name='uq_treatment_profile_version'))
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey('sites.id'), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewed_by_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey('users.id'), nullable=False)
    policy_json: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)


class TreatmentSession(TimestampMixin, Base):
    __tablename__ = 'treatment_sessions'
    __table_args__ = (
        UniqueConstraint('id','site_id',name='uq_treatment_session_site'),
        UniqueConstraint('site_id','request_key',name='uq_treatment_session_request'),
        ForeignKeyConstraint(['input_batch_id','site_id'],['reading_batches.id','reading_batches.site_id'],name='fk_treatment_input_site'),
        ForeignKeyConstraint(['profile_id','site_id'],['treatment_profiles.id','treatment_profiles.site_id'],name='fk_treatment_profile_site'),
        CheckConstraint("mode IN ('observation','simulation')",name='ck_treatment_mode'),
        CheckConstraint("state IN ('idle','monitoring','assessment','treatment_recommended','awaiting_authorization','treatment_simulated','post_treatment_verification','completed','fault','emergency_stop')",name='ck_treatment_state'),
        CheckConstraint('version >= 0',name='ck_treatment_version'),
        CheckConstraint("(mode='simulation' AND input_batch_id IS NULL AND scenario IS NOT NULL) OR (mode='observation' AND scenario IS NULL)",name='ck_treatment_simulation_isolation'),
        Index('ix_treatment_site_created','site_id','created_at'),
        Index('uq_treatment_active_site_mode','site_id','mode',unique=True,mssql_where=text('is_terminal = 0')),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey('sites.id'), nullable=False)
    profile_id: Mapped[UUID | None] = mapped_column(Uuid)
    input_batch_id: Mapped[UUID | None] = mapped_column(Uuid)
    initiated_by_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey('users.id'), nullable=False)
    request_key: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    scenario: Mapped[str | None] = mapped_column(String(32))
    state: Mapped[str] = mapped_column(String(40), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_terminal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    snapshot_json: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)
    decision_json: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TreatmentTransition(Base):
    __tablename__ = 'treatment_transitions'
    __table_args__ = (
        ForeignKeyConstraint(['session_id','site_id'],['treatment_sessions.id','treatment_sessions.site_id'],name='fk_treatment_transition_site'),
        UniqueConstraint('session_id','sequence',name='uq_treatment_transition_sequence'),
        UniqueConstraint('session_id','request_key',name='uq_treatment_transition_request'),
        Index('ix_treatment_transition_session','site_id','session_id','sequence'),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    from_state: Mapped[str | None] = mapped_column(String(40))
    to_state: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey('users.id'))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, server_default=utc_server_default())
    request_key: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    safety_json: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)
