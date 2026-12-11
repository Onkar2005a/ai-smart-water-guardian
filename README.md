# AI Smart Water Guardian

**Self-Adaptive Water Purification & Quality Prediction System** — final-year engineering project.

The project is planned for domestic and industrial water-quality monitoring. It combines a React/TypeScript dashboard, a Python API, SQL Server persistence, reproducible local ML pipelines, and ESP32 sensor integration. The current milestone implements the database foundation only; it does not include frontend features, authentication endpoints, trained models, or hardware control.

## Repository map

- `frontend/` — React, TypeScript, Vite dashboard and client-side state/query integration.
- `backend/` — FastAPI, Pydantic, SQLAlchemy, Alembic, JWT and Argon2 integration.
- `database/` — SQL Server SQLAlchemy models, Alembic migrations, safe database setup and verification helpers.
- `ml/` — dataset documentation, reproducible training/evaluation pipelines, model registry/artifact conventions, and inference adapter contract.
- `hardware/` — ESP32 protocol, provisioning, telemetry, and actuator safety requirements.
- `tests/` — shared contract, integration, and eventual module-level test plans.
- `docs/` — cross-module architecture and milestone documentation.

## Read these first

1. [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
2. [`docs/DEVELOPMENT_PLAN.md`](docs/DEVELOPMENT_PLAN.md)
3. [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md)
4. [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md), [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md), [`docs/ML_CONTRACT.md`](docs/ML_CONTRACT.md), and [`docs/HARDWARE_INTEGRATION.md`](docs/HARDWARE_INTEGRATION.md)
5. [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md)

## Prerequisites to confirm

- Python 3.11 or 3.12 and Node.js LTS with npm. The development machine currently reports Python 3.12.10, Node.js 24.14.0, and npm 11.11.0; compatibility still needs to be checked when module manifests are introduced.
- A reachable Microsoft SQL Server instance and a least-privilege development database identity. `sqlcmd` is installed, but server availability has not been verified.
- ODBC Driver 18 for SQL Server (or a documented compatible driver), plus network/firewall access if SQL Server is remote.
- ESP32 board, sensor models, calibration procedures, electrical interface details, and a safe test setup before hardware integration.
- Approved, documented water-quality datasets and target domain/use case before training or safety interpretation.

No paid services, hardware, or cloud resources were installed or provisioned.

## Configuration

Copy the relevant `.env.example` to a local `.env` for each module and fill values locally. Never commit real secrets. Templates are placeholders, not working credentials or a promise that the corresponding service is configured.

## Database development

Python 3.12 virtual environment: `.venv`. Install the database toolchain with `python -m pip install -r database/requirements.txt`; resolved versions are recorded in [`database/requirements.lock.txt`](database/requirements.lock.txt). For local SQL Server, configure `SQLSERVER_ADMIN_URL` (master, database creation only) and `DATABASE_URL` (project database) using Windows integrated authentication or a URL-encoded SQLAlchemy URL supplied via the process environment. `database/.env.example` shows the local Driver 18 integrated-auth form. Do not use a sysadmin identity for the application runtime.

After verifying SQL Server connectivity and permissions, create the dedicated database and apply the schema:

```powershell
python -m database.create_database
python -m alembic -c database/alembic.ini upgrade head
python -m database.verify_connection
python -m database.verify_schema
python -m alembic -c database/alembic.ini check
```

`pytest -q tests/test_database_models.py` runs dialect/model checks. The SQL Server CRUD smoke test runs with `AIWG_RUN_DB_INTEGRATION=1` and `DATABASE_URL`; fixture rows are rolled back. For migration rollback, use a new uniquely named `AIWaterGuardian_MigrationTest_<hex>` database and downgrade to `base` there.

## Development status

Milestone 0 is approved; Milestone 1 establishes the SQL Server database foundation and is awaiting review. Follow [`docs/DEVELOPMENT_PLAN.md`](docs/DEVELOPMENT_PLAN.md); each milestone requires its own verification and explicit approval before work proceeds to the next milestone.

