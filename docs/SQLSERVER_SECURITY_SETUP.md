# Local SQL Server access — verified configuration

## Resolution completed on 2026-12-12

The dedicated development database AIWaterGuardian was confirmed hosted on the default MSSQLSERVER instance and ONLINE. Before configuration, non-elevated Windows-integrated Driver 18 access failed with [08001] Named Pipes Provider: Could not open a connection to SQL Server [5] and a login timeout. The existing Windows SQL sysadmin mapping cannot serve as the API identity, so the approved localhost-only TCP and SQL-authentication configuration was applied.

- Port 1433 was free before the service restart. The dependency check found no QueueMate service, process, installed application entry, or SQL session. Only MSSQLSERVER was restarted; SQLEXPRESS and MSSQLSERVER01 were not changed.
- Instance inventory found MSSQLSERVER, SQLEXPRESS, and MSSQLSERVER01; all three services were running at inspection, and SQL Browser was stopped.
- MSSQLSERVER is in Mixed Mode. TCP/IP has ListenOnAllIPs=0; only 127.0.0.1:1433 listens. The previous IPAll value and non-loopback IP entries were preserved. Named Pipes and SQL Browser were not enabled; no firewall rule was added.
- Existing databases and logins were preserved. The application does not use a sysadmin or db_owner principal.
- The runtime and migration environment files live at %LOCALAPPDATA%\AIWaterGuardian\.env and %LOCALAPPDATA%\AIWaterGuardian\.env.migration. ACLs are restricted to the current user, SYSTEM, and local Administrators. Their contents are not stored in this repository.

A copy-only backup with checksums was created immediately before the Alembic migration and passed RESTORE VERIFYONLY WITH CHECKSUM:

```text
C:\Program Files\Microsoft SQL Server\MSSQL17.MSSQLSERVER\MSSQL\Backup\AIWaterGuardian_pre_Milestone2_migration_20261212T044651Z_aca175dc.bak
```

The main database is at Alembic revision `c6043e1b497f`. Complete catalog verification reported 29 user tables (28 application tables plus `alembic_version`), 48 foreign keys, 26 check constraints, 69 indexes, and global/site role seeds including admin, owner, operator, and viewer.

Before the Milestone 4 Alembic migration, a checksummed copy-only backup was created and verified with `RESTORE VERIFYONLY WITH CHECKSUM`:

```text
C:\Program Files\Microsoft SQL Server\MSSQL17.MSSQLSERVER\MSSQL\Backup\AIWaterGuardian_pre_Milestone4_20261212T193635Z_5b961e6f.bak
```

## Database identities and permissions

- AIWG_RuntimeLogin maps to AIWG_RuntimeUser and AIWG_RuntimeRole. It has no DDL permission and is not sysadmin, db_owner, or db_ddladmin. It can read API data tables; insert and update only where needed; insert audit events but cannot read the audit log; and cannot delete water readings or auth sessions. It has SELECT/INSERT/UPDATE on `dbo.auth_sessions` and SELECT/INSERT/UPDATE on the site-provisioning request data needed by the API, with no DELETE or ALTER. It has no access to training tables. Site authorization is enforced by backend SQL predicates.
- AIWG_MigrationLogin maps to AIWG_MigrationUser and AIWG_MigrationRole. It has CREATE TABLE and ALTER on schema dbo, plus DML on Alembic's version row and role/bootstrap tables. It has SELECT on dbo.devices for migration check-constraint validation and REFERENCES on dbo.users and dbo.sites for foreign keys. It is not sysadmin or db_owner.
- Runtime and migration passwords are independently generated and stored only in the protected local environment files. The API loads DATABASE_URL from AIWG_ENV_FILE; Alembic and the one-time admin bootstrap require MIGRATION_DATABASE_URL from AIWG_MIGRATION_ENV_FILE.

The user and role grants on AIWaterGuardian were created without changing any unrelated database or existing login. The reference URL formats are:

```text
DATABASE_URL=mssql+pyodbc://AIWG_RuntimeLogin:<encoded-runtime-password>@127.0.0.1:1433/AIWaterGuardian?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes&TrustServerCertificate=yes
MIGRATION_DATABASE_URL=mssql+pyodbc://AIWG_MigrationLogin:<encoded-migration-password>@127.0.0.1:1433/AIWaterGuardian?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes&TrustServerCertificate=yes
```

TrustServerCertificate=yes is for this local development instance only. Use a verifiable SQL Server certificate and TrustServerCertificate=no outside local development. Never add a SQLite or PostgreSQL fallback.

## Verification record

From a normal, non-elevated backend process, SQL Server connected as AIWG_RuntimeLogin. SQL privilege checks returned sysadmin=0, db_owner=0, db_ddladmin=0, and CREATE TABLE=0. Permission checks confirmed SELECT on water_readings and INSERT on audit_logs, with no DELETE on water_readings and no SELECT on audit_logs. Auth-session SELECT/INSERT/UPDATE are granted; DELETE is not granted.

The project-owned migration-test database AIWaterGuardian_MigrationTest_3A36B45FCD0B was confirmed ONLINE and empty before use. A test-only role scoped to that database was created. Alembic upgrade to head and downgrade to base both passed; it now contains only an empty alembic_version table. It was not dropped.

```powershell
$env:AIWG_ENV_FILE = Join-Path $env:LOCALAPPDATA 'AIWaterGuardian\.env'
$env:AIWG_MIGRATION_ENV_FILE = Join-Path $env:LOCALAPPDATA 'AIWaterGuardian\.env.migration'
python -m database.verify_connection
python -m alembic -c database/alembic.ini current
python -m pytest tests -q
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The live suite was run with `AIWG_RUN_DB_INTEGRATION=1` and completed with 28 passed, including SQL Server CRUD and site-provisioning integration; two Starlette deprecation warnings are non-failing. `alembic check` reported no pending operations. FastAPI returned 200 for `/health/live`, `/health/ready` (revision `c6043e1b497f`), `/api/v1/docs`, and `/api/v1/openapi.json`. The browser flow verified registration, login, domestic site provisioning, site-scoped ownership, profile update, password change, logout, and returning-user login against the actual database. The disposable review account, empty site, and sessions were removed afterward by the existing Windows maintenance identity. Runtime grants were not broadened.

The runtime-only `database.verify_schema` command cannot read the three training-provenance tables because those grants are intentionally absent. Complete table/constraint/index verification was run through the authorized maintenance identity. Runtime readiness remains verified by `SELECT 1` and the Alembic revision.

## Milestone 8 scoped migration (2026-12-14)

AIWaterGuardian was backed up before changing schema: `C:\Program Files\Microsoft SQL Server\MSSQL17.MSSQLSERVER\MSSQL\Backup\AIWaterGuardian_pre_M8_20261213T184656Z.bak`. COPY_ONLY and CHECKSUM were used; RESTORE VERIFYONLY WITH CHECKSUM passed. The UTC filename corresponds to the Asia/Calcutta review date above.

Alembic revision f8014a7d2001 adds treatment_profiles, treatment_sessions and treatment_transitions. An initial REFERENCES denial on the new profile table caused a transactional rollback. The Windows maintenance identity temporarily granted REFERENCES on dbo only inside the dedicated database to the migration role; the existing separate migration login executed Alembic. That schema grant was revoked in finally, and REFERENCES on the new individual objects was granted for future scoped migrations. Runtime received SELECT/INSERT on profiles/transitions and SELECT/INSERT/UPDATE on sessions only; no new DELETE, DDL, schema or server privileges.

The existing project-owned empty migration-test database passed full upgrade to head and downgrade to base using its mapped AIWG_MigrationTestUser; a temporary REFERENCES grant only in that test schema was revoked afterward. No other databases, logins, listeners, services or applications were modified. Main Alembic check found no drift; catalog contains 32 user tables and 56 foreign keys. The normal API still connects using the runtime identity. Browser-review cleanup used maintenance separately and did not widen runtime DELETE access.
