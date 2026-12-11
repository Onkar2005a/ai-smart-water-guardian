# FastAPI backend

The service is mounted at `/api/v1`; interactive Swagger UI is served at `/api/v1/docs`, OpenAPI JSON at `/api/v1/openapi.json`, and ReDoc at `/api/v1/redoc`. Run commands from the repository root so the common `.env` and Python module paths resolve consistently.

## Setup

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
Copy-Item database\migration.env.example .env.migration
```

Replace the runtime SQL URL and JWT key in the ignored local `.env`. Copy `database/migration.env.example` to the ignored root `.env.migration` and set its distinct migration URL. Alembic and one-time administrator bootstrap load that file; the API settings do not. The API refuses wildcard CORS origins and pins JWT validation to HS256 with configured issuer/audience.

Once the SQL Server steps in `docs/SQLSERVER_SECURITY_SETUP.md` are authorized and complete:

```powershell
python -m alembic -c database/alembic.ini upgrade head
python -m backend.app.cli bootstrap-admin
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The bootstrap command prompts for an administrator account and password. It uses the migration identity, stores only an Argon2id hash, refuses to create a second administrator, and never accepts credentials from command-line arguments. Public registration creates no global or site role.

## API and security behavior

- Browser sign-in returns a short-lived access JWT and sets HttpOnly access/refresh cookies plus a readable CSRF cookie. Refresh rotates a one-time JWT identifier and validates matching CSRF cookie/header values. Logout and password change revoke server-side sessions; every bearer request checks that its session remains active.
- Authentication attempts are limited to five per minute per IP; device ingestion/heartbeat/acknowledgements are limited to 120 per minute per IP. Limits run before route dependencies in an in-process sliding window; use a shared store before multi-worker deployment.
- Authenticated users only see sites granted by `site_memberships`; global `admin` is an explicit bootstrap-only role. Site endpoints include the site predicate in SQL. Inaccessible site IDs return a non-enumerating 404.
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

The live SQL Server CRUD test requires `AIWG_RUN_DB_INTEGRATION=1` and `DATABASE_URL`. It must be run using the non-sysadmin runtime principal after SQL Server connectivity is configured. Migration upgrade/downgrade verification uses only `MIGRATION_DATABASE_URL` and a separately isolated, project-owned test database.

Compatible dependency ranges are in `requirements.txt`; `requirements.lock.txt` records the resolved Python 3.12 set.
