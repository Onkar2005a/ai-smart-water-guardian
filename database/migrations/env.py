from __future__ import annotations

from logging.config import fileConfig
import os
from dotenv import load_dotenv

from alembic import context
from sqlalchemy import engine_from_config, pool

from database.models import Base

config = context.config
load_dotenv(os.environ.get("AIWG_MIGRATION_ENV_FILE", ".env.migration"), override=False)
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def migration_database_url() -> str:
    # Migrations must never silently run using the lower-privilege application URL.
    url = os.environ.get("MIGRATION_DATABASE_URL")
    if not url:
        raise RuntimeError("MIGRATION_DATABASE_URL is required; migrations must use the separate migration identity")
    return url


def run_migrations_offline() -> None:
    context.configure(
        url=migration_database_url(), target_metadata=target_metadata, literal_binds=True,
        dialect_opts={"paramstyle": "named"}, compare_type=True, render_as_batch=False,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section) or {}
    section["sqlalchemy.url"] = migration_database_url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool, pool_pre_ping=True)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
