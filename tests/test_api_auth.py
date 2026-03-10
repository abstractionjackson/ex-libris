"""Tests for auth routes: /auth/setup, /auth/login, /auth/me, and route protection."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from ex_libris.api.deps import get_session
from ex_libris.api.main import app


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
    """TestClient with DB overridden — NO auth override (tests real auth)."""

    def override_session():
        yield session

    app.dependency_overrides[get_session] = override_session
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


class TestSetupRequired:
    def test_returns_true_when_no_users(self, client: TestClient) -> None:
        resp = client.get("/auth/setup-required")
        assert resp.status_code == 200
        assert resp.json() == {"setup_required": True}

    def test_returns_false_after_setup(self, client: TestClient) -> None:
        client.post("/auth/setup", json={"username": "admin", "password": "secret123"})
        resp = client.get("/auth/setup-required")
        assert resp.json() == {"setup_required": False}


class TestSetup:
    def test_creates_user_and_returns_token(self, client: TestClient) -> None:
        resp = client.post("/auth/setup", json={"username": "admin", "password": "secret123"})
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_cannot_setup_twice(self, client: TestClient) -> None:
        client.post("/auth/setup", json={"username": "admin", "password": "secret123"})
        resp = client.post("/auth/setup", json={"username": "admin2", "password": "pw"})
        assert resp.status_code == 409

    def test_rejects_empty_password(self, client: TestClient) -> None:
        resp = client.post("/auth/setup", json={"username": "admin", "password": ""})
        assert resp.status_code == 422


class TestLogin:
    def test_returns_token_with_correct_credentials(self, client: TestClient) -> None:
        client.post("/auth/setup", json={"username": "admin", "password": "secret123"})
        resp = client.post("/auth/login", json={"username": "admin", "password": "secret123"})
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    def test_rejects_wrong_password(self, client: TestClient) -> None:
        client.post("/auth/setup", json={"username": "admin", "password": "secret123"})
        resp = client.post("/auth/login", json={"username": "admin", "password": "wrongpassword"})
        assert resp.status_code == 401

    def test_rejects_unknown_user(self, client: TestClient) -> None:
        resp = client.post("/auth/login", json={"username": "nobody", "password": "pw"})
        assert resp.status_code == 401


class TestProtectedRoutes:
    def test_books_requires_auth(self, client: TestClient) -> None:
        resp = client.get("/books")
        assert resp.status_code in (401, 403)  # HTTPBearer returns 403 when no credentials supplied

    def test_books_accessible_with_token(self, client: TestClient) -> None:
        setup = client.post("/auth/setup", json={"username": "admin", "password": "secret123"})
        token = setup.json()["access_token"]
        resp = client.get("/books", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200

    def test_invalid_token_rejected(self, client: TestClient) -> None:
        resp = client.get("/books", headers={"Authorization": "Bearer notavalidtoken"})
        assert resp.status_code == 401


class TestMe:
    def test_returns_current_user(self, client: TestClient) -> None:
        setup = client.post("/auth/setup", json={"username": "admin", "password": "secret123"})
        token = setup.json()["access_token"]
        resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json()["username"] == "admin"
