# SQL Server database module

This module owns the SQL Server schema, SQLAlchemy 2.x models, Alembic revisions and safe verification helpers. Runtime and migration database principals are separate. Store populated runtime/migration environment files in `%LOCALAPPDATA%\AIWaterGuardian`, outside the OneDrive-synced repo. Set `AIWG_MIGRATION_ENV_FILE` to the migration file; Alembic refuses to run unless it obtains `MIGRATION_DATABASE_URL`. The API loads only the path in `AIWG_ENV_FILE`.

From the repository root with `.venv` active:

```powershell
python -m alembic -c database/alembic.ini upgrade head
python -m database.verify_connection
python -m database.verify_schema
python -m alembic -c database/alembic.ini check
```

`database/create_database.py` is limited to the dedicated `AIWaterGuardian` and explicit project-owned migration-test names. It stops if the requested database already exists. Do not point it at unrelated databases. Live CRUD is exercised by `tests/test_database_integration.py` with `AIWG_RUN_DB_INTEGRATION=1`; run using the non-sysadmin runtime principal. Exercise Alembic upgrade/downgrade only against a unique isolated project migration-test database.

The non-elevated FastAPI process connects to the default SQL Server instance using the least-privilege `AIWG_RuntimeLogin`; Alembic uses the separate `AIWG_MigrationLogin`. The listener is restricted to `127.0.0.1:1433`. Do not switch the project to another database. See [`../docs/SQLSERVER_SECURITY_SETUP.md`](../docs/SQLSERVER_SECURITY_SETUP.md) for the verified instance scope, backup, and permissions.
