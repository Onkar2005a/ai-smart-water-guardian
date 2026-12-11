# Project status

**As of:** 2026-12-11 (Asia/Calcutta)
**Current milestone:** 1 — Database design and implementation
**State:** implementation and verification complete; awaiting user review/approval before Milestone 2.

## SQL Server verification

- Registry instances: `SQLEXPRESS` (`MSSQL16.SQLEXPRESS`), default `MSSQLSERVER` (`MSSQL17.MSSQLSERVER`), and `MSSQLSERVER01` (`MSSQL17.MSSQLSERVER01`). All three SQL Server services were running. SQL Browser was stopped.
- Target: default instance `MSSQLSERVER`, server `Onkar`, SQL Server `17.0.1000.7`, Enterprise Evaluation Edition (64-bit). ODBC Driver 17 and 18 are installed; Driver 18 is used by this project.
- TCP/IP is disabled on all three instances. Normal sandbox connection failed with Shared Memory Provider error `[5]`; elevated Windows-integrated SQLAlchemy/pyodbc connectivity succeeded. The current Windows account reported `sysadmin=1` for setup/migration. Use a separate least-privilege runtime identity; the non-elevated application process connection remains to be verified outside this sandbox.
- `AIWaterGuardian` was confirmed absent before creation, server create permissions were verified, and the dedicated database was created. No unrelated database was modified.
- Migration-test database `AIWaterGuardian_MigrationTest_3A36B45FCD0B` is isolated and downgraded to base. It contains no application tables; Alembic retains its empty `alembic_version` table.

## Python environment and dependency versions

- Root `.venv` uses Python 3.12.10. `.venv/`, bytecode, test cache, `.env`, local data, and generated ML artifacts are ignored by Git.
- Requested libraries are installed and pinned in `database/requirements.lock.txt`: SQLAlchemy 2.1.10, Alembic 1.20.1, pyodbc 5.5.0, Pydantic 2.14.4, pydantic-settings 2.16.4, pytest 9.2.0. Supporting packages include python-dotenv 1.2.4 and tzdata 2026.6 (the latter supplies Windows UTC zone data for Alembic timestamps).
- `database/requirements.txt` declares compatible version ranges; the lock file records the resolved set.

## Database implementation

- SQLAlchemy 2.x models in `database/models.py`; SQL Server configuration/helpers in `database/`; Alembic revisions `b5b570bfbe71` (26 application tables plus five sensor catalog seeds) and `d9b272091395` (training-run reproducibility metadata).
- `AIWaterGuardian` is upgraded to `d9b272091395 (head)`. Verification counted 26 application tables, 44 foreign keys, 21 check constraints, 37 indexes, and all five expected sensor catalog/unit entries.
- `alembic check` reported: `No new upgrade operations detected.`
- Site scope is represented by `site_memberships`; same-site composite FKs protect key device/reading/cycle relationships. SQL Server Row-Level Security is not configured; the future backend is required to enforce site authorization in every query and WebSocket subscription.
- Data model stores observed/raw and normalized readings separately, preserves NULL missing readings, distinguishes simulated from hardware sources, stores UTC-offset timestamps, tracks training dataset/run/model provenance and prediction probabilities, and includes treatment/maintenance/alerts/notifications/device command acknowledgements/audit/preferences.
- No real user, device, sensor, or measurement data was inserted. CRUD fixture rows were rolled back.

## Verification results

- `python -m compileall -q database tests` — passed.
- `pytest -q tests` with integration enabled — **7 passed** (6 model/DDL checks and 1 SQL Server CRUD integration test).
- SQL Server connection check — passed against `AIWaterGuardian` using Driver 18 and Windows integrated authentication in the elevated execution context.
- Schema/relationship inspection — passed; totals above.
- Alembic model parity — passed, no pending operations.
- Isolated migration test — both revisions upgraded to head, then downgraded to base; no application tables remained. Alembic's empty version table remained.
- Initial isolated migration invocation had a PowerShell URL interpolation error; it was corrected and the full upgrade/downgrade completed successfully.
- No ML training, application endpoints, frontend features, hardware control, or deployment were performed.

## Version control

- Scaffold commit: `7e37d67` (`Initial project scaffold`).
- Database implementation commit: `Implement SQL Server database foundation` (separate from the scaffold commit).

## Remaining decisions / prerequisites

1. Create distinct least-privilege migration and runtime SQL principals before backend integration; do not use the setup sysadmin identity at runtime.
2. Verify SQL connectivity under the normal application process context; choose/configure connection protocol and certificate trust for non-elevated local use.
3. Confirm SQL Server edition/licensing for the eventual project deployment.
4. Provide exact sensor models/specifications and calibration references; canonical units in this schema are storage conventions, not claims about hardware output.
5. Choose approved datasets, licenses, labels, and forecast horizon before ML work.
6. Provide the approved dashboard reference before frontend implementation; it was not present in the workspace.

## Approval gate

Milestone 1 is ready for review. Do not begin Milestone 2 until the user approves.

