"""SQL Server integration smoke test. Records are rolled back at test end."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.db import create_database_engine
from database.models import (
    Alert,
    AuditLog,
    Device,
    DeviceSensor,
    FilterAssembly,
    FilterMaintenance,
    Notification,
    PurificationCycle,
    ReadingBatch,
    Role,
    SensorCalibration,
    SensorCatalog,
    Site,
    SiteMembership,
    SiteProvisioningRequest,
    User,
    UserPreference,
    WaterReading,
)

pytestmark = pytest.mark.skipif(
    os.getenv("AIWG_RUN_DB_INTEGRATION") != "1",
    reason="set AIWG_RUN_DB_INTEGRATION=1 to run against the configured SQL Server database",
)


def test_sql_server_crud_and_relationships_are_rollback_isolated() -> None:
    engine = create_database_engine()
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, expire_on_commit=False)
    try:
        now = datetime.now(timezone.utc)
        site = Site(name=f"Integration fixture {uuid4()}", site_type="domestic", timezone_name="UTC")
        user = User(
            email=f"{uuid4()}@example.invalid", email_normalized=f"{uuid4()}@example.invalid",
            password_hash="$argon2id$integration-fixture$not-a-credential", display_name="Fixture user",
        )
        # Keep normalized and displayed addresses aligned in this disposable fixture.
        user.email_normalized = user.email
        session.add_all([site, user])
        session.flush()
        provisioning_request = SiteProvisioningRequest(
            requester_user_id=user.id,
            site_name=f"Industrial request fixture {uuid4()}",
            timezone_name="UTC",
            connection_mode="simulation",
        )
        session.add(provisioning_request)
        session.flush()
        role = session.scalar(select(Role).where(Role.code == "viewer"))
        assert role is not None
        membership = SiteMembership(site_id=site.id, user_id=user.id, role_id=role.id)
        session.add(membership)

        ph = session.scalar(select(SensorCatalog).where(SensorCatalog.code == "ph"))
        assert ph is not None
        device = Device(site_id=site.id, device_key_id=f"test-{uuid4()}", display_name="Fixture device")
        session.add(device)
        session.flush()
        sensor = DeviceSensor(device_id=device.id, sensor_catalog_id=ph.id, sensor_slot="integration")
        session.add(sensor)
        session.flush()
        batch_before = ReadingBatch(
            site_id=site.id, device_id=device.id, source_kind="simulated", observed_at=now,
            payload_schema_version="integration-fixture-v1", raw_payload='{"fixture":true}',
        )
        batch_after = ReadingBatch(
            site_id=site.id, device_id=device.id, source_kind="simulated", observed_at=now,
            payload_schema_version="integration-fixture-v1", raw_payload='{"fixture":true}',
        )
        session.add_all([batch_before, batch_after])
        session.flush()
        reading = WaterReading(
            reading_batch_id=batch_before.id, device_sensor_id=sensor.id, sensor_catalog_id=ph.id,
            observed_at=now, raw_value=Decimal("7.000000"), raw_unit="pH",
            normalized_value=Decimal("7.000000"), normalized_unit="pH", quality_status="valid",
        )
        missing = WaterReading(
            reading_batch_id=batch_before.id, device_sensor_id=None, sensor_catalog_id=ph.id,
            sample_ordinal=2, observed_at=now, raw_value=None, raw_unit=None,
            normalized_value=None, normalized_unit="pH", quality_status="missing",
        )
        session.add_all([reading, missing])

        calibration = SensorCalibration(
            device_sensor_id=sensor.id, calibrated_at=now, valid_from=now,
            method="integration fixture", performed_by_user_id=user.id,
        )
        session.add(calibration)
        cycle = PurificationCycle(
            site_id=site.id, device_id=device.id, started_at=now, ended_at=now,
            status="completed", treatment_method="fixture-only",
            before_reading_batch_id=batch_before.id, after_reading_batch_id=batch_after.id,
            initiated_by_user_id=user.id,
        )
        filter_assembly = FilterAssembly(device_id=device.id, filter_type="fixture", installed_at=now)
        session.add_all([cycle, filter_assembly])
        session.flush()
        maintenance = FilterMaintenance(filter_assembly_id=filter_assembly.id, performed_at=now, action="inspection", performed_by_user_id=user.id)
        alert = Alert(site_id=site.id, severity="info", status="open", alert_type="fixture", title="Integration fixture")
        session.add_all([maintenance, alert])
        session.flush()
        notification = Notification(alert_id=alert.id, user_id=user.id)
        session.add_all([notification, UserPreference(user_id=user.id, preference_key="fixture", preference_value='"test"')])
        session.add(AuditLog(site_id=site.id, actor_user_id=user.id, action="fixture", resource_type="fixture", occurred_at=now))
        session.flush()

        # Read back through joined entities to verify foreign keys and persisted values.
        saved = session.scalar(select(WaterReading).where(WaterReading.id == reading.id))
        saved_missing = session.scalar(select(WaterReading).where(WaterReading.id == missing.id))
        assert saved is not None and saved.raw_value == Decimal("7.000000")
        assert saved_missing is not None and saved_missing.raw_value is None
        assert saved.batch.source_kind == "simulated"
        saved_request = session.scalar(select(SiteProvisioningRequest).where(SiteProvisioningRequest.id == provisioning_request.id))
        assert saved_request is not None and saved_request.status == "pending" and saved_request.site_type == "industrial"
        assert session.scalar(select(PurificationCycle).where(PurificationCycle.id == cycle.id)).after_reading_batch_id == batch_after.id
        allowed_site_ids = select(SiteMembership.site_id).where(SiteMembership.user_id == user.id)
        assert session.scalar(select(Site.id).where(Site.id.in_(allowed_site_ids))) == site.id
    finally:
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()
