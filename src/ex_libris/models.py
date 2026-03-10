"""Data models for ex-libris."""

from datetime import datetime, timezone
from enum import StrEnum
from typing import ClassVar, Optional

import sqlalchemy as sa
from sqlmodel import Field, Relationship, SQLModel


class User(SQLModel, table=True):
    """Single admin user for authentication."""

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    hashed_password: str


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


class BookFormat(StrEnum):
    BOOK = "Book"
    AUDIOBOOK = "Audiobook"


class Category(SQLModel, table=True):
    """Represents a flat category for organizing books."""

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)

    books: list["Book"] = Relationship(back_populates="category")


class BookTag(SQLModel, table=True):
    """Link table for the Book ↔ Tag many-to-many relationship."""

    book_id: Optional[int] = Field(default=None, foreign_key="book.id", primary_key=True)
    tag_id: Optional[int] = Field(default=None, foreign_key="tag.id", primary_key=True)


class Tag(SQLModel, table=True):
    """A tag that can be applied to multiple books."""

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)

    books: list["Book"] = Relationship(back_populates="tags", link_model=BookTag)


class Book(SQLModel, table=True):
    """Represents a book in the catalog."""

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    author_id: Optional[int] = Field(default=None, foreign_key="author.id", index=True)
    isbn: Optional[str] = Field(default=None, unique=True)
    open_library_url: Optional[str] = Field(default=None)
    cover_image_url: Optional[str] = Field(default=None)
    cover_filename: Optional[str] = Field(default=None)
    published_year: Optional[int] = Field(default=None)
    page_count: Optional[int] = Field(default=None)
    status: ReadingStatus = Field(default=ReadingStatus.TO_READ)
    format: BookFormat = Field(
        default=BookFormat.BOOK,
        sa_column=sa.Column(
            sa.Enum(BookFormat, values_callable=lambda obj: [e.value for e in obj]),
            nullable=False,
            server_default=BookFormat.BOOK.value,
        ),
    )
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    notes: Optional[str] = Field(default=None)
    category_id: Optional[int] = Field(default=None, foreign_key="category.id", index=True)

    author: Optional[Author] = Relationship(back_populates="books")
    category: Optional[Category] = Relationship(back_populates="books")
    tags: list[Tag] = Relationship(back_populates="books", link_model=BookTag)
    status_updates: list["StatusUpdate"] = Relationship(
        back_populates="book",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class StatusUpdate(SQLModel, table=True):
    """Records a single reading-status change for a book."""

    id: Optional[int] = Field(default=None, primary_key=True)
    book_id: int = Field(foreign_key="book.id", index=True)
    changed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    before: Optional[ReadingStatus] = Field(default=None, nullable=True)
    after: ReadingStatus

    book: Optional[Book] = Relationship(back_populates="status_updates")
