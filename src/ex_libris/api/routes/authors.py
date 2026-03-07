"""Author routes: /authors"""

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from ex_libris.api.deps import SessionDep
from ex_libris.api.schemas import AuthorCreate, AuthorRead, BookRead
from ex_libris.crud import get_or_create_author
from ex_libris.models import Author, Book
from ex_libris.utils import format_author_name

router = APIRouter()


def _author_read(author: Author) -> AuthorRead:
    """Convert an Author ORM object to an AuthorRead schema."""
    return AuthorRead(
        id=author.id,  # type: ignore[arg-type]
        last_name=author.last_name,
        first_name=author.first_name,
        middle_name=author.middle_name,
        display_name=format_author_name(author.last_name, author.first_name, author.middle_name),
    )


def _book_read(book: Book) -> BookRead:
    """Convert a Book ORM object to a BookRead schema (must be inside session)."""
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


@router.get("", response_model=list[AuthorRead])
def list_authors(session: SessionDep) -> list[AuthorRead]:
    """Return all authors in the catalog."""
    authors = session.exec(select(Author)).all()
    return [_author_read(a) for a in authors]


@router.post("", response_model=AuthorRead, status_code=201)
def create_author(body: AuthorCreate, session: SessionDep) -> AuthorRead:
    """Get or create an author by structured name components."""
    author = get_or_create_author(
        session,
        last_name=body.last_name,
        first_name=body.first_name,
        middle_name=body.middle_name,
    )
    return _author_read(author)


@router.get("/{author_id}", response_model=AuthorRead)
def get_author(author_id: int, session: SessionDep) -> AuthorRead:
    """Get a single author by ID."""
    author = session.get(Author, author_id)
    if not author:
        raise HTTPException(status_code=404, detail="Author not found")
    return _author_read(author)


@router.get("/{author_id}/books", response_model=list[BookRead])
def get_author_books(author_id: int, session: SessionDep) -> list[BookRead]:
    """Return all books by a given author."""
    author = session.get(Author, author_id)
    if not author:
        raise HTTPException(status_code=404, detail="Author not found")
    books = session.exec(select(Book).where(Book.author_id == author_id)).all()
    return [_book_read(b) for b in books]
