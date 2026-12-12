# Project status

**As of:** 2026-12-13 (Asia/Calcutta)
**Current milestone:** 3 — Premium frontend design system and application foundation
**State:** Milestone 2 is approved. Milestone 3 foundation is implemented and verified, pending visual review and user approval.

## Milestones

- Milestone 0 scaffold is approved.
- Milestone 1 database design and implementation is approved.
- Milestone 2 backend, SQL Server connectivity, migration, live integration, API verification, and documentation are complete and approved by the user on 2026-12-12.
- Milestone 3 uses the approved dashboard image and logo crop in `docs/design-references/`; its frontend foundation and authentication/onboarding flows are implemented against the reviewed OpenAPI contract. The user review gate remains open.

## SQL Server configuration and database

- AIWaterGuardian was confirmed hosted on the default MSSQLSERVER instance and ONLINE. The non-elevated Windows-integrated Driver 18 connection initially failed with [08001] Named Pipes Provider: Could not open a connection to SQL Server [5] and a login timeout.
- The existing Windows SQL sysadmin mapping is not used by the backend. After verifying port 1433 was free and checking for dependent applications, only MSSQLSERVER was restarted and configured for Mixed Mode and TCP/IP bound to 127.0.0.1:1433. ListenOnAllIPs=0; other IP entries and the existing IPAll value were preserved. No firewall rule was added. SQLEXPRESS and MSSQLSERVER01 were not reconfigured. SQL Browser and Named Pipes were not enabled.
- Instance inventory found MSSQLSERVER, SQLEXPRESS, and MSSQLSERVER01; all three services were running at inspection, and SQL Browser was stopped. Only the default instance was restarted.
- The pre-restart dependency check found no QueueMate service, process, installed application entry, or SQL session. Other databases, existing SQL logins, and other instance configuration were preserved.
- A checksummed copy-only backup was made immediately before the migration and passed RESTORE VERIFYONLY WITH CHECKSUM: C:\Program Files\Microsoft SQL Server\MSSQL17.MSSQLSERVER\MSSQL\Backup\AIWaterGuardian_pre_Milestone2_migration_20261212T044651Z_aca175dc.bak.
- Separate SQL principals and database roles exist: AIWG_RuntimeLogin / AIWG_RuntimeRole and AIWG_MigrationLogin / AIWG_MigrationRole. Runtime is not sysadmin, db_owner, or db_ddladmin; it has no DDL permission, cannot delete water readings or auth sessions, and cannot read audit or training tables. It can insert audit rows. The migration role is scoped to schema dbo and required Alembic/bootstrap operations; it is not sysadmin or db_owner.
- FastAPI ran under the normal, non-elevated Windows process identity and connected to SQL Server as AIWG_RuntimeLogin. Separate generated credentials are stored only in ACL-restricted %LOCALAPPDATA%\AIWaterGuardian\.env and .env.migration. They are outside the synced repository and are not included in Git.
- AIWaterGuardian is at Alembic head e4f8c4a2d1b7. Complete catalog verification found 28 user tables (27 application tables plus alembic_version), 45 foreign keys, 23 check constraints, 66 indexes, and seeded admin, operator, and viewer roles.
- The existing project-owned test database AIWaterGuardian_MigrationTest_3A36B45FCD0B was confirmed empty before use. A test-only database role was added; upgrade to head and downgrade to base passed. The database returned to only an empty alembic_version table.

## Backend implementation

- Modular FastAPI application in backend/app/: configuration, SQLAlchemy sessions, Pydantic schemas, API routers, repositories, services, authentication, authorization, middleware, exception handling, and WebSocket hub.
- Authentication includes public registration without role assignment, Argon2id password hashing, short-lived JWT access tokens, CSRF-protected rotating refresh tokens, server-side session revocation, password change, rate limiting, explicit CORS origins, and an interactive bootstrap-admin CLI.
- Admin, operator, and viewer authorization is site-scoped. Device ingestion uses a hashed per-device credential and derives the site from the authenticated device. Raw telemetry, timestamp, canonical units, missing NULL values, and simulated/hardware provenance are preserved.
- REST covers authentication, sites/memberships, devices/sensors, telemetry, summaries/reports, alerts, notifications, treatment/filter history, preferences, predictions, and health. WebSockets require an authenticated session and authorized site.
- Prediction service returns model_unavailable without an available validated model. No model was trained. Device command history and acknowledgements do not dispatch actuators; physical control remains disabled.
- Live SQL Server verification found that the active-site predicate compiled as invalid SQL Server IS 1. It now uses a dialect-compatible boolean expression, with a regression check for SQL Server compilation.

## Verification performed

- AIWG_RUN_DB_INTEGRATION=1 python -m pytest tests -q — 25 passed, including live SQL Server integration; no skips. Two non-failing Starlette deprecation warnings remain.
- Live Alembic migration-test cycle — upgrade to head passed, downgrade to base passed; test database returned to the empty base revision.
- Runtime SQL principal check — connected as AIWG_RuntimeLogin; confirmed it is not sysadmin/db_owner/db_ddladmin and confirmed restricted read/write/delete permissions.
- FastAPI started on 127.0.0.1:8000 under the normal user process identity. /health/live returned 200, /health/ready returned 200 at revision e4f8c4a2d1b7, Swagger /api/v1/docs returned 200, and OpenAPI /api/v1/openapi.json returned 200 with 45 paths.
- Against the live database: registration returned 201 without roles, login returned 200, Argon2id persistence was confirmed, profile and site reads returned 200, CSRF-protected refresh rotated both tokens, logout returned 204, and the revoked token was rejected with 401. The temporary verification user was deleted afterward.
- SQL Server schema: 28 user tables, 45 foreign keys, 23 check constraints, and 66 indexes; Alembic head and role seed were confirmed.
- The previous offline checks covered Python compilation, dependency consistency, SQLAlchemy metadata, and migration SQL rendering. Full current test results are the live suite above.

## Milestone 3 — Frontend foundation

- Implemented the Vite React/TypeScript foundation with the agreed Tailwind, Framer Motion, Lucide, Recharts, Zustand, TanStack Query, and React Router stack. `frontend/package-lock.json` pins the resolved dependency tree.
- Added a premium authentication shell, login and registration, session restoration, refresh/logout handling, protected routes, current-user profile state, and first-login domestic/industrial onboarding. Onboarding saves only the user's preference draft; it grants no role and does not create sites, devices, readings, or predictions.
- Added the responsive navigation shell and prepared routes for Overview, Live Monitoring, AI Predictions, Purification, Devices, Reports, Alerts, and Settings. Full dashboard functionality and physical control remain out of scope.
- Overview and prediction availability states are API-backed. No sensor values, model outputs, quality scores, or safety claims are fabricated. Simulation mode is an explicit provenance choice with no seeded telemetry.
- Saved the supplied dashboard reference and its logo mark under `docs/design-references/`. The responsive sign-in review captured 360, 390, 768, 1024, 1440, and 1920 CSS-pixel layouts; document overflow measured zero at each width. The browser console reported no warnings or errors. Captures were shown in the review session; no screenshot binaries are committed.
- Impeccable Codex hooks were installed from the package registry. Codex may require enabling the proposed hooks through its `/hooks` review before they run.
- Frontend checks: `npm run typecheck`, `npm run lint`, `npm test -- --run` (3 files, 5 tests passed), and `npm run build` all passed.
- Against the running FastAPI service and SQL Server database, registration (201), login (200), authenticated profile and sites reads (200), onboarding preference save/read (200), token refresh/rotation (200), logout (204), and rejection of the revoked access token (401) all passed. The newly created temporary QA account could not be removed: SQL Server returned `DELETE permission was denied on dbo.user_roles` for database `AIWaterGuardian` (error 229). It has no roles or site access; permissions were not expanded to force cleanup.
- The frontend process used Node 24.14.1/npm 11.11.0; the selected lockfile resolves Vite 8.4.1 and TypeScript 5.9.3. Production assets are ignored under `frontend/dist/`.

## Security and version control

- Populated credentials remain outside the repository in ACL-restricted local environment files. The backend loads the runtime file; Alembic and bootstrap load the separate migration file. .gitignore excludes environment files, virtual environments, caches, logs, and generated artifacts.
- The local development SQL Server listener is loopback-only; no firewall rules were created. TrustServerCertificate=yes is limited to this local development connection and must be replaced with verified certificate validation outside local development.
- The scaffold, database foundation, backend implementation, and backend verification are separated into logical commits. The live-connectivity/security/doc update is its own Milestone 2 completion commit.
- Milestone 2 did not include frontend pages, ML training, deployment, or hardware control. Milestone 3 adds only the foundation, authentication, onboarding, and route shells; ML training, deployment, the full dashboard, and physical hardware control remain out of scope.

## Remaining prerequisites

- New public accounts do not receive site membership. Onboarding preferences can be saved, but site provisioning, membership assignment and device provisioning require an administrator under current backend rules. See `API_CONTRACT.md`.
- SQL Server is Enterprise Evaluation Edition; confirm the appropriate edition for eventual deployment.
- Dataset/license, target prediction labels/horizons, sensor models/calibration references, retention policy, and deployment topology remain open as recorded in DEVELOPMENT_PLAN.md.
