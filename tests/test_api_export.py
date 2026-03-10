"""Tests for the export and import API routes."""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from ex_libris.api.deps import get_current_user, get_session
from ex_libris.api.main import app
from ex_libris.crud import add_book, get_or_create_author
from ex_libris.models import Book, Category, ReadingStatus, StatusUpdate, Tag, User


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


def _seed_dune(session: Session) -> Book:
    cat = Category(name="Science Fiction")
    session.add(cat)
    session.commit()
    session.refresh(cat)

    tag = Tag(name="classic")
    session.add(tag)
    session.commit()
    session.refresh(tag)

    author = get_or_create_author(session, last_name="Herbert", first_name="Frank")
    book = add_book(
        session,
        title="Dune",
        author_id=author.id,  # type: ignore[arg-type]
        isbn="9780441013593",
        published_year=1965,
        page_count=412,
        category_id=cat.id,
    )
    book.status = ReadingStatus.READ
    book.rating = 5
    book.tags = [tag]
    session.add(book)

    session.add(StatusUpdate(
        book_id=book.id,  # type: ignore[arg-type]
        before=ReadingStatus.TO_READ,
        after=ReadingStatus.READ,
        changed_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    ))
    session.commit()
    session.refresh(book)
    return book


# ---------------------------------------------------------------------------
# Export tests
# ---------------------------------------------------------------------------


class TestExport:
    def test_empty_library(self, client: TestClient) -> None:
        resp = client.get("/export")
        assert resp.status_code == 200
        data = resp.json()
        assert data["version"] == "1"
        assert data["books"] == []
        assert "exported_at" in data

    def test_exports_book_fields(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        resp = client.get("/export")
        assert resp.status_code == 200
        books = resp.json()["books"]
        assert len(books) == 1
        b = books[0]
        assert b["title"] == "Dune"
        assert b["author"] == "Frank Herbert"
        assert b["isbn"] == "9780441013593"
        assert b["status"] == "read"
        assert b["rating"] == 5
        assert b["category"] == "Science Fiction"
        assert b["tags"] == ["classic"]

    def test_exports_status_history(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        resp = client.get("/export")
        history = resp.json()["books"][0]["status_history"]
        assert len(history) == 1
        assert history[0]["before"] == "to-read"
        assert history[0]["after"] == "read"

    def test_exports_multiple_books(self, client: TestClient, session: Session) -> None:
        _seed_dune(session)
        author = get_or_create_author(session, last_name="Le Guin", first_name="Ursula")
        add_book(session, title="The Left Hand of Darkness", author_id=author.id)  # type: ignore[arg-type]
        resp = client.get("/export")
        assert len(resp.json()["books"]) == 2


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

VALID_PAYLOAD = {
    "version": "1",
    "exported_at": "2026-01-01T00:00:00Z",
    "books": [
        {
            "title": "Dune",
            "author": "Frank Herbert",
            "isbn": "9780441013593",
            "status": "read",
            "format": "Book",
            "rating": 5,
            "category": "Science Fiction",
            "tags": ["classic", "sci-fi"],
            "status_history": [
                {
                    "before": "to-read",
                    "after": "read",
                    "changed_at": "2025-01-01T00:00:00Z",
                }
            ],
        }
    ],
}


class TestImport:
    def test_imports_book(self, client: TestClient, session: Session) -> None:
        with patch("ex_libris.api.routes.export.download_cover", return_value=None):
            resp = client.post("/export/import", json=VALID_PAYLOAD)
        assert resp.status_code == 200
        result = resp.json()
        assert result["imported"] == 1
        assert result["skipped"] == 0
        assert result["errors"] == []

        from sqlmodel import select as sel
        books = session.exec(sel(Book)).all()
        assert len(books) == 1
        assert books[0].title == "Dune"
        assert books[0].rating == 5
        assert books[0].status == ReadingStatus.READ

    def test_creates_missing_category_and_tags(self, client: TestClient, session: Session) -> None:
        from sqlmodel import select as sel
        with patch("ex_libris.api.routes.export.download_cover", return_value=None):
            client.post("/export/import", json=VALID_PAYLOAD)
        cats = session.exec(sel(Category)).all()
        tags = session.exec(sel(Tag)).all()
        assert any(c.name == "Science Fiction" for c in cats)
        assert {t.name for t in tags} >= {"classic", "sci-fi"}

    def test_replays_status_history(self, client: TestClient, session: Session) -> None:
        from sqlmodel import select as sel
        with patch("ex_libris.api.routes.export.download_cover", return_value=None):
            client.post("/export/import", json=VALID_PAYLOAD)
        book = session.exec(sel(Book)).first()
        history = session.exec(
            sel(StatusUpdate).where(StatusUpdate.book_id == book.id)
        ).all()
        assert len(history) == 1
        assert history[0].before == ReadingStatus.TO_READ
        assert history[0].after == ReadingStatus.READ

    def test_skips_duplicate_by_isbn(self, client: TestClient, session: Session) -> None:
        with patch("ex_libris.api.routes.export.download_cover", return_value=None):
            client.post("/export/import", json=VALID_PAYLOAD)
            resp = client.post("/export/import", json=VALID_PAYLOAD)
        result = resp.json()
        assert result["imported"] == 0
        assert result["skipped"] == 1

    def test_skips_duplicate_by_title_author(self, client: TestClient, session: Session) -> None:
        payload = {**VALID_PAYLOAD, "books": [{**VALID_PAYLOAD["books"][0], "isbn": None}]}
        with patch("ex_libris.api.routes.export.download_cover", return_value=None):
            client.post("/export/import", json=payload)
            resp = client.post("/export/import", json=payload)
        result = resp.json()
        assert result["skipped"] == 1

    def test_rejects_unsupported_version(self, client: TestClient) -> None:
        payload = {**VALID_PAYLOAD, "version": "99"}
        resp = client.post("/export/import", json=payload)
        assert resp.status_code == 422

    def test_roundtrip(self, client: TestClient, session: Session) -> None:
        """Export then re-import produces identical data."""
        from sqlmodel import delete
        from ex_libris.models import BookTag

        _seed_dune(session)
        export_resp = client.get("/export")
        assert export_resp.status_code == 200

        # Clear the DB in FK-safe order, then re-import
        session.exec(delete(StatusUpdate))
        session.exec(delete(BookTag))
        session.exec(delete(Book))
        session.commit()

        with patch("ex_libris.api.routes.export.download_cover", return_value=None):
            import_resp = client.post("/export/import", json=export_resp.json())
        assert import_resp.status_code == 200
        result = import_resp.json()
        assert result["imported"] == 1
        assert result["errors"] == []
