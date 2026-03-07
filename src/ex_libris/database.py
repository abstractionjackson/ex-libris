"""Database engine and session management."""

from sqlmodel import Session, SQLModel, create_engine

DATABASE_URL = "sqlite:///ex_libris.db"

engine = create_engine(DATABASE_URL, echo=False)


def init_db() -> None:
    """Create all database tables."""
    SQLModel.metadata.create_all(engine)


def get_session() -> Session:
    """Return a new database session (caller is responsible for closing)."""
    return Session(engine)
