"""CRUD operations for the book catalog."""

from typing import Optional, Sequence

from sqlmodel import Session, select

from ex_libris.models import Book, ReadingStatus


def add_book(
    session: Session,
    title: str,
    author: str,
    isbn: Optional[str] = None,
    open_library_url: Optional[str] = None,
    published_year: Optional[int] = None,
    page_count: Optional[int] = None,
) -> Book:
    """Add a new book to the catalog."""
    book = Book(
        title=title,
        author=author,
        isbn=isbn,
        open_library_url=open_library_url,
        published_year=published_year,
        page_count=page_count,
    )
    session.add(book)
    session.commit()
    session.refresh(book)
    return book


def get_book(session: Session, title: str, author: str) -> Optional[Book]:
    """Fetch a single book by exact title and author match."""
    return session.exec(
        select(Book).where(Book.title == title, Book.author == author)
    ).first()


def list_books(session: Session) -> Sequence[Book]:
    """Return all books in the catalog."""
    return session.exec(select(Book)).all()


def search_books(session: Session, query: str) -> Sequence[Book]:
    """Search books by title or author (case-insensitive substring match)."""
    q = f"%{query.lower()}%"
    statement = select(Book).where(
        Book.title.ilike(q) | Book.author.ilike(q)  # type: ignore[union-attr]
    )
    return session.exec(statement).all()


def set_status(session: Session, title: str, status: ReadingStatus) -> Optional[Book]:
    """Update the reading status of a book by title."""
    book = session.exec(select(Book).where(Book.title == title)).first()
    if book:
        book.status = status
        session.add(book)
        session.commit()
        session.refresh(book)
    return book


def remove_book(session: Session, title: str) -> bool:
    """Remove a book by title. Returns True if deleted, False if not found."""
    book = session.exec(select(Book).where(Book.title == title)).first()
    if book:
        session.delete(book)
        session.commit()
        return True
    return False
