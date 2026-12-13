# Database schema and implementation

This document is the database contract for the current SQL Server implementation. Schema changes are versioned in Alembic; do not edit a live database by hand.

## SQL Server target verified

- Installed instance registry entries: `SQLEXPRESS` (`MSSQL16.SQLEXPRESS`), default instance `MSSQLSERVER` (`MSSQL17.MSSQLSERVER`), and `MSSQLSERVER01` (`MSSQL17.MSSQLSERVER01`). All three SQL Server services were observed running; SQL Browser was stopped.
- Development database uses the default `MSSQLSERVER` instance: `AIWaterGuardian`, SQL Server product version `17.0.1000.7`, Enterprise Evaluation Edition (64-bit).
- ODBC Driver 17 and ODBC Driver 18 for SQL Server are installed. The local environment uses Driver 18.
- MSSQLSERVER TCP/IP is configured for `127.0.0.1:1433` only. No public listener or firewall rule was added; SQLEXPRESS and MSSQLSERVER01 were not changed. SQL Browser remains stopped.
- AIWaterGuardian is hosted by the default MSSQLSERVER instance. The normal FastAPI process connects through `AIWG_RuntimeLogin`; migrations use the separate `AIWG_MigrationLogin`. The Windows maintenance identity is used only for approved, target-scoped SQL Server maintenance and is not used by the application.

## Conventions

- SQL Server is the only configured database dialect. No SQLite/PostgreSQL fallback is configured.
- IDs use UUID/SQL Server `uniqueidentifier`; Alembic revision IDs are independent.
- `DateTime(timezone=True)` maps to SQL Server `DATETIMEOFFSET`. Python defaults are timezone-aware UTC; server defaults use `TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')`. Device-reported time and server-received time are separate where relevant.
- Sensor values use `DECIMAL(18,6)` and retain original raw value/unit separately from normalized value/unit. `sensor_catalog` seeds the five supported parameter codes and canonical units: pH → `pH`, TDS → `mg/L`, turbidity → `NTU`, temperature → `degC`, and water level → `m`. These are storage conventions; actual hardware units must be mapped using documented sensor specifications and a versioned conversion.
- `water_readings` is a normalized parameter-per-row time series. When a configured sensor is missing, persist a row with `quality_status='missing'` and NULL raw/normalized values; checks prevent a missing reading from carrying a numeric value. Valid readings require raw and normalized values. A composite foreign key enforces the catalog's canonical normalized unit.
- `reading_batches.source_kind` distinguishes `hardware`, `simulated`, `manual`, and `imported`. Hardware-origin rows require a device ID; sequence values are unique per device when present. Raw payload, schema version, device time, observed time and received time support audit/provenance. Simulated data is never represented as hardware data.
- Raw observations are treated as append-only by application policy. Corrections are new records with provenance rather than overwrites. The runtime DB role should not have delete permission and should grant update only where the domain lifecycle requires it.

## Normalized entities

| Tables | Purpose |
| --- | --- |
| `users`, `roles`, `user_roles`, `site_memberships`, `auth_sessions` | User identity, Argon2id password hash, global role grants, site-scoped role grants, and hashed refresh-token/CSRF digests with expiry, rotation and revocation state. `email_normalized` is unique. A check constraint accepts only the Argon2id hash prefix; there is no plaintext password column. Seeded roles include global `admin` and site roles `owner`, `operator`, and `viewer`; public registration grants no role. |
| `sites`, `site_provisioning_requests` | Domestic/industrial sites and administrator-reviewed industrial requests. Domestic self-service grants `owner` only on the new site. Approved industrial requests create a site and grant the requester site-scoped ownership. A requester cannot create or approve their own industrial site through the public API. |
| `devices`, `sensor_catalog`, `device_sensors`, `sensor_calibrations` | Multi-device/site inventory, five parameter types, physical sensor instances/slots and auditable calibration validity/method/reference. Device and site associations are constrained together for telemetry, commands and cycles. Device secrets are Argon2id hashed and have an issuance timestamp; the raw secret is returned only once during provisioning. |
| `reading_batches`, `water_readings` | Timestamped raw/normalized measurement history, multiple parameters per device, source type, nullable missing measurements, quality status and provenance. Indexed by site/device/parameter and time. |
| `training_datasets`, `training_runs`, `training_run_datasets`, `model_versions` | Dataset source/version/license/access/checksum, split roles, run code/runtime/schema/preprocessing versions, seed, hyperparameters, library versions and metrics, plus model artifact/version/checksum. No model is trained or registered in this milestone. |
| `predictions`, `prediction_probabilities` | Site-scoped inference output, model version, input reading window, generated timestamp, numeric or labeled output, optional confidence/limitations, and one probability row per class where applicable. |
| `alerts`, `notifications` | Site-scoped alert lifecycle and per-user delivery/read state. Threshold semantics remain a separately reviewed policy, not a database assumption. |
| `purification_cycles` | Treatment history, operator/method/status and before/after reading-batch links. Composite FKs enforce that referenced devices and before/after batches belong to the same site. It records history only; no control is implemented. |
| `filter_assemblies`, `filter_maintenance` | Filter installation/retirement and inspection/replacement history. |
| `device_commands`, `device_command_acknowledgements` | Auditable command/acknowledgement records for future integration. Their presence does not implement or authorize physical control. Device/site pairing is constrained. |
| `audit_logs`, `user_preferences` | Actor/site/request audit metadata and per-user preferences. Never log credentials or tokens. |

## Site isolation

The schema stores a site ID on site-owned records and uses composite foreign keys where practical to prevent mismatched device/site or reading-batch/site relationships. SQL Server row-level security is not configured. The backend must derive site scopes from `site_memberships`, authorize each requested site, and apply site predicates inside every database query and WebSocket subscription; see `API_CONTRACT.md`. A supplied `site_id` is never sufficient authorization. This database layer alone does not prevent a privileged SQL account from reading another site's rows.

## Migrations and commands

The initial revision creates the normalized application schema; `d9b272091395` adds ML training metadata; `e4f8c4a2d1b7` adds authentication sessions, device credential hashes and role seeds; `c6043e1b497f` adds site-scoped ownership and industrial provisioning requests. The ORM metadata contains 28 application tables. The live database is at `c6043e1b497f` with 29 user tables including `alembic_version`, 48 foreign keys, 26 check constraints and 69 indexes. The seeded site roles include `owner`, `operator`, and `viewer`; global `admin` remains a separate role. Alembic uses `database/migrations/env.py` and strictly requires `MIGRATION_DATABASE_URL`; API processes use only `DATABASE_URL`. Full catalog verification used the authorized local maintenance identity. The runtime account intentionally cannot read the three model-training provenance tables, so `database.verify_schema` must be run with the documented maintenance/migration identity for a complete catalog comparison. Runtime health uses `SELECT 1` and checks the migration revision.

From the repository root with the root `.venv` active and environment variables set:

```powershell
python -m database.verify_connection
python -m database.verify_schema
python -m alembic -c database/alembic.ini upgrade head
python -m alembic -c database/alembic.ini check
```

`database/create_database.py` requires a separate `SQLSERVER_ADMIN_URL` connected to `master`. It checks the target name, confirms the database does not already exist, checks server create permission, and creates only `AIWaterGuardian` or a uniquely named project migration-test database. If the target already exists, it stops for ownership confirmation rather than modifying it. Local non-elevated access is configured through a loopback-only TCP listener and separate SQL runtime/migration identities; see `SQLSERVER_SECURITY_SETUP.md`.

## Open operational decisions

- Keep separate least-privilege SQL Server runtime and migration identities; do not use the development sysadmin account at runtime.
- Configure and verify certificate handling for non-elevated local development and future deployment; local `TrustServerCertificate=yes` is development-only.
- Define retention, backup/restore, deletion/audit, SQL Server edition/licensing, and query-volume partition strategy before collecting field data.
- Enforce site access in the backend; revisit SQL Server Row-Level Security only if a reviewed deployment design needs a database-enforced tenant boundary.


## Milestone 8 database extension

Alembic head `f8014a7d2001` adds `treatment_profiles`, `treatment_sessions` and `treatment_transitions`. Main AIWaterGuardian has 32 user tables including alembic_version and 56 foreign keys. The pre-M8 copy-only backup was checksum-verified before migration; details are in SQLSERVER_SECURITY_SETUP.md.

- Profiles hold immutable same-site versioned policy JSON and reviewing user. Session creation freezes the exact policy as part of its evidence; simulation teaching policies are not actual hardware settings.
- Sessions hold observation/simulation mode, optional same-site profile/batch, synthetic scenario, initiating user, request key/hash, state, expected version, expiry and source/decision snapshots. Compound site foreign keys prevent cross-site batch/profile binding. A CHECK prevents simulation/batch mixing. A filtered unique site/mode index prevents concurrent active sessions of the same mode. State and positive-version checks constrain storage; service graph constrains transitions.
- Append-only transitions hold same-site session/sequence, from/to state, UTC time, reason, user/system identity, request key/hash and full sensor/decision evidence, including refreshed observation safety checks. Unique sequence and request keys prevent duplicate events; optimistic SQL updates protect competing writers.
- Existing filter maintenance, calibration, PurificationCycle, prediction/model-version and AuditLog entities are reused. New sessions are recommendation/simulation state, not duplicates of actual cycle history. No simulation writes telemetry, actual cycle rows, predictions or DeviceCommand.
- Runtime has SELECT/INSERT on profiles/transitions and SELECT/INSERT/UPDATE on sessions; no DELETE or DDL. Migration identity remains separate. No credential, unrelated database or SQL Server listener changes occurred.
