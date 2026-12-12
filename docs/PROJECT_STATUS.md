# Project status

**As of:** 2026-12-13 (Asia/Calcutta)
**Current milestone:** 5 — Dataset collection, EDA and ML preparation
**State:** Milestone 5 implementation and verification are complete; awaiting user approval before Milestone 6 model training and evaluation.

## Milestones

- Milestone 0 scaffold, Milestone 1 database design, and Milestone 2 backend/security implementation are approved.
- Milestone 3 design system and application foundation are accepted.
- Milestone 4 adds the completed dashboard, functional application pages, live backend integration, and domestic/industrial site onboarding. Its technical implementation is approved.
- Milestone 5 acquired and profiled two official NWDP datasets, added source-preserving preprocessing, an EDA script/notebook and charts, feasibility analysis, an evaluation plan, and preprocessing integrity tests. It is complete pending user approval; no ML model was trained.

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

## Milestone 5 — ML data preparation (2026-12-13)

- Installed the requested ML/EDA stack in the existing isolated Python 3.12.10 `.venv`. Resolved direct versions: NumPy 2.5.5, Pandas 3.1.2, SciPy 1.18.1, scikit-learn 1.10.0, Matplotlib 3.11.2, Seaborn 0.13.2, Joblib 1.6.0, Jupyter 1.1.1. `pip check` reported no broken requirements. Exact resolved dependency closure is in `ml/requirements.lock.txt`.
- Acquired official NWDP CWC Andhra Pradesh manual chemical CSV (1,434 × 52; 22 stations; 1,432 pH and 1,414 direct TDS observations, through 2025-04-21) and CPCB Andhra Pradesh physical CSV (1,393 × 25; 214 stations; 66 turbidity observations, temperature empty; actual data through 2021-12-27). Source links, portal-reported “Other (Open)” license metadata, checksums, methods, units, and limitations are documented in `ml/DATASETS.md`. Raw data are excluded from Git while exact reuse terms remain unclear.
- Reproducible code in `ml/src/preprocess.py` retains source fields/provenance, uses source-specific canonical mappings, preserves nulls and duplicate rows, and does not impute, join unrelated sources, convert conductivity or total solids to TDS, or remove outliers. Coarse pH/nonnegative-value domain flags retain the readings and are not safety limits. `ml/src/eda.py` generates actual dimensions, missingness, station coverage, summary statistics, domain and IQR screening, and five charts; a notebook reproduces and displays these results.
- Feasibility: no accepted class labels; no synchronized five-sensor data; no water-level data. Supervised classification is blocked. CWC pH/TDS permits only cautious exploratory site/time forecasting and unlabeled anomaly screening; this does not establish real-time ESP32 performance or anomaly accuracy. CPCB turbidity is too sparse to represent broad coverage. No model was trained and no drinking-water safety claim is made.
- Verification: ML preprocessing tests passed (5 passed); EDA run regenerated reports and charts from original files; notebook execution completed; `pip check` clean; source raw data ignored by Git. See the Milestone 5 completion report/commit for final verification and repository state.

## Remaining prerequisites

- Confirm reusable license terms for NWDP extracts; obtain traceable classification labels and/or calibrated, synchronized ESP32 data; choose forecast targets/horizons and validation groupings before model training.
- Confirm ESP32 board/sensor models, calibration policy, physical ranges, device transport, and field safety review.
- Approve operating jurisdiction, evidence, and qualified policy before making any water-safety interpretation.
- Decide retention, deployment topology, SQL Server edition/licensing, and production certificate validation before deployment.
