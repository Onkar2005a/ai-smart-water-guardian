"""SQLAlchemy engine and session helpers."""
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from database.settings import get_settings


def create_database_engine(*, echo: bool = False) -> Engine:
    settings = get_settings()
    return create_engine(settings.database_url.get_secret_value(), echo=echo, pool_pre_ping=True, pool_recycle=1800)


def create_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    engine = engine or create_database_engine()
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope() -> Iterator[Session]:
    factory = create_session_factory()
    with factory() as session:
        yield session
