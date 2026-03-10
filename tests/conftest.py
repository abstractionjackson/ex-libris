"""Shared pytest fixtures for ex-libris tests."""

from collections.abc import Generator
from typing import Any

import pytest
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from ex_libris.api.deps import get_current_user, get_session
from ex_libris.api.main import app
from ex_libris.database import get_session as db_get_session
from ex_libris.models import User


def _fake_user() -> User:
    return User(id=1, username="testadmin", hashed_password="x")


def _make_session() -> Generator[Session, None, None]:
    """Return an in-memory SQLite session factory (for fixture use)."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="session")
def session_fixture() -> Generator[Session, None, None]:
    """Provide an in-memory SQLite session for each test."""
    yield from _make_session()


@pytest.fixture(autouse=False)
def override_auth() -> Generator[None, None, None]:
    """Override get_current_user to bypass JWT auth in tests."""
    app.dependency_overrides[get_current_user] = _fake_user
    yield
    app.dependency_overrides.pop(get_current_user, None)
