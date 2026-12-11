# Local SQL Server access setup — approval required

## Observed blocker

The target is the default local instance `MSSQLSERVER` and dedicated database `AIWaterGuardian`. It is currently in Windows-integrated-only mode (`SERVERPROPERTY('IsIntegratedSecurityOnly') = 1`) and TCP/IP is disabled. The normal backend process identity was observed as `onkar\\onkar`; Driver 18 connection using Windows integrated authentication failed with:

```text
[08001] [Microsoft][ODBC Driver 18 for SQL Server]Named Pipes Provider: Could not open a connection to SQL Server [5].
Login timeout expired.
```

The current Windows account reports `sysadmin=1` only in the prior elevated setup context. It must not be used by the API. No SQL Server configuration or login changes have been applied in Milestone 2.

## Required approval and operator steps

These are local system-wide changes and require explicit approval before execution:

1. Confirm port `1433` is unused. If another process is listening, select an unused local port and use that same port in the connection URLs below.
2. Open **SQL Server Configuration Manager** → **SQL Server Network Configuration** → **Protocols for MSSQLSERVER**. Enable **TCP/IP**. In TCP/IP properties, under **IPAll**, clear **TCP Dynamic Ports** and set **TCP Port** to the approved unused port (normally `1433`). Do not change `SQLEXPRESS` or `MSSQLSERVER01`.
3. In SSMS, connect to the default instance using the authorized setup administrator. Open server **Properties → Security** and select **SQL Server and Windows Authentication mode** (Mixed Mode). Apply the change.
4. Restart only the `SQL Server (MSSQLSERVER)` service. Do not restart or reconfigure the other instances.
5. Run the following SQL once as a SQL Server administrator. Replace the two password placeholders with separately generated, different base64url secrets. Do not save the completed script in Git or put these values in chat.
6. Apply the new Alembic head using `MIGRATION_DATABASE_URL`, then run the follow-up runtime grant for `auth_sessions` below.
7. Store the runtime URL only in the ignored repository-root `.env`. Store the migration URL separately in ignored `.env.migration` (copied from `database/migration.env.example`) or inject it only into Alembic/bootstrap from a secret manager. The API does not load `.env.migration`. Use a base64url password alphabet so the SQL literal needs no escaping; URL-encode it when building the connection URL.

## SQL principal and database-role script

Run only after the user approves the instance changes. The script stops if either login already exists; it does not overwrite an existing login or modify any other database.

```sql
USE [master];
GO
IF SERVERPROPERTY('IsIntegratedSecurityOnly') <> 0
    THROW 51000, 'Mixed Mode is not enabled; stop without creating logins.', 1;
IF DB_ID(N'AIWaterGuardian') IS NULL
    THROW 51001, 'AIWaterGuardian does not exist; stop without creating users.', 1;
IF SUSER_ID(N'AIWG_RuntimeLogin') IS NOT NULL OR SUSER_ID(N'AIWG_MigrationLogin') IS NOT NULL
    THROW 51002, 'An AIWG login already exists; review it manually before proceeding.', 1;
IF EXISTS (SELECT 1 FROM AIWaterGuardian.sys.database_principals WHERE name IN
           (N'AIWG_RuntimeUser', N'AIWG_MigrationUser', N'AIWG_RuntimeRole'))
    THROW 51003, 'An AIWG database principal already exists; review it manually before proceeding.', 1;

CREATE LOGIN [AIWG_RuntimeLogin]
    WITH PASSWORD = N'REPLACE_WITH_RANDOM_RUNTIME_PASSWORD', CHECK_POLICY = ON, CHECK_EXPIRATION = ON;
CREATE LOGIN [AIWG_MigrationLogin]
    WITH PASSWORD = N'REPLACE_WITH_DIFFERENT_RANDOM_MIGRATION_PASSWORD', CHECK_POLICY = ON, CHECK_EXPIRATION = ON;
GO

USE [AIWaterGuardian];
GO
CREATE USER [AIWG_RuntimeUser] FOR LOGIN [AIWG_RuntimeLogin];
CREATE USER [AIWG_MigrationUser] FOR LOGIN [AIWG_MigrationLogin];
CREATE ROLE [AIWG_RuntimeRole];
ALTER ROLE [AIWG_RuntimeRole] ADD MEMBER [AIWG_RuntimeUser];
ALTER ROLE [db_ddladmin] ADD MEMBER [AIWG_MigrationUser];

-- Runtime can read project schema objects; all tenant-owned API queries still apply a site predicate.
GRANT SELECT ON SCHEMA::dbo TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.users TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.audit_logs TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.sites TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.site_memberships TO [AIWG_RuntimeRole];
GRANT DELETE ON OBJECT::dbo.site_memberships TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.devices TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.device_sensors TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.reading_batches TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.water_readings TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.sensor_calibrations TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.alerts TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.notifications TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.purification_cycles TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.filter_assemblies TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.filter_maintenance TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.device_command_acknowledgements TO [AIWG_RuntimeRole];
GRANT INSERT ON OBJECT::dbo.user_preferences TO [AIWG_RuntimeRole];
GRANT UPDATE ON OBJECT::dbo.users TO [AIWG_RuntimeRole];
GRANT UPDATE ON OBJECT::dbo.sites TO [AIWG_RuntimeRole];
GRANT UPDATE ON OBJECT::dbo.devices TO [AIWG_RuntimeRole];
GRANT UPDATE ON OBJECT::dbo.alerts TO [AIWG_RuntimeRole];
GRANT UPDATE ON OBJECT::dbo.filter_assemblies TO [AIWG_RuntimeRole];
GRANT UPDATE ON OBJECT::dbo.device_commands TO [AIWG_RuntimeRole];
GRANT UPDATE ON OBJECT::dbo.notifications TO [AIWG_RuntimeRole];
GRANT UPDATE ON OBJECT::dbo.user_preferences TO [AIWG_RuntimeRole];

-- Alembic requires migration DDL plus DML to maintain its version and seed tables.
GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA::dbo TO [AIWG_MigrationUser];
GO
```

The setup SQL above is applied before the new `auth_sessions` table exists. After Alembic has upgraded the schema, grant the runtime role access to that table:

```sql
USE [AIWaterGuardian];
GRANT INSERT, UPDATE ON OBJECT::dbo.auth_sessions TO [AIWG_RuntimeRole];
```

The migration user belongs to SQL Server's database-scoped `db_ddladmin` role only; it is not `db_owner` or `sysadmin`. The runtime user has no DDL permission and no delete permission on readings or audit history. Review and adjust object grants in the same PR if a future backend operation changes.

## Connection URLs

After configuring an unused port and creating the principals, set these locally (URL-encode each password):

```text
DATABASE_URL=mssql+pyodbc://AIWG_RuntimeLogin:<encoded-runtime-password>@localhost:1433/AIWaterGuardian?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes&TrustServerCertificate=yes
MIGRATION_DATABASE_URL=mssql+pyodbc://AIWG_MigrationLogin:<encoded-migration-password>@localhost:1433/AIWaterGuardian?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes&TrustServerCertificate=yes
```

`TrustServerCertificate=yes` is only for local development with an untrusted local certificate. Use a verifiable SQL Server certificate and `TrustServerCertificate=no` outside that setup. Do not add a fallback to SQLite or PostgreSQL.

## Verify before use

Run the backend and migration verification from a normal, non-elevated terminal under the intended process identity:

```powershell
python -m database.verify_connection
python -m alembic -c database/alembic.ini current
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

To verify permissions, connect as `AIWG_RuntimeLogin`, confirm `SELECT 1` succeeds, then confirm an attempted DDL statement and deletion from `water_readings` are denied. Apply migrations only via `MIGRATION_DATABASE_URL`. Create an isolated `AIWaterGuardian_MigrationTest_<random>` database only after separately confirming that test database is safe and project-owned.
