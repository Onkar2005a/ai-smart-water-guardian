# Project status

**As of:** 2026-12-12 (Asia/Calcutta)
**Current milestone:** 2 — Python FastAPI backend and authentication
**State:** Backend implementation and offline/API tests are ready for review, but Milestone 2 is incomplete pending approved SQL Server access configuration and live database verification.

## Milestones

- Milestone 0 scaffold was approved.
- Milestone 1 database design/implementation was approved. Existing `AIWaterGuardian` remains at Alembic revision `d9b272091395`; no unrelated database was changed.
- Milestone 2 implementation is in progress. Backend schema change `e4f8c4a2d1b7` is authored but intentionally unapplied until a separate migration identity is connected.

## SQL Server and identity blocker

- Target remains the default `MSSQLSERVER` instance and database `AIWaterGuardian`. Earlier discovery found SQL Server 17.0.1000.7 Enterprise Evaluation, all three local SQL services running, SQL Browser stopped, ODBC Drivers 17/18 installed, TCP/IP disabled, and Windows-only authentication enabled.
- The actual non-elevated process identity is `onkar\onkar`. Driver 18 integrated authentication to `AIWaterGuardian` failed. Exact primary error: `[08001] [Microsoft][ODBC Driver 18 for SQL Server]Named Pipes Provider: Could not open a connection to SQL Server [5].` The driver also reported login timeout and a server-not-found/network error.
- No changes were made to SQL Server network/authentication settings or SQL identities. No application connection uses a sysadmin identity. The backend was not switched to SQLite/PostgreSQL.
- `docs/SQLSERVER_SECURITY_SETUP.md` provides exact steps for enabling TCP/IP and Mixed Mode only on default instance `MSSQLSERVER`, then creating separate runtime and migration principals/roles. These local system-wide changes require explicit user approval and service restart.
- Consequently, Milestone 2 migration upgrade, SQL Server readiness, CRUD integration, and isolated SQL migration upgrade/downgrade have not passed. Database is not at new Alembic head.

## Backend implementation

- Modular FastAPI app at `backend/app/`: configuration/security, request/session dependencies, Pydantic schemas, repositories/services, middleware, auth/site/monitoring/operations routes, WebSockets, ML inference interface, and admin bootstrap CLI.
- Authentication includes public registration with no role assignment, Argon2id password verification, JWT access and refresh types with issuer/audience, server-side refresh sessions, one-time refresh rotation, logout/password revocation, auth rate limiting, secure cookies/CSRF, explicit-origin CORS, payload bounds, request IDs and common error envelopes.
- `admin`, `operator`, and `viewer` roles use global admin or explicit site membership. Site reads/writes query within site scope; inaccessible sites return 404. Bootstrap requires interactive credentials and `MIGRATION_DATABASE_URL`; it refuses an already assigned administrator.
- Site/device inventory, sensor setup/calibration, heartbeat, hardware reading ingestion, latest/historical readings, dashboard summary, descriptive reports, alerts/ack/resolution, notifications, purification and filter history, preferences, prediction endpoints/status, readiness/liveness, and command acknowledgement routes are implemented. Legacy `/facilities` read aliases match the initial contract.
- Telemetry requires device key ID plus secret. Only a hash is stored; one-time provision response contains the secret. Device site is server-derived. Canonical units are enforced; omitted configured sensors persist as NULL/`missing`; payload, sequence, timestamps, source kind, and data provenance are retained.
- WebSocket events require an access cookie and site membership before accept; session/access scope is revalidated every 15 seconds. Events are in-process only, without persistent replay or multi-worker delivery.
- ML returns explicit `model_unavailable` until a validated artifact is provided. Registry/repository interfaces and output/probability validation are present; no training or prediction row is generated when unavailable.
- Device command history/acknowledgement is read-only/response-only. There is no command creation, dispatch, or automatic physical control.

## Database changes authored (not applied)

- `AuthSession` persists hashed refresh and CSRF digests, expiration, rotation, and revocation data.
- `Device` stores an Argon2id credential hash and issuance timestamp; active-device credential constraint is added.
- Migration seeds `admin`, `operator`, and `viewer` role rows. Public registration does not grant them.
- SQLAlchemy metadata is now 27 application tables. The live database still has 26 from the prior milestone until the new migration runs.

## Verification performed

- Python environment: root `.venv`, Python 3.12.10. Resolved backend/database dependencies are locked in `backend/requirements.lock.txt`: FastAPI 0.167.0, SQLAlchemy 2.1.10, Alembic 1.20.1, pyodbc 5.5.0, Pydantic 2.14.4, pydantic-settings 2.16.4, pytest 9.2.0, argon2-cffi 25.1.0, PyJWT 2.15.1, Uvicorn 0.56.0, and supporting packages.
- `python -m compileall -q backend/app database/migrations` — passed.
- FastAPI OpenAPI schema generated with 45 REST paths; Swagger URL is `/api/v1/docs`.
- `python -m pip check` — passed with no broken requirements.
- `pytest tests -q` — **23 passed, 1 skipped**. The skip is the opt-in live SQL Server integration test. API tests cover Argon2id, JWT validation, registration role exclusion, current-user profile, password change/session revocation, refresh/CSRF rotation and replay, role/scope checks, device auth, hardware/simulated reading provenance and missing NULLs, ML model-unavailable/validation/persistence interfaces, shared error responses, WebSocket denial, and pre-dependency rate limiting. SQLAlchemy DDL and migration graph checks also pass. API tests use isolated fake sessions, not a replacement database.
- `alembic upgrade head --sql` and `alembic downgrade e4f8c4a2d1b7:base --sql` — both rendered successfully offline (665 and 257 lines respectively). This checks migration SQL generation only; it does not apply or execute the migrations.
- Normal identity connectivity check — **failed as above**. Re-running `tests/test_database_integration.py` with `AIWG_RUN_DB_INTEGRATION=1` failed before CRUD with the same Driver 18 `[08001] ... Named Pipes Provider ... [5]` error. No rows or schema were written by that attempt.
- Live migration upgrade, isolated SQL test-database upgrade/downgrade, schema/readiness check, and SQL CRUD remain blocked until the approved runtime/migration SQL identities can connect.

## Version control and secret hygiene

- Prior approved commits remain: scaffold `7e37d67`; Milestone 1 database foundation `4e5cee6`.
- Root and module environment templates contain placeholders only. Runtime uses ignored `.env`; Alembic/admin bootstrap use separate ignored `.env.migration`, which backend Settings do not load. `.gitignore` excludes both env files, virtual environments, cache, logs, local datasets, and generated artifacts.
- Backend implementation and shared documentation are committed as `1ae652c`; live database acceptance remains blocked pending SQL Server configuration and runtime/migration identity verification.

## Required user action

Approve or decline the exact local instance changes in `docs/SQLSERVER_SECURITY_SETUP.md`: enable TCP/IP and Mixed Mode on `MSSQLSERVER` only, configure a local static port, restart only that instance, and create the separate least-privilege `AIWG_RuntimeLogin` and `AIWG_MigrationLogin` scoped to `AIWaterGuardian`. Credentials are generated and stored locally, not sent in chat. Migrations and SQL-backed checks remain blocked until the approved configuration is available.
