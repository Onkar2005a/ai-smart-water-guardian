# Architecture

## Product boundary

The system is intended to monitor domestic and industrial water-quality signals, present readings and trends, provide explicitly qualified model outputs, and support an ESP32 telemetry path. It is a monitoring and decision-support project. No treatment-control behavior, regulatory interpretation, or water-safety guarantee is defined by this scaffold.

## Modules and responsibilities

| Module | Owns | Does not own |
| --- | --- | --- |
| `frontend/` | Responsive application shell, authentication UX, presentation, client cache/query lifecycle, connection state | Credential validation, role grants, authoritative thresholds, model fitting, direct hardware control |
| `backend/` | Authentication/authorization, request validation, API, domain services, persistence boundary, WebSocket authorization and fan-out, inference orchestration | Model training, UI state, electrical safety interlocks |
| `database/` | SQL Server schema, constraints/indexes, migration/data-retention conventions, data dictionary | Application business workflows or secrets |
| `ml/` | Dataset provenance, leakage-safe splits, preprocessing, baselines, evaluation, model serialization and version metadata | Fabricated observations, undocumented dataset substitutions, direct actuator commands |
| `hardware/` | ESP32 firmware integration contract, device identity, telemetry encoding, local fail-safe requirements | Making cloud availability a prerequisite for a safe local state |
| `tests/` | Cross-module contract and integration verification plans and fixtures based on documented/approved data | Synthetic evidence presented as measured product behavior |

## Proposed flow

1. ESP32 samples configured sensors and sends timestamped, unit-bearing telemetry over an authenticated transport (candidate: HTTPS ingestion plus WebSocket for server-to-dashboard live updates; device transport/security details require board/network review).
2. Backend validates device, payload, units, timestamps, ranges, and replay/idempotency metadata before persistence.
3. Backend stores immutable raw observations and separately stores normalized/quality-flagged records where needed; the mapping is versioned and auditable.
4. ML inference receives an explicit feature schema/version and returns a versioned result with provenance and uncertainty/limitations. The backend currently reports `model_unavailable`; training stays in `ml/` and never happens implicitly in an API request.
5. Frontend consumes the versioned REST and WebSocket contracts and distinguishes missing, stale, invalid, predicted, and observed values.

The backend implements the REST, SQLAlchemy persistence boundary, authentication/session lifecycle, site authorization, device credential verification, telemetry validation, and process-local WebSocket fan-out described below. The default local SQL Server instance listens only on loopback, with separate least-privilege runtime and migration principals. The API and Alembic migration were verified against `AIWaterGuardian`. Hardware firmware, trained ML artifacts, durable event delivery, and physical control are not implemented.

## Cross-module invariants

- UTC ISO 8601 timestamps with an explicit `Z`/offset on the wire; store normalized UTC and preserve source-device time separately when supplied.
- Stable UUID identifiers map to SQL Server `uniqueidentifier`; SQLAlchemy stores timezone-aware values as `DATETIMEOFFSET`.
- Sensor code and canonical unit are explicit. The catalog seeds pH (`pH`), TDS (`mg/L`), turbidity (`NTU`), temperature (`degC`) and water level (`m`). Never silently infer units or convert without a versioned conversion rule.
- Persist observed and model-derived values with distinct provenance. Raw and normalized values are separate, simulated/hardware sources are distinguished, and missing observations remain NULL with a quality status.
- Tenant/site authorization is enforced server-side on every read, write, and socket subscription using `site_memberships`; the database does not enable SQL Server Row-Level Security.
- Schema changes use Alembic migrations through the separate `MIGRATION_DATABASE_URL`; runtime uses `DATABASE_URL`. Model artifacts have independent versioning and metadata.
- Secrets, access tokens, and raw credentials do not appear in logs, model artifacts, or frontend bundles.

## Proposed deployment shape

Local development first: Vite dev server, FastAPI process, local/reachable SQL Server, and a separately invoked ML training environment. No cloud provider, paid service, or deployment target is selected.

## Database implementation

The shared schema is implemented in SQLAlchemy 2.x with Alembic migrations under `database/`. It contains normalized identity/site/device/sensor/readings, ML provenance and prediction probabilities, alert/notification, treatment/filter/calibration, device-command/acknowledgement, audit, preferences, device credential hashes, and revocable authentication sessions. The normal non-elevated FastAPI process connects to SQL Server as `AIWG_RuntimeLogin`; Alembic uses `AIWG_MigrationLogin`. The API does not fall back to another database. `SQLSERVER_SECURITY_SETUP.md` records the local loopback-only configuration and scoped permissions.

## Implemented backend boundary

`backend/app/` separates configuration/security, DB sessions, API dependencies, REST/WebSocket routers, Pydantic schemas, auth/ML/event services, middleware, and the interactive admin bootstrap CLI. Access tokens are session-checked; refresh identifiers are hashed and rotated with a conditional update; passwords/device secrets use Argon2id. Site membership predicates are applied to scoped queries. Telemetry ingestion derives site ownership from the authenticated device and preserves payload provenance. Events are in-process only and require REST refetch after reconnect. The command path records acknowledgements only; it has no command creation or actuator dispatch.

## Frontend application

`frontend/` follows the approved dashboard reference and logo with responsive navigation, light/dark tokens, self-hosted Inter and Cormorant Garamond fonts, reduced-motion-aware transitions, accessible login/registration, and a first-login flow. Access tokens stay in memory; refresh uses the existing CSRF-protected cookie contract. Domestic onboarding creates a site with owner scope restricted to that site; industrial onboarding submits a request for administrator approval. Neither usage type grants a global role.

The overview, monitoring, predictions, purification/history, devices/sensors, reports, alerts/notifications, and settings routes use the established versioned API and TanStack Query. The dashboard displays observed values and provenance from the site API, missing/null readings, device state, alerts, recorded maintenance, and explicit model-unavailable state. Industrial dashboards add site operations and multi-device analytics context. The live connection indicator describes the authenticated WebSocket update channel, not hardware presence. No sample readings, model outputs, score, or safety assertion is added. Treatment records do not dispatch commands; physical actuators stay disabled.

## Decisions still needed

See open questions and risks in `DEVELOPMENT_PLAN.md`: deployment/network assumptions, device transport, tenant model, dataset/license and intended label semantics, supported sensors/units/calibration, retention, and control scope.


## Milestone 7 ML integration boundary

Backend central model registry loads reviewed JSON metadata independently of Joblib, exposes historical evaluation and enforces separate status, licensing, baseline and input-provenance gates. Default CWC entries are inactive; no catalog read deserializes models. The trusted loader checks path containment, exact-byte checksums and runtime compatibility before loading. PredictionService/repository remain the validated persistence boundary; no schema migration or runtime privilege expansion was needed. Deterministic reference assessment is a separate service using a same-site single sample batch. The frontend queries registry, history and assessment through the existing API client/TanStack Query; no fake outputs or browser-side ML are added. See `ML_INTEGRATION.md`.
