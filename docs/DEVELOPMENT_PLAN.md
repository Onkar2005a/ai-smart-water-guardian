# Development plan

Proceed milestone by milestone. Verify each milestone against its acceptance criteria, report evidence and unresolved issues, and wait for explicit approval before starting the next milestone.

## Milestone 0 — Shared foundation (approved)

Workspace inspection, Git initialization, module directories, environment templates, and shared contracts. Approved by the user on 2026-12-11.

## Milestone 1 — Database design and implementation (approved)

Design and implement the normalized SQL Server schema and SQLAlchemy 2.x models, Alembic configuration/revisions, safe database creation and verification helpers, dependency environment, and cross-module database/site-access contract. Verify against the dedicated SQL Server development database; exercise CRUD and migration upgrade/downgrade in an isolated project test database. Do not add authentication endpoints, frontend pages, ML training, or hardware control.

**Exit evidence:** installed instance/service and ODBC inventory; dedicated database only; applied existing migrations and table/constraint/index verification; CRUD test; isolated upgrade/downgrade; no secret/venv/generated artifacts tracked; updated shared docs and Git commit. Milestone 1 was approved by the user.

## Milestone 2 — Backend foundation (approved)

FastAPI service configuration, authentication/authorization, site-scoped query boundary, validation/error conventions, REST/WebSocket endpoints, and least-privilege SQL Server connectivity are implemented. No physical control behavior is enabled. Full test and live SQL Server verification passed on 2026-12-12. The user approved Milestone 2 on 2026-12-12.

## Milestone 3 — Premium frontend design system and application foundation (approved)

The React/TypeScript/Vite foundation, shared design system, responsive shell, reusable accessible components, authentication, protected routes, session restoration, and first-run flow were implemented against the approved dashboard and logo references. The user accepted the technical implementation and directed the project to continue with visual review and Milestone 4.

## Milestone 4 — Complete dashboard (approved)

The responsive Overview and working pages for live monitoring, predictions, purification/treatment history, devices/sensors, analytics/reports, alerts/notifications, and settings are integrated with the real FastAPI contracts. Domestic onboarding creates a site and grants owner membership only within that site. Industrial onboarding submits an administrator-reviewed request; approval creates the industrial site and site-scoped owner membership. Neither path grants global administrator permissions.

The Overview follows the approved composition, adds an industrial operations variant, and consumes only site-scoped API records. No readings, predictions, scores, device states, filter-health claims, or safety conclusions are fabricated. No trained ML model exists; prediction state is `model_unavailable`. Physical actuator control remains disabled. A 7px 390px header overflow found during browser review was corrected.

**Verification evidence (2026-12-13):** live UI review completed registration, login, domestic site provisioning, profile update, password change, logout, and returning-user login against the local FastAPI/SQL Server service. The disposable account and empty test site were removed using the existing maintenance identity. The route smoke review opened all eight sections. Viewports at 360, 390, 768, 1024, 1440, and 1920 CSS pixels had no horizontal overflow after the fix. Frontend typecheck, lint, tests (3 files/5 passed), and production build passed. Backend live suite including SQL Server integration passed (28 passed, two non-failing Starlette deprecation warnings); Alembic reported no pending operations. Desktop/mobile dashboard and login/registration/onboarding captures were shown during browser review; captures are not versioned. The user approved the technical implementation.

## Milestone 5 — Dataset collection, EDA and ML preparation (approved with limitations)

Read all shared contracts; installed the ML/EDA stack in the existing Python 3.12 environment; acquired CWC and CPCB NWDP source CSVs; recorded URLs, metadata, license caveats, dimensions, checksums, units, provenance and limitations; created source-preserving preprocessing, a reproducible EDA script and notebook, charts, data dictionary, feasibility report, evaluation configuration, and parser tests. The two raw sources remain separate and Git-ignored. Preprocessing tests pass (5 passed); EDA artifacts regenerate from actual source files; all notebook cells execute. No model is trained. Classification is blocked for lack of verified labels; CWC pH/TDS only allows cautious manual-sample exploratory research, not validation of the ESP32 real-time stream; anomaly screening has no ground truth. See `ml/FEASIBILITY_REPORT.md`. User approved Milestone 5 with the documented limitations.

## Milestone 6 — Machine learning training and evaluation (approved)

Per the user's revised sequence, trained and compared offline CWC pH/TDS regressors and baselines, plus unsupervised novelty detectors. Actual metrics, rights limits, artifact metadata, plots, notebook and inference scripts are in `ml/reports/training/`. Classification remains blocked without independent traceable labels. No learned model demonstrated sufficient evidence for deployment; live backend remains model_unavailable. Milestone 6 was approved; integration subsequently completed in Milestone 7.

## Later milestone — Hardware telemetry integration

Implement device identity/provisioning and sensor telemetry only after board, sensor, calibration, transport and security decisions. Exercise malformed, stale, disconnected, replayed and out-of-range payloads. Validate safe local behavior before considering any actuator path.

## Later milestone — End-to-end verification and handoff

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

1. The approved dashboard reference and the mark crop are saved in `docs/design-references/`.
2. Local SQL Server development configuration is complete: only the default `MSSQLSERVER` instance accepts TCP connections, bound to `127.0.0.1:1433`; no firewall rule was added. Runtime and migration SQL principals are separate and scoped to `AIWaterGuardian`. SQL Browser remains stopped and is not required for the static local port. See `SQLSERVER_SECURITY_SETUP.md` for verified state and backup details.
3. The SQL Server installation is Enterprise Evaluation Edition; confirm the edition/licensing appropriate to the eventual project deployment.
4. Supported physical sensor models, specifications, calibration references/schedule, accuracy and operating ranges remain unknown; current unit codes are storage conventions only.
5. Target classification label, governing jurisdiction/standard, intended users and acceptable use are unknown; do not infer safety from model output.
6. Public NWDP sources and checksums are documented in `ml/DATASETS.md`; clarify their portal “Other (Open)” reuse terms before redistribution/training decisions. Verified classification labels, task-specific prediction horizons, and ESP32 data equivalence have not been selected.
7. Domestic/industrial organization tenancy, data retention, network topology, and deployment target need decisions.
8. ESP32 board revision, firmware toolchain, sensor wiring, device authentication, transport, offline buffering, and actuator scope are unknown.
9. Actual development chat owners are not yet assigned; shared documentation is the coordination baseline.
10. Publicly registered users start without roles or site access. Domestic self-service creates one site-scoped owner membership; industrial requests require an administrator decision. See `API_CONTRACT.md`.


## Milestone 7 — ML, backend and frontend integration (technical implementation approved)

The user's revised sequence supersedes the earlier proposed Milestone 7 handoff scope. Implemented centralized registry, licensing/experimental/inference/domain/input-provenance gates, validated persistence wiring, deterministic reference assessment, complete AI Predictions evidence/history UI, and future calibrated ESP32 collection/retraining documentation. Nine CWC entries remain inactive; no deployment or actuator control. See PROJECT_STATUS and ML_INTEGRATION for verification and limitations. Wait for user approval after this milestone.

## Milestone 8 — Adaptive purification decision engine (approval pending)

Implemented modular deterministic recommendations with optional validated ML advisory context, reviewed site policies, one-batch sensor/calibration/device/service checks, configured historical-rate review, and an auditable explicit state machine. Physical hardware actuation remains disabled. Eight isolated synthetic scenarios support software demonstration only; no treatment-performance or potability claim. SQL Server migration adds three narrowly granted tables and reuses existing maintenance/calibration/cycle/audit entities. Both AI Predictions and the new Purification page received desktop/tablet/mobile browser review. Wait for approval before ESP32 hardware integration.

## Milestone 8.1 · Visual approval gate

A and B are ready for review. See [the audit and journeys](UX_REFINEMENT.md). Pause here. After visual approval, C covers remaining customer pages, D covers authorized administration and research workflows, and E verifies all journeys and release quality. Keep virtual integration paused until refinement approval.
