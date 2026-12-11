# Database schema contract (proposal)

This document proposes the initial relational domain boundary. It is not an applied schema. Confirm tenancy, retention, sensor catalog, and SQL Server compatibility before writing migrations.

## Conventions

- SQL Server as the target. Use UTC timestamps (`datetimeoffset` or a documented UTC-only convention); choose one consistently during implementation.
- UUID primary keys are proposed for externally referenced entities. Evaluate `uniqueidentifier` generation/index fragmentation and use sequential key strategy where appropriate.
- Use `decimal` precision/scale selected from real sensor resolution and range; avoid binary floating point for canonical persisted observations.
- Store canonical unit codes, sensor and calibration provenance, quality/validity flags, and source timestamps explicitly.
- Migrations are authored and reviewed through Alembic; do not mutate production schema manually.

## Proposed entities

| Entity | Key fields | Relationships / constraints |
| --- | --- | --- |
| `users` | id, email, password_hash, is_active, created_at, updated_at | Unique normalized email; store Argon2 hash only; never store JWT secret/token here |
| `roles` / `user_roles` | role code, user id, scope type/id | Scoped facility permissions; backend enforces authorization |
| `facilities` | id, name, facility_type (`domestic`/`industrial`), timezone, created_at | Tenant boundary; do not infer facility type from sensor values |
| `devices` | id, facility_id, device_key_id, status, firmware_version, created_at, last_seen_at | Unique device identity; no raw device secret at rest; define revocation/rotation |
| `sensor_catalog` | code, measurand, canonical_unit, metadata/schema version | Stable code and unit; sensor-specific capabilities sourced from manufacturer/calibration documentation |
| `device_sensors` | id, device_id, sensor_code, serial/model, installed_at, calibration reference | Preserve sensor replacement and calibration history |
| `calibrations` | id, device_sensor_id, performed_at, method/source, valid_from/to, record reference | Auditable calibration history; do not claim calibration without evidence |
| `readings` | id, device_sensor_id, observed_at_utc, received_at_utc, value_decimal, unit_code, quality_status, source_sequence | Index by sensor/time; idempotency/replay policy; immutable raw observation provenance |
| `quality_assessments` | id, facility_id, evaluated_at_utc, status, policy_version, source_reading_range | Assessment semantics/policy approved separately; never represent a model class as regulatory certification |
| `prediction_runs` | id, model_name/version, feature_schema_version, started/finished_at, status, metrics/provenance reference | Inference audit, no training in request path |
| `predictions` | id, prediction_run_id, facility_id/device_sensor_id, target/time horizon, value/class, uncertainty, created_at | Store model-derived output separately from readings; include limitations and feature timestamp window |

## Decisions before migration

- Whether user-to-facility access is many-to-many and whether industrial organizations need a separate tenant entity.
- Sensor catalog parameter definitions and data type precision after supported hardware is known.
- Time-series partitioning/indexing and hot/cold retention after expected throughput and retention are decided.
- SQL Server version, compatibility level, driver and UUID strategy.
- Whether assessment/prediction tables and time-series data need separate databases or archival storage.
- Deletion, audit, backup, encryption, and retention requirements.

## Data lifecycle

Raw telemetry should be append-only or corrections should be represented as auditable events. Normalize units only through versioned transformations retaining original input. Never overwrite an observed measurement with a forecast or corrected value. Define retention and deletion policies before collecting real user/device data.

