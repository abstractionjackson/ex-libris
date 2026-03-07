"""Book routes: /books"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from sqlmodel import select

from ex_libris.api.deps import SessionDep
from ex_libris.api.schemas import AuthorRead, BookCreate, BookRead, BookStatusUpdate
from ex_libris.crud import add_book, get_or_create_author, remove_book, set_status
from ex_libris.models import Author, Book
from ex_libris.utils import format_author_name, parse_author_name

router = APIRouter()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _author_read(author: Author) -> AuthorRead:
    """Convert Author ORM → AuthorRead (must be called inside a session)."""
    return AuthorRead(
        id=author.id,  # type: ignore[arg-type]
        last_name=author.last_name,
        first_name=author.first_name,
        middle_name=author.middle_name,
        display_name=format_author_name(author.last_name, author.first_name, author.middle_name),
    )


def _book_read(book: Book) -> BookRead:
    """Convert Book ORM → BookRead (must be called inside a session)."""
    return BookRead(
        id=book.id,  # type: ignore[arg-type]
        title=book.title,
        author=_author_read(book.author) if book.author else None,
        isbn=book.isbn,
        status=book.status,
        rating=book.rating,
        notes=book.notes,
        tags=book.tags,
        open_library_url=book.open_library_url,
        published_year=book.published_year,
        page_count=book.page_count,
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/search", response_model=list[BookRead])
def search_books(
    session: SessionDep,
    q: str = Query(..., description="Search term (title or author name)"),
) -> list[BookRead]:
    """Full-text search across book titles and author name components."""
    pattern = f"%{q.lower()}%"
    statement = (
        select(Book)
        .join(Author, Book.author_id == Author.id, isouter=True)
        .where(
            Book.title.ilike(pattern)  # type: ignore[union-attr]
            | Author.last_name.ilike(pattern)  # type: ignore[union-attr]
            | Author.first_name.ilike(pattern)  # type: ignore[union-attr]
            | Author.middle_name.ilike(pattern)  # type: ignore[union-attr]
        )
    )
    books = session.exec(statement).all()
    return [_book_read(b) for b in books]


@router.get("", response_model=list[BookRead])
def list_books(
    session: SessionDep,
    title: Optional[str] = Query(None, description="Filter by exact title"),
    author: Optional[str] = Query(None, description="Filter by author last name"),
) -> list[BookRead]:
    """List books. Optionally filter by *title* and/or *author* last name."""
    statement = select(Book).join(Author, Book.author_id == Author.id, isouter=True)
    if title:
        statement = statement.where(Book.title == title)
    if author:
        last_name, _, _ = parse_author_name(author)
        statement = statement.where(Author.last_name == last_name)
    books = session.exec(statement).all()
    return [_book_read(b) for b in books]


@router.post("", response_model=BookRead, status_code=201)
def create_book(body: BookCreate, session: SessionDep) -> BookRead:
    """Add a new book to the catalog.

    Parses ``author_name`` into structured name components, resolves (or
    creates) an ``Author`` record, then persists the ``Book``.
    """
    last_name, first_name, middle_name = parse_author_name(body.author_name)
    db_author = get_or_create_author(
        session,
        last_name=last_name,
        first_name=first_name,
        middle_name=middle_name,
    )
    book = add_book(
        session,
        title=body.title,
        author_id=db_author.id,  # type: ignore[arg-type]
        isbn=body.isbn,
        open_library_url=body.open_library_url,
        published_year=body.published_year,
        page_count=body.page_count,
    )
    session.refresh(book)
    return _book_read(book)


@router.get("/{book_id}", response_model=BookRead)
def get_book(book_id: int, session: SessionDep) -> BookRead:
    """Get a single book by its database ID."""
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return _book_read(book)


@router.patch("/{book_id}/status", response_model=BookRead)
def update_status(book_id: int, body: BookStatusUpdate, session: SessionDep) -> BookRead:
    """Update the reading status of a book."""
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    book = set_status(session, title=book.title, status=body.status)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return _book_read(book)


@router.delete("/{book_id}", status_code=204)
def delete_book(book_id: int, session: SessionDep) -> None:
    """Remove a book from the catalog."""
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    removed = remove_book(session, title=book.title)
    if not removed:
        raise HTTPException(status_code=404, detail="Book not found")
