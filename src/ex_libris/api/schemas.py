"""Pydantic request and response schemas for the ex-libris API."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from ex_libris.models import BookFormat, ReadingStatus

# ---------------------------------------------------------------------------
# Author schemas
# ---------------------------------------------------------------------------


class AuthorCreate(BaseModel):
    """Request body for creating or updating an author."""

    last_name: str
    first_name: Optional[str] = None
    middle_name: Optional[str] = None


class AuthorRead(BaseModel):
    """Author representation returned by the API."""

    id: int
    last_name: str
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    display_name: str

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Tag schemas
# ---------------------------------------------------------------------------


class TagRead(BaseModel):
    """Tag representation returned by the API."""

    id: int
    name: str

    model_config = {"from_attributes": True}


class TagCreate(BaseModel):
    """Request body for creating a tag."""

    name: str


# ---------------------------------------------------------------------------
# Book schemas
# ---------------------------------------------------------------------------


class BookCreate(BaseModel):
    """Request body for creating a new book.

    ``author_name`` is a free-form string (e.g. ``"Frank Herbert"`` or
    ``"Herbert, Frank"``); the API parses it into structured name components.
    """

    title: str
    author_name: str
    isbn: Optional[str] = None
    open_library_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    published_year: Optional[int] = None
    page_count: Optional[int] = None
    category_id: Optional[int] = None
    tag_ids: Optional[list[int]] = None
    format: BookFormat = BookFormat.BOOK


class BookUpdate(BaseModel):
    """Request body for partially updating a book. All fields are optional."""

    title: Optional[str] = None
    author_name: Optional[str] = None
    isbn: Optional[str] = None
    published_year: Optional[int] = None
    page_count: Optional[int] = None
    rating: Optional[int] = None
    notes: Optional[str] = None
    category_id: Optional[int] = None
    tag_ids: Optional[list[int]] = None
    open_library_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    format: Optional[BookFormat] = None


class BookStatusUpdate(BaseModel):
    """Request body for updating a book's reading status."""

    status: ReadingStatus


class BookRead(BaseModel):
    """Book representation returned by the API."""

    id: int
    title: str
    author: Optional[AuthorRead] = None
    isbn: Optional[str] = None
    status: ReadingStatus
    format: BookFormat = BookFormat.BOOK
    rating: Optional[int] = None
    notes: Optional[str] = None
    category_id: Optional[int] = None
    tags: list[TagRead] = []
    open_library_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_filename: Optional[str] = None
    published_year: Optional[int] = None
    page_count: Optional[int] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Open Library / lookup schemas
# ---------------------------------------------------------------------------


class LookupResult(BaseModel):
    """A single Open Library search candidate."""

    title: str
    author: str
    isbn: Optional[str] = None
    url: str
    cover_image_url: Optional[str] = None


class WorkDetailsRead(BaseModel):
    """Detailed metadata fetched from an Open Library work record."""

    title: str
    author: str
    isbn: Optional[str] = None
    published_year: Optional[int] = None
    page_count: Optional[int] = None
    url: str
    cover_image_url: Optional[str] = None


class ValidateUrlRequest(BaseModel):
    """Request body for the URL validation endpoint."""

    url: str


class ValidateUrlResponse(BaseModel):
    """Response from the URL validation endpoint."""

    url: str


# ---------------------------------------------------------------------------
# Status history schemas
# ---------------------------------------------------------------------------


class StatusUpdateRead(BaseModel):
    """A single reading-status change event for a book."""

    id: int
    book_id: int
    changed_at: datetime
    before: ReadingStatus
    after: ReadingStatus

    model_config = {"from_attributes": True}


class StatusUpdateUpdate(BaseModel):
    """Request body for editing a status history entry. All fields optional."""

    before: Optional[ReadingStatus] = None
    after: Optional[ReadingStatus] = None
    changed_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Category schemas
# ---------------------------------------------------------------------------


class CategoryRead(BaseModel):
    """Category representation returned by the API."""

    id: int
    name: str

    model_config = {"from_attributes": True}


class CategoryCreate(BaseModel):
    """Request body for creating a category."""

    name: str


class CategoryUpdate(BaseModel):
    """Request body for updating a category."""

    name: str
