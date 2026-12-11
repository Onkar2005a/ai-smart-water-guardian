"""Read-only SQL Server connectivity and privilege check."""
from sqlalchemy import text

from database.db import create_database_engine


def main() -> None:
    engine = create_database_engine()
    try:
        with engine.connect() as connection:
            row = connection.execute(text("""
                SELECT @@SERVERNAME AS server_name,
                       CONVERT(varchar(30), SERVERPROPERTY('ProductVersion')) AS product_version,
                       DB_NAME() AS database_name,
                       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CREATE TABLE') AS can_create_tables
            """)).mappings().one()
            print(dict(row))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
