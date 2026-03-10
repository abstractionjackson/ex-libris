"""Tests for the lookup API routes."""

import pytest
from fastapi.testclient import TestClient

from ex_libris.api.deps import get_current_user
from ex_libris.api.main import app
from ex_libris.exceptions import BookLookupError
from ex_libris.lookup import BookLookupResult, WorkDetails
from ex_libris.models import User


def _fake_user() -> User:
    return User(id=1, username="testadmin", hashed_password="x")


@pytest.fixture(name="client")
def client_fixture() -> TestClient:
    app.dependency_overrides[get_current_user] = _fake_user
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


class TestSearchOpenLibrary:
    def test_returns_results(self, client: TestClient, mocker) -> None:
        mocker.patch(
            "ex_libris.api.routes.lookup.lookup_book",
            return_value=[
                BookLookupResult(
                    title="Dune",
                    author="Frank Herbert",
                    isbn="9780441013593",
                    url="https://openlibrary.org/works/OL102749W",
                )
            ],
        )
        resp = client.get("/lookup", params={"title": "Dune", "author": "Herbert"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "Dune"

    def test_returns_empty_list(self, client: TestClient, mocker) -> None:
        mocker.patch("ex_libris.api.routes.lookup.lookup_book", return_value=[])
        resp = client.get("/lookup", params={"title": "xyz", "author": "nobody"})
        assert resp.status_code == 200
        assert resp.json() == []

    def test_502_on_lookup_error(self, client: TestClient, mocker) -> None:
        mocker.patch(
            "ex_libris.api.routes.lookup.lookup_book",
            side_effect=BookLookupError("network failure"),
        )
        resp = client.get("/lookup", params={"title": "Dune", "author": "Herbert"})
        assert resp.status_code == 502


class TestGetWorkDetails:
    _VALID_URL = "https://openlibrary.org/works/OL102749W"

    def test_returns_work_details(self, client: TestClient, mocker) -> None:
        mocker.patch(
            "ex_libris.api.routes.lookup.validate_open_library_url",
            return_value=self._VALID_URL,
        )
        mocker.patch(
            "ex_libris.api.routes.lookup.fetch_work_details",
            return_value=WorkDetails(
                title="Dune",
                author="Frank Herbert",
                isbn="9780441013593",
                published_year=1965,
                page_count=412,
                url=self._VALID_URL,
            ),
        )
        resp = client.get("/lookup/work", params={"url": self._VALID_URL})
        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "Dune"
        assert data["published_year"] == 1965

    def test_400_on_invalid_url(self, client: TestClient, mocker) -> None:
        mocker.patch(
            "ex_libris.api.routes.lookup.validate_open_library_url",
            side_effect=BookLookupError("not a valid OL URL"),
        )
        resp = client.get("/lookup/work", params={"url": "https://example.com"})
        assert resp.status_code == 400

    def test_502_on_fetch_error(self, client: TestClient, mocker) -> None:
        mocker.patch(
            "ex_libris.api.routes.lookup.validate_open_library_url",
            return_value=self._VALID_URL,
        )
        mocker.patch(
            "ex_libris.api.routes.lookup.fetch_work_details",
            side_effect=BookLookupError("fetch failed"),
        )
        resp = client.get("/lookup/work", params={"url": self._VALID_URL})
        assert resp.status_code == 502


class TestValidateUrl:
    _VALID_URL = "https://openlibrary.org/works/OL102749W"

    def test_returns_validated_url(self, client: TestClient, mocker) -> None:
        mocker.patch(
            "ex_libris.api.routes.lookup.validate_open_library_url",
            return_value=self._VALID_URL,
        )
        resp = client.post("/lookup/validate-url", json={"url": self._VALID_URL})
        assert resp.status_code == 200
        assert resp.json()["url"] == self._VALID_URL

    def test_400_on_invalid_url(self, client: TestClient, mocker) -> None:
        mocker.patch(
            "ex_libris.api.routes.lookup.validate_open_library_url",
            side_effect=BookLookupError("bad url"),
        )
        resp = client.post("/lookup/validate-url", json={"url": "https://example.com"})
        assert resp.status_code == 400
