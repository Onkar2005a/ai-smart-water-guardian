# Development plan

Proceed milestone by milestone. Verify each milestone against its acceptance criteria, report evidence and unresolved issues, and wait for explicit approval before starting the next milestone.

## Milestone 0 — Shared foundation (approved)

Workspace inspection, Git initialization, module directories, environment templates, and shared contracts. Approved by the user on 2026-12-11.

## Milestone 1 — Database design and implementation (approved)

Design and implement the normalized SQL Server schema and SQLAlchemy 2.x models, Alembic configuration/revisions, safe database creation and verification helpers, dependency environment, and cross-module database/site-access contract. Verify against the dedicated SQL Server development database; exercise CRUD and migration upgrade/downgrade in an isolated project test database. Do not add authentication endpoints, frontend pages, ML training, or hardware control.

**Exit evidence:** installed instance/service and ODBC inventory; dedicated database only; applied existing migrations and table/constraint/index verification; CRUD test; isolated upgrade/downgrade; no secret/venv/generated artifacts tracked; updated shared docs and Git commit. Milestone 1 was approved by the user.

## Milestone 2 — Backend foundation (in progress)

Implement FastAPI service configuration, authentication/authorization, site-scoped query boundary, validation/error conventions, REST/WebSocket endpoints, and connection through a least-privilege database principal. No physical control behavior. Verify access isolation, API contracts, and SQL Server integration before approval. Backend routes/tests/documentation are implemented, but live database migration/CRUD verification is blocked pending user approval of TCP/IP/Mixed Mode configuration on only the default instance and creation of separate SQL identities. See `SQLSERVER_SECURITY_SETUP.md`. Do not treat Milestone 2 as complete until these checks pass.

## Milestone 3 — ML data and evaluation pipeline

Document sourced datasets/licenses; profile missingness, units, coverage, and label provenance; establish grouped/time-aware leakage-safe validation. Compare suitable classification, forecasting, and anomaly-detection baselines against documented metrics and operational constraints. Train only on approved data; save reproducible artifacts and metadata. Do not publish unsupported safety claims.

## Milestone 4 — Hardware telemetry integration

Implement device identity/provisioning and sensor telemetry only after board, sensor, calibration, transport and security decisions. Exercise malformed, stale, disconnected, replayed and out-of-range payloads. Validate safe local behavior before considering any actuator path.

## Milestone 5 — Frontend dashboard

Implement responsive dashboard from the approved reference and `DESIGN_SYSTEM.md`. Integrate REST/query state and live socket status; include accessible loading, empty, stale, error, and connection states. Respect reduced motion and distinguish measured, estimated, and flagged values.

## Milestone 6 — End-to-end verification and handoff

Verify API/database/ML/hardware contracts together, security boundaries, failure modes and setup instructions. Record observed evidence and limitations. Do not deploy without a separately approved target and release plan.

## Proposed parallel ownership

Four development chats may own frontend, backend, database, and AI/ML respectively. Each must read the shared contracts before changing its module, record contract changes for review, and avoid editing another module's ownership without coordination. Hardware is a cross-cutting integration track; tests verify shared contracts. Parallel implementation begins after the relevant prerequisites and approval gates.

## Acceptance / change control

- Each milestone has a named scope, acceptance evidence, and unresolved-risk list.
- Contract changes update the owning contract document and affected module notes in the same milestone; notify all module owners before dependent implementation proceeds.
- Use documented dataset versions/checksums and fixed seeds where supported. Record library/runtime versions and evaluation splits.
- No fabricated data, metrics, calibration, sensor state, or drinking-water safety claim.
- Hardware automatic-control proposals require explicit interlocks, local fail-safe behavior, manual override, safe state, and a separately reviewed hazard analysis before implementation.

## Open decisions / prerequisites

1. Approved dashboard reference image is not present in the workspace/context; attach or locate it before UI build.
2. `AIWaterGuardian` is migrated through Milestone 1 revisions. For Milestone 2, the current non-elevated process failed to connect (`Named Pipes Provider ... [5]`); default instance TCP/IP is disabled and SQL authentication is off. Obtain approval before enabling TCP/IP/Mixed Mode and creating distinct runtime/migration logins. SQL Browser remains stopped and is not required for a static local port.
3. The SQL Server installation is Enterprise Evaluation Edition; confirm the edition/licensing appropriate to the eventual project deployment.
4. Supported physical sensor models, specifications, calibration references/schedule, accuracy and operating ranges remain unknown; current unit codes are storage conventions only.
5. Target classification label, governing jurisdiction/standard, intended users and acceptable use are unknown; do not infer safety from model output.
6. No approved ML dataset, source, license, provenance, or prediction horizon has been selected.
7. Domestic/industrial organization tenancy, data retention, network topology, and deployment target need decisions.
8. ESP32 board revision, firmware toolchain, sensor wiring, device authentication, transport, offline buffering, and actuator scope are unknown.
9. Actual development chat owners are not yet assigned; shared documentation is the coordination baseline.

