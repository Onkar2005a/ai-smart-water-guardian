from __future__ import annotations

import base64
import json
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.app.api.dependencies import Principal, get_current_principal, get_db, get_device, require_site_role
from backend.app.core.security import hash_secret
from backend.app.schemas.devices import (DeviceCreate, DeviceHeartbeat, DeviceHeartbeatOut, DeviceOut,
                                         DeviceProvisioned, DeviceSensorOut, DeviceUpdate, SensorConfiguration)
from backend.app.schemas.predictions import PredictionOut
from backend.app.schemas.readings import (DashboardSummary, ReadingBatchInput, ReadingBatchOut, ReadingPage,
                                          ReadingStatistics, SensorValue, SiteReadingBatchInput, WaterReadingOut)
from backend.app.services.events import WebSocketHub
from database.models import (Alert, AuditLog, Device, DeviceSensor, ModelVersion, Prediction,
                             ReadingBatch, SensorCatalog, WaterReading)

router = APIRouter(tags=["monitoring"])


def _device_out(device: Device) -> DeviceOut:
    return DeviceOut(id=device.id, site_id=device.site_id, device_key_id=device.device_key_id,
                     display_name=device.display_name, status=device.status,
                     firmware_version=device.firmware_version, last_seen_at=device.last_seen_at)


def _site_device(db: Session, principal: Principal, site_id: UUID, device_id: UUID, write: bool = False) -> Device:
    require_site_role(db, principal, site_id, {"operator"} if write else {"operator", "viewer"})
    device = db.scalar(select(Device).where(Device.id == device_id, Device.site_id == site_id))
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "device_not_found")
    return device


@router.get("/sites/{site_id}/devices", response_model=list[DeviceOut])
def list_devices(site_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    devices = db.scalars(select(Device).where(Device.site_id == site_id).order_by(Device.display_name))
    return [_device_out(d) for d in devices]


@router.post("/sites/{site_id}/devices", response_model=DeviceProvisioned, status_code=status.HTTP_201_CREATED)
def create_device(site_id: UUID, payload: DeviceCreate, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    key_id, device_secret = secrets.token_urlsafe(18), secrets.token_urlsafe(40)
    device = Device(site_id=site_id, device_key_id=key_id, display_name=payload.display_name.strip(),
                    firmware_version=payload.firmware_version, status="active",
                    credential_hash=hash_secret(device_secret), credential_issued_at=datetime.now(timezone.utc))
    db.add(device)
    db.flush()
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="device.provisioned",
                    resource_type="device", resource_id=str(device.id)))
    db.commit()
    db.refresh(device)
    return DeviceProvisioned(**_device_out(device).model_dump(), device_secret=device_secret)


@router.patch("/sites/{site_id}/devices/{device_id}", response_model=DeviceOut)
def update_device(site_id: UUID, device_id: UUID, payload: DeviceUpdate,
                  principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    device = _site_device(db, principal, site_id, device_id, write=True)
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "empty_device_update")
    if payload.display_name is not None:
        device.display_name = payload.display_name.strip()
    if payload.enabled is not None:
        device.status = "active" if payload.enabled else "disabled"
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="device.updated",
                    resource_type="device", resource_id=str(device.id)))
    db.commit()
    db.refresh(device)
    return _device_out(device)


@router.post("/sites/{site_id}/devices/{device_id}/rotate-credential", response_model=DeviceProvisioned)
def rotate_device_credential(site_id: UUID, device_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    device = _site_device(db, principal, site_id, device_id, write=True)
    secret = secrets.token_urlsafe(40)
    device.credential_hash = hash_secret(secret)
    device.credential_issued_at = datetime.now(timezone.utc)
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="device.credential_rotated",
                    resource_type="device", resource_id=str(device.id)))
    db.commit()
    db.refresh(device)
    return DeviceProvisioned(**_device_out(device).model_dump(), device_secret=secret)


@router.get("/devices/{device_id}/sensors", response_model=list[DeviceSensorOut])
def list_device_sensors(device_id: UUID, site_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    _site_device(db, principal, site_id, device_id)
    rows = db.execute(select(DeviceSensor, SensorCatalog).join(SensorCatalog, SensorCatalog.id == DeviceSensor.sensor_catalog_id)
                      .where(DeviceSensor.device_id == device_id, DeviceSensor.removed_at.is_(None)).order_by(SensorCatalog.code, DeviceSensor.sensor_slot)).all()
    return [DeviceSensorOut(id=s.id, sensor_catalog_id=c.id, sensor_code=c.code, canonical_unit=c.canonical_unit,
                            sensor_slot=s.sensor_slot, model=s.model, serial_number=s.serial_number, installed_at=s.installed_at) for s, c in rows]


@router.post("/devices/{device_id}/sensors", response_model=DeviceSensorOut, status_code=status.HTTP_201_CREATED)
def configure_sensor(device_id: UUID, site_id: UUID, payload: SensorConfiguration,
                     principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    device = _site_device(db, principal, site_id, device_id, write=True)
    catalog = db.scalar(select(SensorCatalog).where(SensorCatalog.code == payload.sensor_code, SensorCatalog.schema_version == 1))
    if catalog is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "sensor_type_not_supported")
    sensor = DeviceSensor(device_id=device.id, sensor_catalog_id=catalog.id, sensor_slot=payload.sensor_slot,
                          model=payload.model, serial_number=payload.serial_number)
    db.add(sensor)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "sensor_slot_already_configured") from exc
    db.refresh(sensor)
    return DeviceSensorOut(id=sensor.id, sensor_catalog_id=catalog.id, sensor_code=catalog.code,
                           canonical_unit=catalog.canonical_unit, sensor_slot=sensor.sensor_slot,
                           model=sensor.model, serial_number=sensor.serial_number, installed_at=sensor.installed_at)


@router.post("/devices/heartbeat", response_model=DeviceHeartbeatOut)
async def device_heartbeat(payload: DeviceHeartbeat, request: Request, device: Device = Depends(get_device), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    if payload.observed_at > now + timedelta(minutes=5):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "device_timestamp_in_future")
    device.last_seen_at = now
    device.status = "active"
    if payload.firmware_version is not None:
        device.firmware_version = payload.firmware_version
    db.commit()
    hub: WebSocketHub = request.app.state.websocket_hub
    await hub.publish(str(device.site_id), "device.connectivity", {"device_id": str(device.id), "status": "online", "last_seen_at": now.isoformat()})
    return DeviceHeartbeatOut(device_id=device.id, status="online", last_seen_at=now)


def _batch_response(batch: ReadingBatch, catalog_by_id: dict[UUID, SensorCatalog], sensors_by_id: dict[UUID, DeviceSensor] | None = None) -> ReadingBatchOut:
    items = []
    for row in sorted(batch.readings, key=lambda r: (str(r.sensor_catalog_id), r.sample_ordinal)):
        catalog = catalog_by_id[row.sensor_catalog_id]
        sensor = sensors_by_id.get(row.device_sensor_id) if sensors_by_id and row.device_sensor_id else None
        items.append(WaterReadingOut(id=row.id, reading_batch_id=row.reading_batch_id, device_sensor_id=row.device_sensor_id,
                                     sensor_catalog_id=row.sensor_catalog_id, observed_at=row.observed_at,
                                     raw_value=row.raw_value, raw_unit=row.raw_unit, normalized_value=row.normalized_value,
                                     normalized_unit=row.normalized_unit, quality_status=row.quality_status,
                                     sensor_code=catalog.code, sensor_slot=sensor.sensor_slot if sensor else None))
    return ReadingBatchOut(id=batch.id, site_id=batch.site_id, device_id=batch.device_id, source_kind=batch.source_kind,
                           observed_at=batch.observed_at, received_at=batch.received_at,
                           payload_schema_version=batch.payload_schema_version, readings=items)


@router.post("/sites/{site_id}/readings:batch", response_model=ReadingBatchOut, status_code=status.HTTP_201_CREATED)
async def ingest_non_hardware_readings(site_id: UUID, payload: SiteReadingBatchInput, request: Request,
                                       principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    observed_at = payload.observed_at.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    if observed_at > now + timedelta(minutes=5):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "observation_time_in_future")
    codes = {item.sensor_code for item in payload.readings}
    catalogs = {c.code: c for c in db.scalars(select(SensorCatalog).where(SensorCatalog.code.in_(codes), SensorCatalog.schema_version == 1))}
    if set(catalogs) != codes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "sensor_type_not_supported")
    batch = ReadingBatch(id=uuid4(), site_id=site_id, device_id=None, source_kind=payload.source_kind,
                         observed_at=observed_at, device_timestamp=None, received_at=now,
                         source_sequence=None, payload_schema_version=payload.schema_version,
                         raw_payload=json.dumps(payload.model_dump(mode="json"), separators=(",", ":"), ensure_ascii=False))
    ordinals: dict[UUID, int] = {}
    catalog_by_id: dict[UUID, SensorCatalog] = {}
    for item in payload.readings:
        catalog = catalogs[item.sensor_code]
        if item.value is not None and item.unit != catalog.canonical_unit:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "sensor_unit_mismatch")
        if item.value is not None and item.sensor_status == "valid" and item.unit is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "sensor_unit_required")
        ordinals[catalog.id] = ordinals.get(catalog.id, 0) + 1
        batch.readings.append(WaterReading(
            reading_batch_id=batch.id, device_sensor_id=None, sensor_catalog_id=catalog.id,
            sample_ordinal=ordinals[catalog.id], observed_at=observed_at,
            raw_value=item.value, raw_unit=item.unit if item.value is not None else None,
            normalized_value=item.value if item.sensor_status == "valid" else None,
            normalized_unit=catalog.canonical_unit if item.sensor_status == "valid" else None,
            quality_status=item.sensor_status,
        ))
        catalog_by_id[catalog.id] = catalog
    db.add(batch)
    db.add(AuditLog(actor_user_id=principal.user.id, site_id=site_id, action="reading_batch.ingested",
                    resource_type="reading_batch", resource_id=str(batch.id),
                    details_json=json.dumps({"source_kind": payload.source_kind, "source_reference": payload.source_reference})))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "duplicate_reading") from exc
    db.refresh(batch)
    await request.app.state.websocket_hub.publish(str(site_id), "reading.created", {"reading_id": str(batch.id), "device_id": None, "observed_at": observed_at.isoformat(), "source_kind": payload.source_kind})
    return _batch_response(batch, catalog_by_id)


@router.post("/devices/{device_id}/readings:batch", response_model=ReadingBatchOut, status_code=status.HTTP_201_CREATED)
async def ingest_readings(device_id: UUID, payload: ReadingBatchInput, request: Request,
                          device: Device = Depends(get_device), db: Session = Depends(get_db)):
    if device.id != device_id or payload.device_id != device.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "device_not_found")
    if device.status != "active":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "device_disabled")
    if request.headers.get("content-length") and int(request.headers["content-length"]) > request.app.state.settings.max_payload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "payload_too_large")
    configured = db.execute(select(DeviceSensor, SensorCatalog).join(SensorCatalog, SensorCatalog.id == DeviceSensor.sensor_catalog_id)
                            .where(DeviceSensor.device_id == device.id, DeviceSensor.removed_at.is_(None))).all()
    if not configured:
        raise HTTPException(status.HTTP_409_CONFLICT, "device_has_no_configured_sensors")
    sensor_map = {(catalog.code, sensor.sensor_slot): (sensor, catalog) for sensor, catalog in configured}
    supplied = {(r.sensor_code, r.sensor_slot): r for r in payload.readings}
    unknown = set(supplied) - set(sensor_map)
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "unconfigured_sensor_slot")
    normalized_observed = payload.observed_at.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    batch = ReadingBatch(id=uuid4(), site_id=device.site_id, device_id=device.id, source_kind="hardware", observed_at=normalized_observed,
                         device_timestamp=normalized_observed, received_at=now, source_sequence=payload.sequence,
                         payload_schema_version=payload.schema_version,
                         raw_payload=json.dumps(payload.model_dump(mode="json"), separators=(",", ":"), ensure_ascii=False))
    ordinals: dict[UUID, int] = {}
    catalog_by_id: dict[UUID, SensorCatalog] = {}
    sensors_by_id: dict[UUID, DeviceSensor] = {}
    for sensor, catalog in sorted(configured, key=lambda row: (row[1].code, row[0].sensor_slot)):
        ordinals[catalog.id] = ordinals.get(catalog.id, 0) + 1
        item = supplied.get((catalog.code, sensor.sensor_slot))
        value = item.value if item else None
        unit = item.unit if item else catalog.canonical_unit
        quality = item.sensor_status if item else "missing"
        if value is not None and unit != catalog.canonical_unit:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "sensor_unit_mismatch")
        if value is not None and quality == "valid" and not unit:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "sensor_unit_required")
        row = WaterReading(reading_batch_id=batch.id, device_sensor_id=sensor.id, sensor_catalog_id=catalog.id,
                           sample_ordinal=ordinals[catalog.id], observed_at=normalized_observed,
                           raw_value=value, raw_unit=unit if value is not None else None,
                           normalized_value=value if quality == "valid" else None,
                           normalized_unit=catalog.canonical_unit if quality == "valid" else None,
                           quality_status=quality)
        batch.readings.append(row)
        catalog_by_id[catalog.id] = catalog
        sensors_by_id[sensor.id] = sensor
    db.add(batch)
    device.last_seen_at = now
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "duplicate_device_sequence_or_reading") from exc
    db.refresh(batch)
    hub: WebSocketHub = request.app.state.websocket_hub
    await hub.publish(str(device.site_id), "reading.created", {"reading_id": str(batch.id), "device_id": str(device.id), "observed_at": normalized_observed.isoformat()})
    return _batch_response(batch, catalog_by_id, sensors_by_id)


def _cursor_encode(observed_at: datetime, batch_id: UUID) -> str:
    value = f"{observed_at.astimezone(timezone.utc).isoformat()}|{batch_id}"
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


def _cursor_decode(cursor: str) -> tuple[datetime, UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        stamp, key = base64.urlsafe_b64decode(padded.encode()).decode().split("|", 1)
        parsed = datetime.fromisoformat(stamp)
        if parsed.tzinfo is None:
            raise ValueError
        return parsed, UUID(key)
    except Exception as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_cursor") from exc


@router.get("/sites/{site_id}/readings", response_model=ReadingPage)
def list_readings(site_id: UUID, start: datetime | None = None, end: datetime | None = None,
                  device_id: UUID | None = None, sensor_code: str | None = None, cursor: str | None = None,
                  limit: int = 100, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    if not 1 <= limit <= 500:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "limit_out_of_range")
    query = select(ReadingBatch).options(selectinload(ReadingBatch.readings)).where(ReadingBatch.site_id == site_id)
    if start is not None:
        if start.tzinfo is None: raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "timestamp_must_include_timezone")
        query = query.where(ReadingBatch.observed_at >= start.astimezone(timezone.utc))
    if end is not None:
        if end.tzinfo is None: raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "timestamp_must_include_timezone")
        query = query.where(ReadingBatch.observed_at <= end.astimezone(timezone.utc))
    if start and end and start > end:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_time_range")
    if device_id:
        query = query.where(ReadingBatch.device_id == device_id)
    if sensor_code:
        query = query.where(ReadingBatch.id.in_(select(WaterReading.reading_batch_id).join(SensorCatalog, SensorCatalog.id == WaterReading.sensor_catalog_id).where(SensorCatalog.code == sensor_code)))
    if cursor:
        stamp, batch_id = _cursor_decode(cursor)
        query = query.where(or_(ReadingBatch.observed_at < stamp, and_(ReadingBatch.observed_at == stamp, ReadingBatch.id < batch_id)))
    rows = list(db.scalars(query.order_by(ReadingBatch.observed_at.desc(), ReadingBatch.id.desc()).limit(limit + 1)))
    has_more = len(rows) > limit
    rows = rows[:limit]
    catalog_ids = {reading.sensor_catalog_id for batch in rows for reading in batch.readings}
    catalog_by_id = {c.id: c for c in db.scalars(select(SensorCatalog).where(SensorCatalog.id.in_(catalog_ids)))} if catalog_ids else {}
    next_cursor = _cursor_encode(rows[-1].observed_at, rows[-1].id) if has_more and rows else None
    return ReadingPage(items=[_batch_response(b, catalog_by_id) for b in rows], next_cursor=next_cursor)


def _latest_sensor_values(db: Session, site_id: UUID) -> list[SensorValue]:
    latest = select(WaterReading.sensor_catalog_id, func.max(WaterReading.observed_at).label("latest_at")).join(
        ReadingBatch, ReadingBatch.id == WaterReading.reading_batch_id
    ).where(ReadingBatch.site_id == site_id).group_by(WaterReading.sensor_catalog_id).subquery()
    rows = db.execute(select(WaterReading, ReadingBatch, SensorCatalog).join(ReadingBatch, ReadingBatch.id == WaterReading.reading_batch_id)
                      .join(SensorCatalog, SensorCatalog.id == WaterReading.sensor_catalog_id)
                      .join(latest, and_(latest.c.sensor_catalog_id == WaterReading.sensor_catalog_id, latest.c.latest_at == WaterReading.observed_at))
                      .where(ReadingBatch.site_id == site_id).order_by(SensorCatalog.code)).all()
    return [SensorValue(sensor_code=c.code, value=r.normalized_value if r.normalized_value is not None else r.raw_value,
                        unit=r.normalized_unit or r.raw_unit or c.canonical_unit, quality_status=r.quality_status,
                        observed_at=r.observed_at, source_kind=b.source_kind) for r, b, c in rows]


@router.get("/sites/{site_id}/readings/latest", response_model=list[SensorValue])
def latest_readings(site_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    return _latest_sensor_values(db, site_id)


@router.get("/sites/{site_id}/summary", response_model=DashboardSummary)
def dashboard_summary(site_id: UUID, request: Request, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    settings = request.app.state.settings
    now = datetime.now(timezone.utc)
    readings = _latest_sensor_values(db, site_id)
    latest = max((r.observed_at for r in readings), default=None)
    total = db.scalar(select(func.count(Device.id)).where(Device.site_id == site_id)) or 0
    online_cutoff = now - timedelta(seconds=settings.online_window_seconds)
    online = db.scalar(select(func.count(Device.id)).where(Device.site_id == site_id, Device.status == "active", Device.last_seen_at >= online_cutoff)) or 0
    open_alerts = db.scalar(select(func.count(Alert.id)).where(Alert.site_id == site_id, Alert.status == "open")) or 0
    return DashboardSummary(site_id=site_id, generated_at=now, latest_observed_at=latest, readings=readings,
                            open_alert_count=open_alerts, online_device_count=online, total_device_count=total)


@router.get("/sites/{site_id}/reports/readings", response_model=list[ReadingStatistics])
def reading_report(site_id: UUID, start: datetime, end: datetime,
                   principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    if start.tzinfo is None or end.tzinfo is None or start > end:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_time_range")
    rows = db.execute(select(SensorCatalog.code, SensorCatalog.canonical_unit, func.count(WaterReading.id),
                             func.min(WaterReading.normalized_value), func.max(WaterReading.normalized_value), func.avg(WaterReading.normalized_value))
                      .join(WaterReading, WaterReading.sensor_catalog_id == SensorCatalog.id)
                      .join(ReadingBatch, ReadingBatch.id == WaterReading.reading_batch_id)
                      .where(ReadingBatch.site_id == site_id, WaterReading.observed_at >= start.astimezone(timezone.utc),
                             WaterReading.observed_at <= end.astimezone(timezone.utc), WaterReading.quality_status == "valid")
                      .group_by(SensorCatalog.code, SensorCatalog.canonical_unit).order_by(SensorCatalog.code)).all()
    return [ReadingStatistics(sensor_code=code, unit=unit, count=count, minimum=low, maximum=high, mean=mean)
            for code, unit, count, low, high, mean in rows]


@router.get("/sites/{site_id}/predictions")
def list_predictions(site_id: UUID, request: Request, limit: int = 100,
                    principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    if not 1 <= limit <= 500:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "limit_out_of_range")
    rows = db.execute(select(Prediction, ModelVersion).options(selectinload(Prediction.probabilities)).join(ModelVersion, ModelVersion.id == Prediction.model_version_id)
                      .where(Prediction.site_id == site_id).order_by(Prediction.generated_at.desc()).limit(limit)).all()
    result = []
    for prediction, model in rows:
        result.append(PredictionOut(id=prediction.id, model_name=model.model_name, model_version=model.version,
                                    output_kind=prediction.output_kind, predicted_value=prediction.predicted_value,
                                    predicted_unit=prediction.predicted_unit, predicted_label=prediction.predicted_label,
                                    confidence=prediction.confidence, generated_at=prediction.generated_at,
                                    limitations=prediction.limitations, probabilities={p.class_label: p.probability for p in prediction.probabilities}))
    model_status = request.app.state.prediction_service.status()
    return {"items": result, "inference": model_status}


@router.get("/sites/{site_id}/predictions/status")
def prediction_status(site_id: UUID, request: Request, model_name: str | None = None,
                      principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    return request.app.state.prediction_service.status(model_name)
