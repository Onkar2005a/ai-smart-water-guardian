# Project status

**As of:** 2026-12-13 (Asia/Calcutta)
**Current milestone:** 4 — Complete premium dashboard and functional frontend
**State:** Milestone 4 implementation and verification are complete; awaiting user approval before the next milestone.

## Milestones

- Milestone 0 scaffold, Milestone 1 database design, and Milestone 2 backend/security implementation are approved.
- Milestone 3 design system and application foundation are accepted.
- Milestone 4 adds the completed dashboard, functional application pages, live backend integration, and domestic/industrial site onboarding. It is ready for user review; Milestone 5 has not started.

## SQL Server and database

- The target is `AIWaterGuardian` on the default `MSSQLSERVER` instance, SQL Server 17.0.1000.7. TCP listens only at `127.0.0.1:1433`; no firewall rule was added and other instances/databases were not changed.
- Alembic head is `c6043e1b497f`. Full catalog verification through the authorized maintenance identity found 29 user tables (28 application tables plus `alembic_version`), 48 foreign keys, 26 check constraints, and 69 indexes. Seeded roles include global `admin` and site-scoped `owner`, `operator`, and `viewer`.
- A checksummed pre-migration backup was verified: `C:\Program Files\Microsoft SQL Server\MSSQL17.MSSQLSERVER\MSSQL\Backup\AIWaterGuardian_pre_Milestone4_20261212T193635Z_5b961e6f.bak`.
- The runtime SQL principal is `AIWG_RuntimeLogin` and remains non-sysadmin, non-db_owner, and without DDL. The migration identity remains separate. Runtime has only necessary API DML for the provisioning request table and cannot delete/alter it. The migration role has scoped `REFERENCES` on `dbo.sites` and `dbo.users` for its foreign keys.
- Runtime access intentionally excludes `training_datasets`, `training_run_datasets`, and `training_runs`; complete catalog verification therefore uses the authorized maintenance identity. No live schema drift was found by `alembic check`.

## Backend and onboarding

- FastAPI remains modular under `backend/app/`; public registration uses Argon2id and cannot assign global or site roles. JWT refresh is CSRF-protected and rotated. Site-scoped APIs, device-authenticated ingestion, WebSocket authorization, and consistent errors remain in force.
- Domestic onboarding creates a domestic site and assigns the user `owner` on that site only. Industrial onboarding submits an approval request; global administrators review it, and approval grants scoped ownership to the requester. Owners may add/remove only operator/viewer memberships on their site.
- The API includes current site/device/sensor/readings/summary/reports/prediction/alert/notification/treatment/filter/calibration/preferences/health routes. Prediction responses remain `model_unavailable`; no model was trained. Command history/acknowledgement is preparatory only; actuator control is disabled.

## Frontend

- Local preview: [http://localhost:5173](http://localhost:5173). FastAPI: `http://127.0.0.1:8000`; Swagger: [http://127.0.0.1:8000/api/v1/docs](http://127.0.0.1:8000/api/v1/docs). The frontend should use `localhost` to match the explicit default CORS origin.
- The approved dashboard image and logo crop remain in `docs/design-references/`. The Overview now follows the approved hero/metrics/trend/operations composition, with domestic and industrial variants. Working pages cover monitoring, predictions, purification history and maintenance, devices/sensors, reports, alerts/notifications, and settings.
- TanStack Query connects pages to FastAPI; authenticated WebSockets provide update-channel state and invalidate/refetch site data on events/reconnect. The status badge reports WebSocket update availability, not device presence. Reading/source labels distinguish observed hardware, simulated, imported, manual, missing, and unavailable states.
- No live readings, predictions, safety score, filter health, or device state is fabricated. The local review site had no devices or readings. No physical control is enabled.
- Browser review completed registration, login, domestic site creation, site-scoped owner role, profile update, password change, logout, and returning-user login against the real backend/database. All eight navigation sections rendered. The temporary review account, its empty site and sessions were removed with the existing maintenance identity. The runtime database permissions were not broadened.
- Desktop/mobile dashboard and login, registration, and onboarding screenshots were displayed during the review. Screenshot files are not committed; the two approved reference images are versioned in `docs/design-references/`.

## Verification performed

- Frontend: `npm run typecheck` passed; `npm run lint` passed; `npm test -- --run` passed (3 files, 5 tests); `npm run build` passed with Vite 8.4.1. Code splitting leaves each emitted JavaScript chunk below 500 kB.
- Backend: with `AIWG_RUN_DB_INTEGRATION=1`, `python -m pytest tests -q` passed (28 passed; two non-failing Starlette deprecation warnings), including live SQL Server integration and site provisioning tests.
- Alembic: `python -m alembic -c database/alembic.ini check` reported `No new upgrade operations detected.` The M4 migration is applied to the development database; its isolated upgrade/downgrade cycle passed and the test database returned to base.
- Live UI registration/login/profile/password/logout/site provisioning succeeded. At first the review used `127.0.0.1:5173`, which the backend's explicit localhost-only CORS allowlist correctly rejected; using the documented `localhost:5173` origin resolved it without changing backend CORS.
- Responsive browser checks at 360, 390, 768, 1024, 1440, and 1920 CSS-pixel widths measured no horizontal document overflow after fixing the 390px topbar/site-selector overflow. Mobile drawer navigation was exercised.
- The backend health and Swagger endpoints returned HTTP 200 on the running local services. The services remain running for the local preview.

## Security and repository status

- Runtime and migration credentials remain in ACL-restricted files under `%LOCALAPPDATA%\AIWaterGuardian`, outside the OneDrive workspace. Git ignores environment files, virtual environments, caches, and generated build artifacts.
- Physical actuator control, ML model training, and deployment are out of scope and have not started.

## Remaining prerequisites

- Select and license review of real ML datasets, task labels/horizons, and validation groupings before model training.
- Confirm ESP32 board/sensor models, calibration policy, physical ranges, device transport, and field safety review.
- Approve operating jurisdiction, evidence, and qualified policy before making any water-safety interpretation.
- Decide retention, deployment topology, SQL Server edition/licensing, and production certificate validation before deployment.
