"""Data models for ex-libris."""

from datetime import datetime, timezone
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, Optional

import sqlalchemy as sa
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    pass  # avoid circular imports at runtime


class Author(SQLModel, table=True):
    """Represents a book author with structured name components."""

    __table_args__: ClassVar[tuple[sa.UniqueConstraint, ...]] = (
        sa.UniqueConstraint("last_name", "first_name", "middle_name", name="uq_author_name"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    last_name: str = Field(index=True)
    first_name: Optional[str] = Field(default=None)
    middle_name: Optional[str] = Field(default=None)

    books: list["Book"] = Relationship(back_populates="author")


class ReadingStatus(StrEnum):
    TO_READ = "to-read"
    READING = "reading"
    READ = "read"


class Book(SQLModel, table=True):
    """Represents a book in the catalog."""

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    author_id: Optional[int] = Field(default=None, foreign_key="author.id", index=True)
    isbn: Optional[str] = Field(default=None, unique=True)
    open_library_url: Optional[str] = Field(default=None)
    cover_image_url: Optional[str] = Field(default=None)
    published_year: Optional[int] = Field(default=None)
    page_count: Optional[int] = Field(default=None)
    status: ReadingStatus = Field(default=ReadingStatus.TO_READ)
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    notes: Optional[str] = Field(default=None)
    tags: Optional[str] = Field(default=None)  # comma-separated

    author: Optional[Author] = Relationship(back_populates="books")
    status_updates: list["StatusUpdate"] = Relationship(
        back_populates="book",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class StatusUpdate(SQLModel, table=True):
    """Records a single reading-status change for a book."""

    id: Optional[int] = Field(default=None, primary_key=True)
    book_id: int = Field(foreign_key="book.id", index=True)
    changed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    before: ReadingStatus
    after: ReadingStatus

    book: Optional[Book] = Relationship(back_populates="status_updates")
