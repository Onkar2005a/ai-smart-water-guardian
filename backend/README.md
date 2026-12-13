# FastAPI backend

The service is mounted at `/api/v1`; interactive Swagger UI is served at `/api/v1/docs`, OpenAPI JSON at `/api/v1/openapi.json`, and ReDoc at `/api/v1/redoc`. Run commands from the repository root so Python module paths resolve consistently. Store populated credentials in `%LOCALAPPDATA%\AIWaterGuardian`, outside this OneDrive-synced workspace.

## Setup

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
$localConfig = Join-Path $env:LOCALAPPDATA 'AIWaterGuardian'
New-Item -ItemType Directory -Force $localConfig | Out-Null
Copy-Item .env.example (Join-Path $localConfig '.env')
Copy-Item database\migration.env.example (Join-Path $localConfig '.env.migration')
$env:AIWG_ENV_FILE = Join-Path $localConfig '.env'
$env:AIWG_MIGRATION_ENV_FILE = Join-Path $localConfig '.env.migration'
$aclUser = "$($env:USERDOMAIN)\$($env:USERNAME):(OI)(CI)F"
icacls $localConfig /inheritance:r /grant:r $aclUser 'NT AUTHORITY\SYSTEM:(OI)(CI)F' 'BUILTIN\Administrators:(OI)(CI)F'
icacls (Join-Path $localConfig '.env') /inheritance:r /grant:r $aclUser 'NT AUTHORITY\SYSTEM:F' 'BUILTIN\Administrators:F'
icacls (Join-Path $localConfig '.env.migration') /inheritance:r /grant:r $aclUser 'NT AUTHORITY\SYSTEM:F' 'BUILTIN\Administrators:F'
```

Replace the runtime SQL URL and JWT key in the local `.env`; set the separate migration URL in `.env.migration`. Restrict these local files to the current Windows user with `icacls`; do not place populated files in the project or frontend environment. Alembic and one-time administrator bootstrap load only the configured migration file; the API settings load only `AIWG_ENV_FILE`. The API refuses wildcard CORS origins and pins JWT validation to HS256 with configured issuer/audience.

The local SQL Server setup is complete. From the repository root, with the protected environment paths set:

```powershell
python -m alembic -c database/alembic.ini upgrade head
python -m backend.app.cli bootstrap-admin
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The bootstrap command prompts for an administrator account and password. It uses the migration identity, stores only an Argon2id hash, refuses to create a second administrator, and never accepts credentials from command-line arguments. Public registration creates no global or site role.

## API and security behavior

- Browser sign-in returns a short-lived access JWT and sets HttpOnly access/refresh cookies plus a readable CSRF cookie. Refresh rotates a one-time JWT identifier and validates matching CSRF cookie/header values. Logout and password change revoke server-side sessions; every bearer request checks that its session remains active.
- Authentication attempts are limited to five per minute per IP; device ingestion/heartbeat/acknowledgements are limited to 120 per minute per IP. Limits run before route dependencies in an in-process sliding window; use a shared store before multi-worker deployment.
- Authenticated users only see sites granted by `site_memberships`; global `admin` is an explicit bootstrap-only role. Domestic self-service provisioning grants `owner` only for the new site. Industrial provisioning requests require administrator approval before creating the site and scoped owner membership. Site owners may manage only operator/viewer membership on their site. Inaccessible site IDs return a non-enumerating 404.
- Site operators can record telemetry-related configuration and operational history; viewers are read-only. Device registration returns a random device key once and stores only its Argon2id hash. Device ingestion derives site scope from that registered device and rejects unconfigured sensors or non-canonical units.
- Sensor values use pH=`pH`, TDS=`mg/L`, turbidity=`NTU`, temperature=`degC`, and water level=`m`. Missing configured sensors are persisted with NULL values and `missing` status. Hardware and simulated provenance are kept distinct.
- WebSockets authenticate from the HttpOnly access cookie, authorize the site before accept, revalidate session/scope during a connection, and close on revocation. Events are process-local fan-out without replay; reconnecting clients must refetch REST state.
- Prediction endpoints return `model_unavailable` until a validated artifact is registered. Prediction output validation and persistence are defined as interfaces; there is no trained model or fabricated score.
- The command interface records acknowledgements for already-sent commands only. This milestone provides no command-creation or actuator dispatch route.

## Verification

```powershell
python -m pytest tests\test_backend_security.py tests\test_database_models.py -q
python -m pytest tests -q
```

The live SQL Server CRUD test requires `AIWG_RUN_DB_INTEGRATION=1` and `DATABASE_URL`; it passed using the non-sysadmin runtime principal. Migration upgrade/downgrade verification used only `MIGRATION_DATABASE_URL` and the existing isolated, project-owned test database. On 2026-12-13, the full suite completed with 28 passed, including live SQL Server integration. `alembic check` reported no pending operations. The API returned 200 for Swagger, OpenAPI, liveness, and database readiness at revision `c6043e1b497f`.

The local desktop UI is served at `http://localhost:5173`; FastAPI listens on `http://127.0.0.1:8000`. Use `localhost` for the browser origin because `CORS_ORIGINS` is an explicit allowlist. The runtime service uses the protected `AIWG_ENV_FILE`; Alembic and bootstrap use `AIWG_MIGRATION_ENV_FILE`.

Compatible dependency ranges are in `requirements.txt`; `requirements.lock.txt` records the resolved Python 3.12 set.

## Milestone 7 ML integration

Read `docs/ML_INTEGRATION.md` and `docs/PARAMETER_ASSESSMENT.md`. Registry and reference profiles live in backend/config and are reviewed application configuration, not user-editable policy. `ML_EXPERIMENTAL_ENABLED=false` is the default; changing this flag never licenses or activates CWC artifacts. Registry status, reuse evidence, baseline performance, model compatibility and exact site/batch/feature-digest authorization are independent gates. Experimental persistence is disabled. No catalog request loads Joblib. Optional inference runtime packages are pinned in requirements-ml.txt; the existing shared environment already has them. Do not install Jupyter into a backend-only runtime.

New authenticated routes expose site models, gated inference and batch assessments; existing site prediction history/status remain compatible. CWC remains inactive. No database migration is needed. Server-managed validated SQL registration remains a prerequisite for any future persisted inference; runtime cannot promote a model.

## Milestone 8 treatment decisions

Read `docs/TREATMENT_SAFETY_POLICY.md` and `docs/TREATMENT_CAPABILITIES.md`. Treatment routes are in app/api/treatment.py; the pure rules and state graph are in app/services/treatment_engine.py, with transactional persistence in treatment_sessions.py. Database revision f8014a7d2001 is required. Object grants and backup/migration procedure are documented in SQLSERVER_SECURITY_SETUP.md.

No route sends physical commands. Observation review requires a matching globally admin-reviewed site profile and non-simulated sample. Domestic teaching limits/level exist only inside isolated simulation; industrial simulation requires its own reviewed profile. Profiles are immutable; session policy snapshots are frozen. The lifespan worker reconciles session expiry every five seconds, and actions also check expiry. It is a software workflow safeguard, never a replacement for local hardware safety.

For local review: frontend http://localhost:5173 and FastAPI http://127.0.0.1:8000 with existing protected runtime config. Saved screenshots are in Git-ignored docs/reviews/milestone8. No demo account or synthetic water readings are seeded.
