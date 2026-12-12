from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.dependencies import Principal, get_current_principal, get_db, get_device, require_site_role
from backend.app.schemas.devices import DeviceCommandAcknowledgementInput, DeviceCommandOut
from backend.app.schemas.operations import (AlertCreate, AlertOut, CalibrationCreate, CalibrationOut, CycleCreate,
                                            CycleOut, FilterAssemblyOut, FilterMaintenanceCreate, FilterMaintenanceOut,
                                            PreferenceOut, PreferenceUpdate)
from database.models import (Alert, AuditLog, Device, DeviceCommand, DeviceCommandAcknowledgement,
                             DeviceSensor, FilterAssembly, FilterMaintenance, Notification, PurificationCycle,
                             ReadingBatch, SensorCalibration, SiteMembership, UserPreference, WaterReading)

router = APIRouter(tags=["operations"])


def _audit(db: Session, user_id: UUID, site_id: UUID | None, action: str, resource_type: str, resource_id: UUID | None):
    db.add(AuditLog(actor_user_id=user_id, site_id=site_id, action=action, resource_type=resource_type,
                    resource_id=str(resource_id) if resource_id else None))


@router.get("/sites/{site_id}/alerts", response_model=list[AlertOut])
def list_alerts(site_id: UUID, state: str | None = None, limit: int = 100,
                principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    if not 1 <= limit <= 500:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "limit_out_of_range")
    query = select(Alert).where(Alert.site_id == site_id)
    if state:
        if state not in {"open", "acknowledged", "resolved"}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_alert_state")
        query = query.where(Alert.status == state)
    return list(db.scalars(query.order_by(Alert.created_at.desc(), Alert.id.desc()).limit(limit)))


@router.post("/sites/{site_id}/alerts", response_model=AlertOut, status_code=status.HTTP_201_CREATED)
async def create_alert(site_id: UUID, payload: AlertCreate, request: Request,
                       principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    if payload.source_reading_id and db.scalar(select(WaterReading.id).join(ReadingBatch, ReadingBatch.id == WaterReading.reading_batch_id)
                                               .where(WaterReading.id == payload.source_reading_id, ReadingBatch.site_id == site_id)) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "reading_not_found")
    if payload.source_prediction_id:
        from database.models import Prediction
        if db.scalar(select(Prediction.id).where(Prediction.id == payload.source_prediction_id, Prediction.site_id == site_id)) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "prediction_not_found")
    alert = Alert(site_id=site_id, severity=payload.severity, alert_type=payload.alert_type, title=payload.title.strip(),
                  description=payload.description, source_reading_id=payload.source_reading_id,
                  source_prediction_id=payload.source_prediction_id, policy_version=payload.policy_version)
    db.add(alert)
    db.flush()
    members = db.scalars(select(SiteMembership.user_id).where(SiteMembership.site_id == site_id)).all()
    for user_id in set(members):
        db.add(Notification(alert_id=alert.id, user_id=user_id, channel="in_app", delivery_status="pending"))
    _audit(db, principal.user.id, site_id, "alert.created", "alert", alert.id)
    db.commit()
    db.refresh(alert)
    await request.app.state.websocket_hub.publish(str(site_id), "alert.created", {"alert_id": str(alert.id), "severity": alert.severity, "created_at": alert.created_at.isoformat()})
    return alert


@router.post("/sites/{site_id}/alerts/{alert_id}/acknowledge", response_model=AlertOut)
async def acknowledge_alert(site_id: UUID, alert_id: UUID, request: Request,
                            principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    alert = db.scalar(select(Alert).where(Alert.id == alert_id, Alert.site_id == site_id))
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "alert_not_found")
    if alert.status == "resolved":
        raise HTTPException(status.HTTP_409_CONFLICT, "alert_already_resolved")
    alert.status = "acknowledged"
    _audit(db, principal.user.id, site_id, "alert.acknowledged", "alert", alert.id)
    db.commit()
    db.refresh(alert)
    await request.app.state.websocket_hub.publish(str(site_id), "alert.updated", {"alert_id": str(alert.id), "status": alert.status})
    return alert


@router.post("/sites/{site_id}/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(site_id: UUID, alert_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    alert = db.scalar(select(Alert).where(Alert.id == alert_id, Alert.site_id == site_id))
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "alert_not_found")
    alert.status = "resolved"
    alert.resolved_at = datetime.now(timezone.utc)
    _audit(db, principal.user.id, site_id, "alert.resolved", "alert", alert.id)
    db.commit()
    db.refresh(alert)
    return alert


@router.get("/sites/{site_id}/purification-cycles", response_model=list[CycleOut])
def list_cycles(site_id: UUID, limit: int = 100, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    if not 1 <= limit <= 500:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "limit_out_of_range")
    return list(db.scalars(select(PurificationCycle).where(PurificationCycle.site_id == site_id)
                           .order_by(PurificationCycle.started_at.desc()).limit(limit)))


@router.post("/sites/{site_id}/purification-cycles", response_model=CycleOut, status_code=status.HTTP_201_CREATED)
async def create_cycle(site_id: UUID, payload: CycleCreate, request: Request,
                       principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    if payload.device_id and db.scalar(select(Device.id).where(Device.id == payload.device_id, Device.site_id == site_id)) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "device_not_found")
    for batch_id in (payload.before_reading_batch_id, payload.after_reading_batch_id):
        if batch_id and db.scalar(select(ReadingBatch.id).where(ReadingBatch.id == batch_id, ReadingBatch.site_id == site_id)) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "reading_batch_not_found")
    cycle = PurificationCycle(site_id=site_id, device_id=payload.device_id, started_at=payload.started_at,
                              ended_at=payload.ended_at, status=payload.status, treatment_method=payload.treatment_method,
                              before_reading_batch_id=payload.before_reading_batch_id, after_reading_batch_id=payload.after_reading_batch_id,
                              initiated_by_user_id=principal.user.id, notes=payload.notes)
    db.add(cycle)
    db.flush()
    _audit(db, principal.user.id, site_id, "purification_cycle.recorded", "purification_cycle", cycle.id)
    db.commit()
    db.refresh(cycle)
    await request.app.state.websocket_hub.publish(str(site_id), "purification.status", {"cycle_id": str(cycle.id), "status": cycle.status, "started_at": cycle.started_at.isoformat()})
    return cycle


@router.get("/sites/{site_id}/filter-maintenance", response_model=list[FilterMaintenanceOut])
def list_filter_maintenance(site_id: UUID, limit: int = 100, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    if not 1 <= limit <= 500:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "limit_out_of_range")
    return list(db.scalars(select(FilterMaintenance).join(FilterAssembly, FilterAssembly.id == FilterMaintenance.filter_assembly_id)
                           .join(Device, Device.id == FilterAssembly.device_id).where(Device.site_id == site_id)
                           .order_by(FilterMaintenance.performed_at.desc()).limit(limit)))


@router.get("/sites/{site_id}/filters", response_model=list[FilterAssemblyOut])
def list_active_filters(site_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    last_at = select(FilterMaintenance.performed_at).where(
        FilterMaintenance.filter_assembly_id == FilterAssembly.id
    ).order_by(FilterMaintenance.performed_at.desc()).limit(1).scalar_subquery()
    last_action = select(FilterMaintenance.action).where(
        FilterMaintenance.filter_assembly_id == FilterAssembly.id
    ).order_by(FilterMaintenance.performed_at.desc()).limit(1).scalar_subquery()
    rows = db.execute(
        select(FilterAssembly, Device.display_name, last_at, last_action)
        .join(Device, Device.id == FilterAssembly.device_id)
        .where(Device.site_id == site_id, FilterAssembly.retired_at.is_(None))
        .order_by(FilterAssembly.installed_at.desc())
    ).all()
    return [
        FilterAssemblyOut(
            id=assembly.id,
            device_id=assembly.device_id,
            device_name=device_name,
            filter_type=assembly.filter_type,
            serial_number=assembly.serial_number,
            installed_at=assembly.installed_at,
            last_maintenance_at=maintained_at,
            last_maintenance_action=action,
        )
        for assembly, device_name, maintained_at, action in rows
    ]


@router.post("/sites/{site_id}/filter-maintenance", response_model=FilterMaintenanceOut, status_code=status.HTTP_201_CREATED)
def record_filter_maintenance(site_id: UUID, payload: FilterMaintenanceCreate,
                              principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator"})
    if db.scalar(select(Device.id).where(Device.id == payload.device_id, Device.site_id == site_id)) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "device_not_found")
    if payload.action == "replacement":
        active = list(db.scalars(select(FilterAssembly).where(FilterAssembly.device_id == payload.device_id,
                                                               FilterAssembly.filter_type == payload.filter_type,
                                                               FilterAssembly.retired_at.is_(None))))
        for assembly in active:
            assembly.retired_at = payload.performed_at
        assembly = FilterAssembly(device_id=payload.device_id, filter_type=payload.filter_type,
                                  serial_number=payload.filter_serial_number, installed_at=payload.performed_at)
        db.add(assembly)
        db.flush()
    else:
        assembly = db.scalar(select(FilterAssembly).where(FilterAssembly.device_id == payload.device_id,
                                                           FilterAssembly.filter_type == payload.filter_type,
                                                           FilterAssembly.retired_at.is_(None)).order_by(FilterAssembly.installed_at.desc()))
        if assembly is None:
            assembly = FilterAssembly(device_id=payload.device_id, filter_type=payload.filter_type,
                                      serial_number=payload.filter_serial_number, installed_at=payload.installed_at)
            db.add(assembly)
            db.flush()
    event = FilterMaintenance(filter_assembly_id=assembly.id, performed_at=payload.performed_at,
                              action=payload.action, performed_by_user_id=principal.user.id, notes=payload.notes)
    db.add(event)
    db.flush()
    _audit(db, principal.user.id, site_id, "filter_maintenance.recorded", "filter_maintenance", event.id)
    db.commit()
    db.refresh(event)
    return event


@router.get("/devices/{device_id}/sensors/{sensor_id}/calibrations", response_model=list[CalibrationOut])
def list_calibrations(device_id: UUID, sensor_id: UUID, site_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    _require_sensor_site(db, principal, site_id, device_id, sensor_id, write=False)
    return list(db.scalars(select(SensorCalibration).where(SensorCalibration.device_sensor_id == sensor_id)
                           .order_by(SensorCalibration.calibrated_at.desc()).limit(200)))


def _require_sensor_site(db: Session, principal: Principal, site_id: UUID, device_id: UUID, sensor_id: UUID, write: bool) -> DeviceSensor:
    _device = db.scalar(select(Device.id).where(Device.id == device_id, Device.site_id == site_id))
    if _device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "device_not_found")
    require_site_role(db, principal, site_id, {"operator"} if write else {"operator", "viewer"})
    sensor = db.scalar(select(DeviceSensor).where(DeviceSensor.id == sensor_id, DeviceSensor.device_id == device_id))
    if sensor is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "sensor_not_found")
    return sensor


@router.post("/devices/{device_id}/sensors/{sensor_id}/calibrations", response_model=CalibrationOut, status_code=status.HTTP_201_CREATED)
def create_calibration(device_id: UUID, sensor_id: UUID, site_id: UUID, payload: CalibrationCreate,
                       principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    _require_sensor_site(db, principal, site_id, device_id, sensor_id, write=True)
    if payload.valid_until and payload.valid_until < payload.valid_from:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_calibration_range")
    calibration = SensorCalibration(device_sensor_id=sensor_id, calibrated_at=payload.calibrated_at,
                                    valid_from=payload.valid_from, valid_until=payload.valid_until,
                                    method=payload.method, reference=payload.reference, record_uri=payload.record_uri,
                                    performed_by_user_id=principal.user.id, notes=payload.notes)
    db.add(calibration)
    db.flush()
    _audit(db, principal.user.id, site_id, "sensor.calibrated", "sensor_calibration", calibration.id)
    db.commit()
    db.refresh(calibration)
    return calibration


@router.get("/sites/{site_id}/notifications")
def list_notifications(site_id: UUID, unread_only: bool = False, limit: int = 100,
                       principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    query = select(Notification).join(Alert, Alert.id == Notification.alert_id).where(Notification.user_id == principal.user.id, Alert.site_id == site_id)
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    return [{"id": row.id, "alert_id": row.alert_id, "channel": row.channel, "delivery_status": row.delivery_status,
             "created_at": row.created_at, "read_at": row.read_at} for row in db.scalars(query.order_by(Notification.created_at.desc()).limit(max(1, min(limit, 500))))]


@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_notification_read(notification_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    notification = db.scalar(select(Notification).where(Notification.id == notification_id, Notification.user_id == principal.user.id))
    if notification is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "notification_not_found")
    notification.read_at = datetime.now(timezone.utc)
    db.commit()


@router.get("/me/preferences", response_model=list[PreferenceOut])
def list_preferences(principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserPreference).where(UserPreference.user_id == principal.user.id).order_by(UserPreference.preference_key))
    return [PreferenceOut(preference_key=row.preference_key, value=json.loads(row.preference_value), updated_at=row.updated_at) for row in rows]


@router.put("/me/preferences/{key}", response_model=PreferenceOut)
def update_preference(key: str, payload: PreferenceUpdate, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    if not key or len(key) > 96:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_preference_key")
    row = db.scalar(select(UserPreference).where(UserPreference.user_id == principal.user.id, UserPreference.preference_key == key))
    if row is None:
        row = UserPreference(user_id=principal.user.id, preference_key=key, preference_value=json.dumps(payload.value, separators=(",", ":"), allow_nan=False))
        db.add(row)
    else:
        row.preference_value = json.dumps(payload.value, separators=(",", ":"), allow_nan=False)
    db.commit()
    db.refresh(row)
    return PreferenceOut(preference_key=key, value=payload.value, updated_at=row.updated_at)


@router.get("/sites/{site_id}/devices/{device_id}/commands", response_model=list[DeviceCommandOut])
def list_device_commands(site_id: UUID, device_id: UUID, principal: Principal = Depends(get_current_principal), db: Session = Depends(get_db)):
    require_site_role(db, principal, site_id, {"operator", "viewer"})
    commands = db.scalars(select(DeviceCommand).where(DeviceCommand.site_id == site_id, DeviceCommand.device_id == device_id)
                          .order_by(DeviceCommand.created_at.desc()).limit(100))
    return list(commands)


@router.post("/devices/commands/{command_id}/acknowledgement", status_code=status.HTTP_204_NO_CONTENT)
def acknowledge_device_command(command_id: UUID, payload: DeviceCommandAcknowledgementInput, request: Request,
                               device: Device = Depends(get_device), db: Session = Depends(get_db)):
    command = db.scalar(select(DeviceCommand).where(DeviceCommand.id == command_id,
                                                     DeviceCommand.device_id == device.id,
                                                     DeviceCommand.site_id == device.site_id))
    if command is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "command_not_found")
    if command.status != "sent":
        raise HTTPException(status.HTTP_409_CONFLICT, "command_not_acknowledgeable")
    if db.scalar(select(DeviceCommandAcknowledgement.id).where(DeviceCommandAcknowledgement.command_id == command.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "command_already_acknowledged")
    ack = DeviceCommandAcknowledgement(command_id=command.id, device_sequence=payload.device_sequence,
                                       acknowledged_at=payload.acknowledged_at.astimezone(timezone.utc),
                                       result_code=payload.result_code,
                                       response_json=json.dumps(payload.response, separators=(",", ":")) if payload.response is not None else None)
    db.add(ack)
    command.status = "acknowledged" if payload.result_code.lower() in {"ok", "success", "acknowledged"} else "failed"
    db.commit()
