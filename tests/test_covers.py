"""Tests for cover image download and local file storage."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ex_libris.covers import _guess_suffix, delete_cover, download_cover


class TestGuessSuffix:
    def test_jpg(self) -> None:
        assert _guess_suffix("https://example.com/cover.jpg") == ".jpg"

    def test_jpeg(self) -> None:
        assert _guess_suffix("https://example.com/cover.jpeg") == ".jpeg"

    def test_png(self) -> None:
        assert _guess_suffix("https://example.com/cover.png") == ".png"

    def test_default_to_jpg(self) -> None:
        assert _guess_suffix("https://covers.openlibrary.org/b/id/12345-M") == ".jpg"

    def test_ignores_query_string(self) -> None:
        assert _guess_suffix("https://example.com/cover.png?size=M") == ".png"


class TestDownloadCover:
    def test_saves_image_and_returns_filename(self, tmp_path: Path) -> None:
        fake_bytes = b"\xff\xd8\xff"  # minimal JPEG magic bytes
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.content = fake_bytes

        with patch("ex_libris.covers.httpx.Client") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.get = MagicMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            filename = download_cover(
                "https://covers.openlibrary.org/b/id/12345-M.jpg",
                covers_dir=tmp_path,
            )

        assert filename is not None
        assert filename.endswith(".jpg")
        saved = tmp_path / filename
        assert saved.exists()
        assert saved.read_bytes() == fake_bytes

    def test_returns_none_on_http_error(self, tmp_path: Path) -> None:
        with patch("ex_libris.covers.httpx.Client") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.get.side_effect = Exception("connection refused")
            mock_client_cls.return_value = mock_client

            filename = download_cover("https://example.com/cover.jpg", covers_dir=tmp_path)

        assert filename is None

    def test_skips_download_if_file_already_exists(self, tmp_path: Path) -> None:
        url = "https://covers.openlibrary.org/b/id/99999-M.jpg"
        import hashlib

        url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
        existing = tmp_path / f"{url_hash}.jpg"
        existing.write_bytes(b"existing content")

        with patch("ex_libris.covers.httpx.Client") as mock_client_cls:
            filename = download_cover(url, covers_dir=tmp_path)
            mock_client_cls.assert_not_called()

        assert filename == existing.name

    def test_creates_directory_if_missing(self, tmp_path: Path) -> None:
        nested = tmp_path / "deep" / "covers"
        fake_bytes = b"image"
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.content = fake_bytes

        with patch("ex_libris.covers.httpx.Client") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__enter__ = MagicMock(return_value=mock_client)
            mock_client.__exit__ = MagicMock(return_value=False)
            mock_client.get = MagicMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            filename = download_cover("https://example.com/cover.jpg", covers_dir=nested)

        assert filename is not None
        assert nested.exists()


class TestDeleteCover:
    def test_deletes_existing_file(self, tmp_path: Path) -> None:
        f = tmp_path / "abc123.jpg"
        f.write_bytes(b"data")
        delete_cover("abc123.jpg", covers_dir=tmp_path)
        assert not f.exists()

    def test_silently_ignores_missing_file(self, tmp_path: Path) -> None:
        delete_cover("nonexistent.jpg", covers_dir=tmp_path)  # should not raise
