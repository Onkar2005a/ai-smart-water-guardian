"""Verify SQL Server schema presence and seeded sensor-unit contract."""
from sqlalchemy import inspect, select, text

from database.db import create_database_engine
from database.models import Base, SensorCatalog

EXPECTED_UNITS = {
    "ph": "pH",
    "tds": "mg/L",
    "turbidity": "NTU",
    "temperature": "degC",
    "water_level": "m",
}


def main() -> None:
    engine = create_database_engine()
    try:
        inspector = inspect(engine)
        actual = set(inspector.get_table_names())
        expected = set(Base.metadata.tables)
        missing = expected - actual
        if missing:
            raise RuntimeError(f"Missing application tables: {sorted(missing)}")
        fk_count = sum(len(inspector.get_foreign_keys(table)) for table in expected)
        index_count = sum(len(inspector.get_indexes(table)) for table in expected)
        with engine.connect() as connection:
            sensors = dict(connection.execute(select(SensorCatalog.code, SensorCatalog.canonical_unit)).all())
            check_count = connection.execute(text("""
                SELECT COUNT(*) FROM sys.check_constraints c
                JOIN sys.tables t ON t.object_id = c.parent_object_id
                WHERE SCHEMA_NAME(t.schema_id) = 'dbo'
            """)).scalar_one()
            row_counts = connection.execute(text("""
                SELECT
                  (SELECT COUNT_BIG(*) FROM dbo.users) AS users,
                  (SELECT COUNT_BIG(*) FROM dbo.sites) AS sites,
                  (SELECT COUNT_BIG(*) FROM dbo.devices) AS devices,
                  (SELECT COUNT_BIG(*) FROM dbo.reading_batches) AS reading_batches,
                  (SELECT COUNT_BIG(*) FROM dbo.water_readings) AS water_readings,
                  (SELECT COUNT_BIG(*) FROM dbo.predictions) AS predictions,
                  (SELECT COUNT_BIG(*) FROM dbo.alerts) AS alerts,
                  (SELECT COUNT_BIG(*) FROM dbo.sensor_catalog) AS sensor_types
            """)).mappings().one()
        if sensors != EXPECTED_UNITS:
            raise RuntimeError(f"Sensor catalog mismatch: expected {EXPECTED_UNITS}, got {sensors}")
        print({
            "database_tables": len(actual),
            "application_tables": len(expected),
            "foreign_keys": fk_count,
            "check_constraints": check_count,
            "indexes": index_count,
            "sensor_catalog": sensors,
            "row_counts": dict(row_counts),
        })
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
