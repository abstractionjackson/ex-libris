"""Tests for the authors API routes."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from ex_libris.api.deps import get_current_user, get_session
from ex_libris.api.main import app
from ex_libris.crud import add_book, get_or_create_author
from ex_libris.models import User


def _fake_user() -> User:
    return User(id=1, username="testadmin", hashed_password="x")


@pytest.fixture(name="session")
def session_fixture() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session) -> TestClient:
    def override_session():
        yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_current_user] = _fake_user
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


class TestListAuthors:
    def test_returns_empty_list(self, client: TestClient) -> None:
        resp = client.get("/authors")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_returns_all_authors(self, client: TestClient, session: Session) -> None:
        get_or_create_author(session, last_name="Herbert", first_name="Frank")
        resp = client.get("/authors")
        assert resp.status_code == 200
        assert len(resp.json()) == 1
        assert resp.json()[0]["last_name"] == "Herbert"


class TestCreateAuthor:
    def test_creates_author(self, client: TestClient) -> None:
        resp = client.post(
            "/authors",
            json={"last_name": "Herbert", "first_name": "Frank"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["last_name"] == "Herbert"
        assert data["first_name"] == "Frank"
        assert data["display_name"] == "Frank Herbert"

    def test_deduplicates_author(self, client: TestClient) -> None:
        r1 = client.post("/authors", json={"last_name": "Herbert", "first_name": "Frank"})
        r2 = client.post("/authors", json={"last_name": "Herbert", "first_name": "Frank"})
        assert r1.json()["id"] == r2.json()["id"]


class TestGetAuthor:
    def test_returns_author(self, client: TestClient, session: Session) -> None:
        author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
        resp = client.get(f"/authors/{author.id}")
        assert resp.status_code == 200
        assert resp.json()["last_name"] == "Herbert"

    def test_404_when_not_found(self, client: TestClient) -> None:
        resp = client.get("/authors/9999")
        assert resp.status_code == 404


class TestGetAuthorBooks:
    def test_returns_books(self, client: TestClient, session: Session) -> None:
        author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
        add_book(session, title="Dune", author_id=author.id)  # type: ignore[arg-type]
        resp = client.get(f"/authors/{author.id}/books")
        assert resp.status_code == 200
        assert len(resp.json()) == 1
        assert resp.json()[0]["title"] == "Dune"

    def test_404_when_author_not_found(self, client: TestClient) -> None:
        resp = client.get("/authors/9999/books")
        assert resp.status_code == 404
