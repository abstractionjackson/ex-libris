"""Data models for ex-libris."""

from enum import StrEnum
from typing import Optional

from sqlmodel import Field, SQLModel


class ReadingStatus(StrEnum):
    TO_READ = "to-read"
    READING = "reading"
    READ = "read"


class Book(SQLModel, table=True):
    """Represents a book in the catalog."""

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    author: str = Field(index=True)
    isbn: Optional[str] = Field(default=None, unique=True)
    open_library_url: Optional[str] = Field(default=None)
    published_year: Optional[int] = Field(default=None)
    page_count: Optional[int] = Field(default=None)
    status: ReadingStatus = Field(default=ReadingStatus.TO_READ)
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    notes: Optional[str] = Field(default=None)
    tags: Optional[str] = Field(default=None)  # comma-separated
