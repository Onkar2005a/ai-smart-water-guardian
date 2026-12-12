# AI Smart Water Guardian

**Self-Adaptive Water Purification & Quality Prediction System** — a final-year engineering project for domestic and industrial water-quality monitoring.

## Project map

- `frontend/` — React, TypeScript, Vite dashboard, client state/query and live status.
- `backend/` — FastAPI, Pydantic, SQLAlchemy, JWT/Argon2, site authorization, REST/WebSockets and inference boundary.
- `database/` — SQL Server models, Alembic migrations and database verification tools.
- `ml/` — sourced dataset documentation, reproducible model training/evaluation and artifact contracts.
- `hardware/` — ESP32 integration, telemetry and future actuator safety contracts.
- `tests/` — API/security and database schema/integration verification.
- `docs/` — cross-module architecture, contracts, milestone plan, and SQL Server setup instructions.

Read [`docs/DEVELOPMENT_PLAN.md`](docs/DEVELOPMENT_PLAN.md) and [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md) before contributing. Each milestone is reviewed and explicitly approved before the next begins.

## Current state

Milestones 0–3 are approved. Milestone 4 implements the complete API-backed monitoring dashboard and frontend workflows; final responsive review and regression tests passed, and the milestone is awaiting user approval. Domestic self-service provisioning creates one site-scoped owner membership. Industrial sites require administrator approval. The approved visual references are in [`docs/design-references/`](docs/design-references/). See [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md) and [`docs/SQLSERVER_SECURITY_SETUP.md`](docs/SQLSERVER_SECURITY_SETUP.md) for verified state.

ML training, deployment, and physical actuator control remain out of scope. The prediction API explicitly returns model unavailable until a validated project model is registered; no sensor examples or safety claims are fabricated.

## Local setup

- Python 3.12 with root `.venv`; compatible dependencies are in `database/requirements.txt` and `backend/requirements.txt`, with resolver lock files.
- SQL Server, ODBC Driver 18, and separately scoped runtime/migration identities are required for live API/database use. Configuration and setup are documented in [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) and [`docs/SQLSERVER_SECURITY_SETUP.md`](docs/SQLSERVER_SECURITY_SETUP.md).
- Keep populated environment files outside the OneDrive-synced workspace: copy `.env.example` to `%LOCALAPPDATA%\AIWaterGuardian\.env` and `database/migration.env.example` to `%LOCALAPPDATA%\AIWaterGuardian\.env.migration`. Set `AIWG_ENV_FILE` and `AIWG_MIGRATION_ENV_FILE` to those paths in the shell that runs the backend or Alembic. The API does not load the migration identity. Never commit or sync populated secrets.

With the protected runtime/migration environment variables configured:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m alembic -c database/alembic.ini upgrade head
python -m backend.app.cli bootstrap-admin
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Swagger UI is at `http://127.0.0.1:8000/api/v1/docs`; liveness and database readiness are `/health/live` and `/health/ready`. Read [`backend/README.md`](backend/README.md) for API/security behavior and verification commands.

For the frontend, see [`frontend/README.md`](frontend/README.md); the Vite development server uses `http://localhost:5173` and the API base is `http://localhost:8000/api/v1`.
