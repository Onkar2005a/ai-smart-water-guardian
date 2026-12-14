# AI Smart Water Guardian

AI Smart Water Guardian is a final-year engineering project for monitoring water quality at homes and industrial sites. It brings sensor readings, alerts, maintenance history and treatment recommendations into one site-scoped dashboard.

**Development status** — Milestones 0–8 are approved. Milestone 8.1 phases A and B have visual approval, and phases C–E are implemented and awaiting final review. Milestone 9 is paused. This snapshot contains the ESP32 communication contract. Physical hardware has yet to be built or validated.

## Features and boundaries

- Register, sign in and set up a domestic site. Industrial provisioning requires administrator approval. Membership and roles determine access within each site.
- Review pH, TDS, turbidity, temperature and water level across devices. Explore historical trends, alerts, treatment records and filter maintenance.
- Distinguish hardware readings from simulations and missing measurements. Parameter assessments and adaptive recommendations are separate from ML predictions.
- Inspect model availability, provenance and exploratory evaluation results. Restricted CWC models remain inactive. Raw research datasets and trained binaries are excluded. See [dataset terms](ml/DATASETS.md) before reproducing research.

**Safety** — These measurements cannot certify drinking-water safety. Physical actuator control is disabled. Simulated treatment outcomes provide no evidence of actual purification.

## Architecture

| Module | Role and technology |
| --- | --- |
| [Frontend](frontend/README.md) | React, TypeScript, Vite, Tailwind CSS, Framer Motion, Recharts, Lucide, React Router, Zustand and TanStack Query |
| [Backend](backend/README.md) | FastAPI and Pydantic REST APIs, authenticated WebSockets, Argon2id passwords and JWT sessions |
| [Database](database/README.md) | Microsoft SQL Server via SQLAlchemy 2 and pyodbc, with Alembic migrations |
| [ML](ml/README.md) | Python, pandas, NumPy, scikit-learn, Joblib and Jupyter for reproducible exploration, forecasting and novelty detection |
| [Hardware](hardware/README.md) | Future ESP32 telemetry, device authentication and safety requirements |

Devices submit readings to FastAPI using device credentials. The API persists observations with their source and timestamps in SQL Server. The dashboard reads site-authorized history over REST and receives updates over WebSockets. The browser has no database credentials.

## Local setup on Windows

Use Python 3.12, Node.js 22.12 or later, npm 11, SQL Server and Microsoft ODBC Driver 18 for SQL Server. Run commands from the repository root in PowerShell.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
npm --prefix frontend ci
~~~

### Configure local secrets

Follow the [SQL Server setup guide](docs/SQLSERVER_SECURITY_SETUP.md) to provision a development database named `AIWaterGuardian` and separate runtime and migration identities. Create local templates outside the synced workspace.

~~~powershell
$configDir = Join-Path $env:LOCALAPPDATA 'AIWaterGuardian'
New-Item -ItemType Directory -Force -Path $configDir | Out-Null
$env:AIWG_ENV_FILE = Join-Path $configDir '.env'
$env:AIWG_MIGRATION_ENV_FILE = Join-Path $configDir '.env.migration'
if (-not (Test-Path $env:AIWG_ENV_FILE)) {
    Copy-Item .env.example $env:AIWG_ENV_FILE
}
if (-not (Test-Path $env:AIWG_MIGRATION_ENV_FILE)) {
    Copy-Item database\migration.env.example $env:AIWG_MIGRATION_ENV_FILE
}
~~~

Restrict both files to your Windows user. Set `DATABASE_URL` to the low-privilege runtime connection and generate a unique `JWT_SECRET_KEY` with at least 32 random bytes. Set `MIGRATION_DATABASE_URL` only in the migration file. URL-encode connection credentials. Repeat the path assignments in new shells. Keep `ML_EXPERIMENTAL_ENABLED=false`.

### Start the application

Back up an existing development database before migrating. Check its revision first and stop if it is ahead of this checkout. On a new installation, run the interactive administrator bootstrap once if required.

~~~powershell
python -m alembic -c database/alembic.ini current
python -m alembic -c database/alembic.ini upgrade head
# Optional first administrator
python -m backend.app.cli bootstrap-admin
Remove-Item Env:AIWG_MIGRATION_ENV_FILE
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
~~~

Check [liveness](http://127.0.0.1:8000/health/live), [database readiness](http://127.0.0.1:8000/health/ready) and [Swagger](http://127.0.0.1:8000/api/v1/docs). In a second terminal run `npm --prefix frontend run dev` and open [localhost:5173](http://localhost:5173). Use [frontend/.env.example](frontend/.env.example) for API and WebSocket URL overrides. Every `VITE_*` value is public.

## Verification and documentation

For research tests, install the ML dependencies in the development environment. Live database checks require the isolated setup described in the [database guide](database/README.md).

~~~powershell
python -m pip install -r ml\requirements.txt
python -m pytest tests ml/tests -q
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend test -- --run
npm --prefix frontend run build
~~~

[Architecture](docs/ARCHITECTURE.md) · [API contract](docs/API_CONTRACT.md) · [Database schema](docs/DATABASE_SCHEMA.md) · [ML contract](docs/ML_CONTRACT.md) · [Design references](docs/design-references/) · [Project status](docs/PROJECT_STATUS.md) · [Development plan](docs/DEVELOPMENT_PLAN.md)
