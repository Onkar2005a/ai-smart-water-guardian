"""Create only the dedicated project database after validating SQL Server access."""
from __future__ import annotations

import os
import re

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

ALLOWED_DATABASE = re.compile(r"^AIWaterGuardian(?:_MigrationTest_[0-9A-Fa-f]{8,32})?$")


def create_project_database(database_name: str | None = None) -> None:
    name = database_name or os.getenv("DATABASE_NAME", "AIWaterGuardian")
    if not ALLOWED_DATABASE.fullmatch(name):
        raise ValueError("Only AIWaterGuardian or a uniquely named AIWaterGuardian_MigrationTest_<hex> database is permitted")
    admin_url = os.environ.get("SQLSERVER_ADMIN_URL")
    if not admin_url:
        raise RuntimeError("SQLSERVER_ADMIN_URL must point to master; no database was created")

    engine = create_engine(admin_url, pool_pre_ping=True, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            info = connection.execute(text("""
                SELECT @@SERVERNAME AS server_name,
                       CONVERT(varchar(30), SERVERPROPERTY('ProductVersion')) AS product_version,
                       DB_ID(:name) AS existing_database_id,
                       IS_SRVROLEMEMBER('sysadmin') AS is_sysadmin,
                       IS_SRVROLEMEMBER('dbcreator') AS is_dbcreator,
                       HAS_PERMS_BY_NAME(NULL, 'SERVER', 'CREATE ANY DATABASE') AS can_create_database
            """), {"name": name}).mappings().one()
            print(f"SQL Server {info['server_name']} version {info['product_version']}")
            if info["existing_database_id"] is not None:
                raise RuntimeError(f"{name} already exists; verify ownership before using it. No changes made.")
            if not any(info[key] == 1 for key in ("is_sysadmin", "is_dbcreator", "can_create_database")):
                raise PermissionError(f"Connected to SQL Server but the account cannot create {name}; request CREATE ANY DATABASE or dbcreator. No changes made.")
            # Identifier is selected from a strict allowlist above; only this new DB is touched.
            connection.exec_driver_sql(f"CREATE DATABASE [{name}]")
            print(f"Created dedicated database [{name}]")
    finally:
        engine.dispose()


if __name__ == "__main__":
    create_project_database()
