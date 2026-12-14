"""Hardware-only customer queries and technical authorization under SQL Server."""
import os
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.dependencies import Principal, get_db
from backend.app.api.monitoring import list_readings
from backend.app.api.sites import connectivity
from database.db import create_database_engine
from database.models import ReadingBatch, Site, SiteMembership, User, Role


@pytest.mark.skipif(os.getenv("AIWG_RUN_DB_INTEGRATION") != "1", reason="live SQL Server required")
def test_customer_filter_precedes_pagination_and_scopes_devices():
    engine = create_database_engine()
    with engine.connect() as conn:
        tx = conn.begin()
        session = Session(bind=conn, expire_on_commit=False)
        request = SimpleNamespace(method="GET", query_params={"source_kind": "hardware"},
            app=SimpleNamespace(state=SimpleNamespace(session_factory=lambda: session,
                                                     settings=SimpleNamespace(online_window_seconds=300))))
        dependency = get_db(request)
        try:
            email = f"{uuid4()}@example.test"
            user = User(id=uuid4(), email=email, email_normalized=email, display_name="Review",
                        password_hash="$argon2id$disabled-test-only", is_active=True)
            site = Site(id=uuid4(), name="Rollback check", site_type="domestic", timezone_name="UTC")
            session.add_all([user, site])
            session.flush()
            session.add(SiteMembership(user_id=user.id, site_id=site.id,
                role_id=session.scalar(select(Role.id).where(Role.code == "viewer"))))
            session.add(ReadingBatch(site_id=site.id, source_kind="simulated",
                observed_at=datetime.now(timezone.utc), payload_schema_version="test"))
            session.flush()
            principal = Principal(user, uuid4())
            args = dict(site_id=site.id, principal=principal, db=session)
            assert len(list_readings(**args).items) == 1
            assert next(dependency) is session
            assert list_readings(**args, limit=1).items == []
            assert list_readings(**args, sensor_code="ph").items == []
            assert connectivity(site.id, request, principal, session)["online"] == []
            with pytest.raises(HTTPException) as error:
                connectivity(uuid4(), request, principal, session)
            assert error.value.status_code == 404
        finally:
            dependency.close()
            session.close()
            tx.rollback()
    engine.dispose()
