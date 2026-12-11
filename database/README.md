# Database module

SQL Server persistence owned by the database track: SQLAlchemy 2.x models, Alembic migrations, safe database creation, and schema/connection verification. Read `../docs/DATABASE_SCHEMA.md`, `../docs/API_CONTRACT.md`, and `../docs/ML_CONTRACT.md` before changes.

## Local setup

From the repository root, use the Python 3.12 virtual environment and install the declared toolchain:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r database/requirements.txt
```

Copy this directory's `.env.example` to the repository root `.env`, or set variables in the process environment. Windows integrated authentication is shown for local development. Keep SQL-auth passwords in a secure environment variable/secret store and URL-encode them in `DATABASE_URL`; never commit them. Use a separate least-privilege runtime identity. The current dev account was sysadmin during setup.

## First-time database creation and migration

`SQLSERVER_ADMIN_URL` must connect to `master`; `DATABASE_URL` must connect to the target DB. `database.create_database` verifies the target does not already exist and verifies server-level create permission before creating only `AIWaterGuardian`. If the name already exists, the script stops and asks for ownership to be checked. Then:

```powershell
python -m database.create_database
python -m alembic -c database/alembic.ini upgrade head
python -m database.verify_connection
python -m database.verify_schema
python -m alembic -c database/alembic.ini check
```

To verify migration rollback, create a unique database named `AIWaterGuardian_MigrationTest_<8-32 hex characters>`, point `DATABASE_URL` at it, then run `alembic upgrade head` followed by `alembic downgrade base`. The tested database in this workspace is documented in `../docs/PROJECT_STATUS.md` and was left with no application tables.

## Tests

`pytest -q tests/test_database_models.py` checks model relationships and SQL Server DDL compilation. The live CRUD smoke test is opt-in because it requires a migrated SQL Server database:

```powershell
$env:AIWG_RUN_DB_INTEGRATION = "1"
pytest -q tests/test_database_integration.py
```

The CRUD fixture transaction is rolled back; it adds no persistent sample measurements or user data.
