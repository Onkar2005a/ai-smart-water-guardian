from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, true
from sqlalchemy.dialects import mssql
from starlette.requests import Request

from backend.app.api.dependencies import get_db, get_device, require_site_role
from backend.app.core.config import Settings
from backend.app.core.security import create_token, decode_token, hash_secret, verify_secret
from backend.app.main import create_app
from backend.app.schemas.readings import ReadingInput
from backend.app.services.auth import AuthService
from backend.app.services.predictions import PredictionRequest, PredictionService, RegisteredModel, validate_prediction_output
from database.models import AuthSession, Device, DeviceSensor, ReadingBatch, SensorCatalog, Site, User, UserRole


class FakeDB:
    def __init__(self):
        self.objects = []
        self.users = {}
        self.sessions = {}
        self.scalar_values = []
        self.statements = []
        self.closed = False

    def scalar(self, statement):
        self.statements.append(statement)
        sql = str(statement)
        params = statement.compile().params
        if "FROM users" in sql and "email_normalized" in sql:
            email = next((v for k, v in params.items() if k.startswith("email_normalized")), None)
            return self.users.get(email)
        if "FROM devices" in sql:
            return getattr(self, "device", None)
        return self.scalar_values.pop(0) if self.scalar_values else None

    def scalars(self, statement):
        self.statements.append(statement)
        return iter([])

    def add(self, value):
        self.objects.append(value)

    def flush(self):
        for value in self.objects:
            if hasattr(value, "id") and value.id is None:
                value.id = uuid4()
            if isinstance(value, User):
                value.created_at = value.created_at or datetime.now(timezone.utc)
                value.updated_at = value.updated_at or datetime.now(timezone.utc)
                value.is_active = True if value.is_active is None else value.is_active
                self.users[value.email_normalized] = value
            elif isinstance(value, AuthSession):
                self.sessions[value.id] = value
            if isinstance(value, ReadingBatch):
                for reading in value.readings:
                    if reading.id is None:
                        reading.id = uuid4()

    def commit(self):
        self.flush()

    def refresh(self, value):
        if isinstance(value, AuthSession): self.sessions[value.id] = value

    def get(self, model, identity):
        if model is AuthSession:
            return self.sessions.get(identity)
        if model is User:
            return next((u for u in self.users.values() if u.id == identity), None)
        return None

    def execute(self, statement):
        sql = str(statement)
        if "site_memberships" in sql and "roles.code" in sql and not sql.lstrip().upper().startswith("UPDATE"):
            return type("Rows", (), {"all": lambda _self: []})()
        # Emulate a one-row compare-and-swap update for refresh-token rotation.
        values = getattr(statement, "_values", {})
        for key, bound in values.items():
            name = getattr(key, "key", str(key))
            value = getattr(bound, "value", bound)
            for session in self.sessions.values():
                setattr(session, name, value)
        return type("Result", (), {"rowcount": 1})()

    def rollback(self):
        pass

    def close(self):
        self.closed = True


def settings() -> Settings:
    return Settings(database_url="mssql+pyodbc://user:pass@localhost/AIWaterGuardian?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes",
                    jwt_secret_key="test-only-random-secret-of-at-least-32-bytes", cookie_secure=False)


def test_argon2id_password_hash_and_verification():
    encoded = hash_secret("correct horse battery staple")
    assert encoded.startswith("$argon2id$")
    assert encoded != "correct horse battery staple"
    assert verify_secret("correct horse battery staple", encoded)
    assert not verify_secret("wrong password", encoded)


def test_jwt_is_type_bound_and_signed():
    config = settings()
    token, _, _ = create_token(config, subject=uuid4(), session_id=uuid4(), token_type="access", expires_delta=__import__("datetime").timedelta(minutes=5))
    assert decode_token(config, token, expected_type="access")["typ"] == "access"
    with pytest.raises(Exception):
        decode_token(config, token, expected_type="refresh")


def test_registration_stores_argon_hash_and_assigns_no_role():
    db = FakeDB()
    user = AuthService(db, settings()).register("student@example.test", "Student", "a-unique-password-123")
    assert user.password_hash.startswith("$argon2id$")
    assert not any(isinstance(row, UserRole) for row in db.objects)


def test_refresh_rotation_requires_csrf_and_revokes_old_token():
    db, config = FakeDB(), settings()
    user = User(email="member@example.test", email_normalized="member@example.test", password_hash=hash_secret("password-123456"), display_name="Member")
    user.id = uuid4()
    user.is_active = True
    user.created_at = datetime.now(timezone.utc)
    db.users[user.email_normalized] = user
    service = AuthService(db, config)
    session, _, refresh_token, csrf, _ = service.issue_session(user)
    with pytest.raises(HTTPException) as missing_csrf:
        service.rotate_refresh(refresh_token, csrf, "wrong")
    assert missing_csrf.value.status_code == 403
    rotated_user, _, _, new_refresh, new_csrf, _ = service.rotate_refresh(refresh_token, csrf, csrf)
    assert rotated_user.id == user.id
    assert new_refresh != refresh_token and new_csrf != csrf
    assert session.last_rotated_at is not None
    with pytest.raises(HTTPException) as replay:
        service.rotate_refresh(refresh_token, new_csrf, new_csrf)
    assert replay.value.status_code == 401
    assert session.revoked_at is not None


def test_site_scope_rejects_unassigned_site_with_non_enumerating_404():
    db = FakeDB()
    principal = type("Principal", (), {"user": type("User", (), {"id": uuid4()})()})()
    with pytest.raises(HTTPException) as denied:
        require_site_role(db, principal, uuid4(), {"viewer"})
    assert denied.value.status_code == 404
    statements = "\n".join(str(statement) for statement in db.statements)
    assert "site_memberships.site_id" in statements and "site_memberships.user_id" in statements


def test_active_site_predicate_compiles_for_sql_server():
    statement = select(Site).where(Site.is_active == true())
    compiled = str(statement.compile(dialect=mssql.dialect()))
    assert "sites.is_active = 1" in compiled
    assert "sites.is_active IS 1" not in compiled


def test_viewer_operator_and_admin_permissions_are_distinct():
    class RoleDB(FakeDB):
        def __init__(self, membership_role=None, global_role=None):
            super().__init__()
            self.membership_role = membership_role
            self.global_role = global_role
        def scalars(self, statement):
            if "user_roles" in str(statement) and self.global_role:
                return iter([self.global_role])
            return iter([])
        def scalar(self, statement):
            if "site_memberships" in str(statement):
                return self.membership_role
            return None
    principal = type("Principal", (), {"user": type("User", (), {"id": uuid4()})()})()
    site_id = uuid4()
    assert require_site_role(RoleDB("viewer"), principal, site_id, {"viewer", "operator"}) == "viewer"
    with pytest.raises(HTTPException) as denied:
        require_site_role(RoleDB("viewer"), principal, site_id, {"operator"})
    assert denied.value.status_code == 403
    assert require_site_role(RoleDB("operator"), principal, site_id, {"operator"}) == "operator"
    assert require_site_role(RoleDB(global_role="admin"), principal, site_id, {"viewer"}) == "admin"


def test_device_secret_is_required_and_argon2_verified():
    db = FakeDB()
    device = Device(device_key_id="key-example", display_name="sensor", status="active", credential_hash=hash_secret("opaque-device-secret"))
    device.id = uuid4()
    db.device = device
    scope = {"type": "http", "headers": [(b"x-device-key-id", b"key-example"), (b"x-device-secret", b"opaque-device-secret")]}
    assert get_device(Request(scope), db) is device
    bad_scope = {"type": "http", "headers": [(b"x-device-key-id", b"key-example"), (b"x-device-secret", b"wrong")]}
    with pytest.raises(HTTPException) as denied:
        get_device(Request(bad_scope), db)
    assert denied.value.status_code == 401


def test_missing_readings_are_null_and_valid_readings_require_values():
    missing = ReadingInput(sensor_code="tds", value=None, sensor_status="missing")
    assert missing.value is None
    with pytest.raises(ValueError):
        ReadingInput(sensor_code="tds", value="9", sensor_status="missing")
    with pytest.raises(ValueError):
        ReadingInput(sensor_code="tds", value=None, sensor_status="valid")


def test_prediction_service_never_fabricates_when_model_absent():
    service = PredictionService(model_dir=__import__("pathlib").Path("ml/artifacts"))
    result = service.predict(PredictionRequest(site_id=uuid4(), model_name="classifier", features={}))
    assert result["status"] == "model_unavailable"
    assert result["model_version"] is None
    with pytest.raises(ValueError):
        validate_prediction_output({"output_kind": "classification", "confidence": 1.4, "probabilities": {}})
    with pytest.raises(ValueError):
        from backend.app.services.predictions import validate_feature_payload
        validate_feature_payload({"ph": float("nan")})


def test_prediction_service_checks_schema_and_persists_validated_model_version():
    class Predictor:
        def predict(self, features):
            return {"output_kind": "classification", "predicted_label": "fixture-label",
                    "probabilities": {"fixture-label": 1.0}}
    class Registry:
        def load_validated(self, name, version=None):
            return RegisteredModel(name, version or "fixture-version", "features-v1", Predictor())
    class Repository:
        def __init__(self): self.saved = None
        def persist(self, **kwargs):
            self.saved = kwargs
            return uuid4()
    repository = Repository()
    service = PredictionService(__import__("pathlib").Path("ml/artifacts"), Registry(), repository)
    site_id = uuid4()
    result = service.predict(PredictionRequest(site_id=site_id, model_name="fixture-model", features={"x": 1.0},
                                               feature_schema_version="features-v1"))
    assert result["status"] == "available" and result["model_version"] == "fixture-version"
    assert repository.saved["site_id"] == site_id and repository.saved["model_version"] == "fixture-version"
    with pytest.raises(ValueError):
        service.predict(PredictionRequest(site_id=site_id, model_name="fixture-model", features={"x": 1.0},
                                          feature_schema_version="different"))


def test_auth_http_validation_returns_shared_error_envelope():
    db = FakeDB()
    config = settings()
    engine = create_engine(config.database_url.get_secret_value())
    app = create_app(config, engine=engine)
    def override_db():
        yield db
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        response = client.get("/api/v1/me")
    assert response.status_code == 401
    payload = response.json()["error"]
    assert payload["code"] == "AUTHENTICATION_REQUIRED"
    assert payload["request_id"]


def test_registration_login_refresh_and_logout_http_lifecycle():
    db, config = FakeDB(), settings()
    engine = create_engine(config.database_url.get_secret_value())
    app = create_app(config, engine=engine)
    def override_db():
        yield db
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        registered = client.post("/api/v1/auth/register", json={
            "email": "member@example.com", "display_name": "Member", "password": "unique-password-123",
        })
        assert registered.status_code == 201, registered.text
        assert "global_roles" not in registered.json()
        logged_in = client.post("/api/v1/auth/login", json={"email": "member@example.com", "password": "unique-password-123"})
        assert logged_in.status_code == 200
        assert logged_in.json()["access_token"]
        assert client.cookies.get(config.refresh_cookie_name)
        profile = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {logged_in.json()['access_token']}"})
        assert profile.status_code == 200, profile.text
        assert profile.json()["email"] == "member@example.com"
        assert profile.json()["global_roles"] == []
        assert profile.json()["site_roles"] == []
        rotated = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": logged_in.json()["csrf_token"]})
        assert rotated.status_code == 200, rotated.text
        logged_out = client.post("/api/v1/auth/logout", headers={
            "Authorization": f"Bearer {rotated.json()['access_token']}",
            "X-CSRF-Token": rotated.json()["csrf_token"],
        })
        assert logged_out.status_code == 204
        rejected = client.get("/api/v1/me", headers={"Authorization": f"Bearer {rotated.json()['access_token']}"})
        assert rejected.status_code == 401

    password_app = create_app(config, engine=engine)
    password_app.dependency_overrides[get_db] = override_db
    with TestClient(password_app) as password_client:
        second_login = password_client.post("/api/v1/auth/login", json={"email": "member@example.com", "password": "unique-password-123"})
        assert second_login.status_code == 200
        password_changed = password_client.post("/api/v1/auth/password", headers={
            "Authorization": f"Bearer {second_login.json()['access_token']}",
        }, json={"current_password": "unique-password-123", "new_password": "another-unique-password-456"})
        assert password_changed.status_code == 204
        old_session_rejected = password_client.get("/api/v1/me", headers={"Authorization": f"Bearer {second_login.json()['access_token']}"})
        assert old_session_rejected.status_code == 401
        assert password_client.post("/api/v1/auth/login", json={"email": "member@example.com", "password": "unique-password-123"}).status_code == 401
        assert password_client.post("/api/v1/auth/login", json={"email": "member@example.com", "password": "another-unique-password-456"}).status_code == 200


def test_websocket_rejects_unauthorized_site_before_accept():
    config, fake_db = settings(), FakeDB()
    user = User(email="ws@example.test", email_normalized="ws@example.test", password_hash=hash_secret("pass-123456789"), display_name="WS")
    user.id = uuid4()
    user.created_at = datetime.now(timezone.utc)
    user.is_active = True
    session = AuthSession(id=uuid4(), user_id=user.id, refresh_jti_hash="x" * 64, csrf_token_hash="y" * 64,
                          created_at=datetime.now(timezone.utc), expires_at=datetime.now(timezone.utc) + timedelta(days=1))
    fake_db.users[user.email_normalized] = user
    fake_db.sessions[session.id] = session
    access, _, _ = create_token(config, subject=user.id, session_id=session.id, token_type="access", expires_delta=__import__("datetime").timedelta(minutes=5))
    engine = create_engine(config.database_url.get_secret_value())
    app = create_app(config, engine=engine)
    app.state.session_factory = lambda: fake_db
    with TestClient(app) as client:
        client.cookies.set(config.access_cookie_name, access)
        from starlette.websockets import WebSocketDisconnect
        with pytest.raises(WebSocketDisconnect) as closed:
            with client.websocket_connect(f"/ws/v1/sites/{uuid4()}"):
                pass
        assert closed.value.code == 4401


def test_device_ingestion_preserves_hardware_provenance_and_missing_nulls():
    class TelemetryDB(FakeDB):
        def __init__(self, sensors):
            super().__init__()
            self.configured = sensors
            self.commit_count = 0
        def execute(self, statement):
            self.statements.append(statement)
            if "device_sensors" in str(statement) and "sensor_catalog" in str(statement):
                return type("Rows", (), {"all": lambda _self: self.configured})()
            return super().execute(statement)
        def commit(self):
            self.commit_count += 1
            super().commit()

    from datetime import timedelta
    from uuid import uuid4
    import json
    ph_catalog = SensorCatalog(id=uuid4(), code="ph", measurand="acidity", canonical_unit="pH", schema_version=1)
    tds_catalog = SensorCatalog(id=uuid4(), code="tds", measurand="tds", canonical_unit="mg/L", schema_version=1)
    device_id, site_id = uuid4(), uuid4()
    device = Device(id=device_id, site_id=site_id, device_key_id="device-key", display_name="Guard", status="active",
                    credential_hash=hash_secret("device-secret"))
    ph_sensor = DeviceSensor(id=uuid4(), device_id=device_id, sensor_catalog_id=ph_catalog.id, sensor_slot="primary")
    tds_sensor = DeviceSensor(id=uuid4(), device_id=device_id, sensor_catalog_id=tds_catalog.id, sensor_slot="primary")
    db = TelemetryDB([(ph_sensor, ph_catalog), (tds_sensor, tds_catalog)])
    db.device = device
    config = settings()
    engine = create_engine(config.database_url.get_secret_value())
    app = create_app(config, engine=engine)
    def override_db():
        yield db
    app.dependency_overrides[get_db] = override_db
    observed = datetime.now(timezone.utc) - timedelta(seconds=2)
    with TestClient(app) as client:
        headers = {"X-Device-Key-ID": "device-key", "X-Device-Secret": "device-secret"}
        payload = {"schema_version": "1", "device_id": str(device_id), "sequence": 7,
                   "observed_at": observed.isoformat(),
                   "readings": [{"sensor_code": "ph", "sensor_slot": "primary", "value": "7.0", "unit": "pH", "sensor_status": "valid"}]}
        saved = client.post(f"/api/v1/devices/{device_id}/readings:batch", headers=headers, json=payload)
        assert saved.status_code == 201, saved.text
        assert saved.json()["source_kind"] == "hardware"
        rows = {r["sensor_code"]: r for r in saved.json()["readings"]}
        assert Decimal(rows["ph"]["raw_value"]) == Decimal("7.0")
        assert rows["tds"]["quality_status"] == "missing"
        assert rows["tds"]["raw_value"] is None and rows["tds"]["normalized_value"] is None
        assert db.objects[-1].source_kind == "hardware" and json.loads(db.objects[-1].raw_payload)["sequence"] == 7
        commits = db.commit_count
        payload["readings"][0]["unit"] = "ppm"
        invalid = client.post(f"/api/v1/devices/{device_id}/readings:batch", headers=headers, json=payload)
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "SENSOR_UNIT_MISMATCH"
        assert db.commit_count == commits


def test_simulated_ingestion_is_explicit_and_never_marked_hardware():
    class ManualDB(FakeDB):
        def __init__(self, catalog):
            super().__init__()
            self.catalog = catalog
        def scalar(self, statement):
            if "site_memberships" in str(statement):
                return "operator"
            return super().scalar(statement)
        def scalars(self, statement):
            if "sensor_catalog" in str(statement):
                return iter([self.catalog])
            return iter([])

    config, site_id = settings(), uuid4()
    catalog = SensorCatalog(id=uuid4(), code="temperature", measurand="temperature", canonical_unit="degC", schema_version=1)
    user = User(email="operator@example.com", email_normalized="operator@example.com", password_hash=hash_secret("password-123456"), display_name="Operator")
    user.id, user.is_active = uuid4(), True
    user.created_at = datetime.now(timezone.utc)
    session = AuthSession(id=uuid4(), user_id=user.id, refresh_jti_hash="r" * 64, csrf_token_hash="c" * 64,
                          created_at=datetime.now(timezone.utc), expires_at=datetime.now(timezone.utc) + timedelta(days=1))
    access, _, _ = create_token(config, subject=user.id, session_id=session.id, token_type="access", expires_delta=timedelta(minutes=5))
    db = ManualDB(catalog)
    db.users[user.email_normalized], db.sessions[session.id] = user, session
    engine = create_engine(config.database_url.get_secret_value())
    app = create_app(config, engine=engine)
    def override_db():
        yield db
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        response = client.post(f"/api/v1/sites/{site_id}/readings:batch", headers={"Authorization": f"Bearer {access}"}, json={
            "source_kind": "simulated", "source_reference": "user-supplied simulator run", "observed_at": datetime.now(timezone.utc).isoformat(),
            "readings": [{"sensor_code": "temperature", "value": "18.5", "unit": "degC", "sensor_status": "valid"}],
        })
    assert response.status_code == 201, response.text
    assert response.json()["source_kind"] == "simulated"
    batch = next(obj for obj in db.objects if isinstance(obj, ReadingBatch))
    assert batch.device_id is None and batch.source_kind == "simulated"


def test_auth_rate_limit_trips_after_five_requests():
    config, db = settings(), FakeDB()
    engine = create_engine(config.database_url.get_secret_value())
    app = create_app(config, engine=engine)
    def override_db():
        yield db
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        responses = [client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "does-not-exist"}) for _ in range(6)]
    assert [response.status_code for response in responses[:5]] == [401] * 5
    assert responses[5].status_code == 429
    assert responses[5].json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert len(db.statements) == 5  # The sixth request is rejected before database dependencies run.
