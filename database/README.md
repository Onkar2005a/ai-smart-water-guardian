# SQL Server database module

This module owns the SQL Server schema, SQLAlchemy 2.x models, Alembic revisions and safe verification helpers. Runtime and migration database principals are separate. Alembic refuses to run unless `MIGRATION_DATABASE_URL` is set (from process environment or ignored root `.env.migration`); the API loads only root `.env` and uses `DATABASE_URL`.

From the repository root with `.venv` active:

```powershell
python -m alembic -c database/alembic.ini upgrade head
python -m database.verify_connection
python -m database.verify_schema
python -m alembic -c database/alembic.ini check
```

`database/create_database.py` is limited to the dedicated `AIWaterGuardian` and explicit project-owned migration-test names. It stops if the requested database already exists. Do not point it at unrelated databases. Live CRUD is exercised by `tests/test_database_integration.py` with `AIWG_RUN_DB_INTEGRATION=1`; run using the non-sysadmin runtime principal. Exercise Alembic upgrade/downgrade only against a unique isolated project migration-test database.

The current machine's non-elevated process cannot connect to the default SQL Server instance. Do not switch the project to another database. See [`../docs/SQLSERVER_SECURITY_SETUP.md`](../docs/SQLSERVER_SECURITY_SETUP.md) for the exact system configuration and least-privilege steps; those changes await approval.
