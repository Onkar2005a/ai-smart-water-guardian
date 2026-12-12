from sqlalchemy.dialects import mssql
from sqlalchemy.schema import CreateTable
from sqlalchemy.orm import configure_mappers

from database.models import Base, ReadingBatch, User, WaterReading


def test_expected_domain_tables_are_present() -> None:
    expected = {
        "users", "roles", "user_roles", "sites", "site_memberships", "devices",
        "sensor_catalog", "device_sensors", "sensor_calibrations", "reading_batches",
        "water_readings", "training_datasets", "training_runs", "training_run_datasets",
        "model_versions", "predictions", "prediction_probabilities", "alerts", "notifications",
        "purification_cycles", "filter_assemblies", "filter_maintenance", "device_commands",
        "device_command_acknowledgements", "audit_logs", "user_preferences", "auth_sessions",
        "site_provisioning_requests",
    }
    assert expected <= set(Base.metadata.tables)


def test_relationship_mappers_configure() -> None:
    configure_mappers()


def test_mssql_ddl_compiles_for_every_table() -> None:
    dialect = mssql.dialect()
    ddl = [str(CreateTable(table).compile(dialect=dialect)) for table in Base.metadata.sorted_tables]
    assert len(ddl) == len(Base.metadata.tables)
    assert all("CREATE TABLE" in statement for statement in ddl)
    assert any("DATETIMEOFFSET" in statement for statement in ddl)
    assert any("NVARCHAR(max)" in statement for statement in ddl)


def test_missing_readings_must_store_null_values() -> None:
    constraint = next(c for c in WaterReading.__table__.constraints if c.name == "ck_water_readings_missing_null")
    assert "quality_status <> 'missing'" in str(constraint.sqltext)
    assert "raw_value IS NULL" in str(constraint.sqltext)


def test_password_column_is_hash_only_and_argon2id_constrained() -> None:
    assert "password" not in User.__table__.columns
    assert "password_hash" in User.__table__.columns
    assert any(c.name == "ck_users_password_hash_argon2id" for c in User.__table__.constraints)


def test_hardware_batch_requires_a_device_and_provenance_is_constrained() -> None:
    names = {c.name for c in ReadingBatch.__table__.constraints}
    assert "ck_reading_batches_hardware_device_required" in names
    assert "ck_reading_batches_source_kind" in names
