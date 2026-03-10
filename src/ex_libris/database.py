"""Database engine and session management."""

import os

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

# Override with DATABASE_URL env var in production (e.g. sqlite:////data/ex_libris.db)
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///ex_libris.db")

engine = create_engine(DATABASE_URL, echo=False)


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection: object, _connection_record: object) -> None:
    """Enable SQLite foreign-key enforcement on every new connection."""
    cursor = dbapi_connection.cursor()  # type: ignore[union-attr]
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def init_db() -> None:
    """Create all database tables."""
    SQLModel.metadata.create_all(engine)


def get_session() -> Session:
    """Return a new database session (caller is responsible for closing)."""
    return Session(engine)
