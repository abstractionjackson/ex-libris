"""Tests for the books API routes."""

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
    """In-memory DB session for each test."""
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
    """TestClient with DB session and auth overridden."""

    def override_session():
        yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_current_user] = _fake_user
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _seed_dune(session: Session):
    author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    return add_book(
        session,
        title="Dune",
        author_id=author.id,  # type: ignore[arg-type]
        isbn="9780441013593",
        open_library_url="https://openlibrary.org/works/OL102749W",
        published_year=1965,
        page_count=412,
    )


class TestListBooks:
    def test_returns_empty_list(self, client: TestClient) -> None:
        resp = client.get("/books")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_returns_all_books(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        resp = client.get("/books")
        assert resp.status_code == 200
        assert len(resp.json()) == 1
        assert resp.json()[0]["title"] == "Dune"

    def test_filter_by_title(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        resp = client.get("/books", params={"title": "Dune"})
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_filter_by_author(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        resp = client.get("/books", params={"author": "Herbert"})
        assert resp.status_code == 200
        assert len(resp.json()) == 1


class TestCreateBook:
    def test_creates_book(self, client: TestClient) -> None:
        payload = {"title": "Dune", "author_name": "Frank Herbert", "isbn": "9780441013593"}
        resp = client.post("/books", json=payload)
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Dune"
        assert data["author"]["last_name"] == "Herbert"
        assert data["author"]["first_name"] == "Frank"
        assert data["isbn"] == "9780441013593"

    def test_creates_author_record(self, client: TestClient) -> None:
        client.post("/books", json={"title": "Dune", "author_name": "Frank Herbert"})
        resp = client.get("/authors")
        assert resp.status_code == 200
        assert any(a["last_name"] == "Herbert" for a in resp.json())

    def test_reuses_existing_author(self, client: TestClient) -> None:
        client.post("/books", json={"title": "Dune", "author_name": "Frank Herbert"})
        client.post("/books", json={"title": "Dune Messiah", "author_name": "Frank Herbert"})
        resp = client.get("/authors")
        assert len(resp.json()) == 1

    def test_stores_ol_metadata(self, client: TestClient) -> None:
        payload = {
            "title": "Dune",
            "author_name": "Frank Herbert",
            "open_library_url": "https://openlibrary.org/works/OL102749W",
            "published_year": 1965,
            "page_count": 412,
        }
        resp = client.post("/books", json=payload)
        data = resp.json()
        assert data["open_library_url"] == "https://openlibrary.org/works/OL102749W"
        assert data["published_year"] == 1965
        assert data["page_count"] == 412


class TestGetBook:
    def test_returns_book(self, client: TestClient, session: Session) -> None:
        book = _seed_dune(session)
        resp = client.get(f"/books/{book.id}")
        assert resp.status_code == 200
        assert resp.json()["title"] == "Dune"

    def test_404_when_not_found(self, client: TestClient) -> None:
        resp = client.get("/books/9999")
        assert resp.status_code == 404


class TestSearchBooks:
    def test_search_by_title_exact(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        resp = client.get("/books/search", params={"q": "Dune"})
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_search_by_author_exact(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        resp = client.get("/books/search", params={"q": "Herbert"})
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_search_by_title_fuzzy_typo(self, client: TestClient, session: Session) -> None:
        """A one-character typo in the title should still return the book."""
        _seed_dune(session)
        resp = client.get("/books/search", params={"q": "Duen", "min_score": 60})
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_search_by_author_fuzzy_typo(self, client: TestClient, session: Session) -> None:
        """A typo in the author name should still return the book."""
        _seed_dune(session)
        resp = client.get("/books/search", params={"q": "Herbart", "min_score": 60})
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_results_ranked_by_score(self, client: TestClient, session: Session) -> None:
        """The closer match should appear first."""
        _seed_dune(session)
        author2 = get_or_create_author(session, last_name="Dunning", first_name="David")
        add_book(session, title="Dunning-Kruger", author_id=author2.id)  # type: ignore[arg-type]
        resp = client.get("/books/search", params={"q": "Dune", "min_score": 50})
        titles = [b["title"] for b in resp.json()]
        assert titles[0] == "Dune"

    def test_search_no_results_above_threshold(self, client: TestClient) -> None:
        resp = client.get("/books/search", params={"q": "xyzzy_unmatched"})
        assert resp.status_code == 200
        assert resp.json() == []

    def test_lower_min_score_returns_more_results(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        strict = client.get("/books/search", params={"q": "Duen", "min_score": 95})
        loose = client.get("/books/search", params={"q": "Duen", "min_score": 50})
        assert len(loose.json()) >= len(strict.json())


class TestUpdateStatus:
    def test_updates_status(self, client: TestClient, session: Session) -> None:
        book = _seed_dune(session)
        resp = client.patch(f"/books/{book.id}/status", json={"status": "read"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "read"

    def test_404_when_not_found(self, client: TestClient) -> None:
        resp = client.patch("/books/9999/status", json={"status": "read"})
        assert resp.status_code == 404


class TestStatusHistory:
    def test_returns_history_in_order(self, client: TestClient, session: Session) -> None:
        book = _seed_dune(session)
        client.patch(f"/books/{book.id}/status", json={"status": "reading"})
        client.patch(f"/books/{book.id}/status", json={"status": "read"})
        resp = client.get(f"/books/{book.id}/status-history")
        assert resp.status_code == 200
        history = resp.json()
        assert len(history) == 2
        assert history[0]["before"] == "to-read"
        assert history[0]["after"] == "reading"
        assert history[1]["before"] == "reading"
        assert history[1]["after"] == "read"

    def test_returns_empty_for_no_changes(self, client: TestClient, session: Session) -> None:
        book = _seed_dune(session)
        resp = client.get(f"/books/{book.id}/status-history")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_no_duplicate_entry_when_status_unchanged(
        self, client: TestClient, session: Session
    ) -> None:
        book = _seed_dune(session)
        client.patch(f"/books/{book.id}/status", json={"status": "to-read"})
        resp = client.get(f"/books/{book.id}/status-history")
        assert resp.json() == []

    def test_404_when_book_not_found(self, client: TestClient) -> None:
        resp = client.get("/books/9999/status-history")
        assert resp.status_code == 404
    def test_deletes_book(self, client: TestClient, session: Session) -> None:
        book = _seed_dune(session)
        resp = client.delete(f"/books/{book.id}")
        assert resp.status_code == 204
        assert client.get(f"/books/{book.id}").status_code == 404

    def test_404_when_not_found(self, client: TestClient) -> None:
        resp = client.delete("/books/9999")
        assert resp.status_code == 404
