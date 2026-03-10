"""Book routes: /books"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func
from sqlmodel import select

from ex_libris.api.deps import SessionDep
from ex_libris.api.schemas import (
    AuthorRead,
    BookCreate,
    BookRead,
    BookStatusUpdate,
    BookUpdate,
    StatusUpdateRead,
    StatusUpdateUpdate,
    TagRead,
)
from ex_libris.crud import add_book, get_or_create_author, remove_book, set_status, update_book
from ex_libris.covers import delete_cover, download_cover
from ex_libris.models import Author, Book, ReadingStatus, StatusUpdate, Tag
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
        category_id=book.category_id,
        tags=[TagRead(id=t.id, name=t.name) for t in book.tags],  # type: ignore[arg-type]
        open_library_url=book.open_library_url,
        cover_image_url=book.cover_image_url,
        cover_filename=book.cover_filename,
        published_year=book.published_year,
        page_count=book.page_count,
        format=book.format,
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/search", response_model=list[BookRead])
def search_books(
    session: SessionDep,
    q: str = Query(..., description="Search term (title or author name)"),
    min_score: int = Query(
        60,
        ge=0,
        le=100,
        description="Minimum fuzzy-match score (0–100). Lower values return more results.",
    ),
) -> list[BookRead]:
    """Fuzzy search across book titles and author names.

    Uses token-set ratio scoring so word order does not matter and minor
    typos are tolerated.  Results are ranked by relevance (highest score
    first) and filtered by *min_score*.
    """
    from rapidfuzz import fuzz  # noqa: PLC0415

    all_books = session.exec(
        select(Book).join(Author, Book.author_id == Author.id, isouter=True)
    ).all()

    scored: list[tuple[int, Book]] = []
    for book in all_books:
        author_str = (
            format_author_name(book.author.last_name, book.author.first_name, book.author.middle_name)
            if book.author
            else ""
        )
        # Score against title, author, and combined string individually then take the max,
        # so "Herbert" matches even when the query doesn't include the title.
        score = max(
            fuzz.WRatio(q, book.title),
            fuzz.WRatio(q, author_str),
            fuzz.token_set_ratio(q, f"{book.title} {author_str}"),
        )
        if score >= min_score:
            scored.append((score, book))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [_book_read(b) for _, b in scored]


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

    Always writes an initial ``StatusUpdate`` with ``before=None`` so the
    full reading history is available from the moment of creation.  The
    ``added_at`` field controls the timestamp of that entry (defaults to now).
    """
    last_name, first_name, middle_name = parse_author_name(body.author_name)
    db_author = get_or_create_author(
        session,
        last_name=last_name,
        first_name=first_name,
        middle_name=middle_name,
    )
    cover_filename: Optional[str] = None
    if body.cover_image_url:
        cover_filename = download_cover(body.cover_image_url)
    book = add_book(
        session,
        title=body.title,
        author_id=db_author.id,  # type: ignore[arg-type]
        isbn=body.isbn,
        open_library_url=body.open_library_url,
        cover_image_url=body.cover_image_url,
        cover_filename=cover_filename,
        published_year=body.published_year,
        page_count=body.page_count,
        category_id=body.category_id,
        format=body.format.value if body.format else None,
        status=body.status,
    )
    if body.tag_ids:
        tags = list(session.exec(select(Tag).where(Tag.id.in_(body.tag_ids))).all())  # type: ignore[attr-defined]
        book.tags = tags
        session.add(book)
        session.commit()
        session.refresh(book)

    # Record the initial status event (before=None means "added with this status").
    session.add(
        StatusUpdate(
            book_id=book.id,  # type: ignore[arg-type]
            before=None,
            after=book.status,
            changed_at=body.added_at or datetime.now(timezone.utc),
        )
    )
    session.commit()
    session.refresh(book)
    return _book_read(book)


@router.get("/currently-reading", response_model=list[BookRead])
def currently_reading(session: SessionDep) -> list[BookRead]:
    """Return books with status 'reading', ordered by most recent status update (ascending).

    Books that have been in the reading state the longest appear first.
    Books with no status-update record fall to the end.
    """
    latest_sq = (
        select(StatusUpdate.book_id, func.max(StatusUpdate.changed_at).label("latest_at"))
        .group_by(StatusUpdate.book_id)
        .subquery()
    )
    books = session.exec(
        select(Book)
        .join(Author, Book.author_id == Author.id, isouter=True)
        .outerjoin(latest_sq, Book.id == latest_sq.c.book_id)
        .where(Book.status == ReadingStatus.READING)
        .order_by(latest_sq.c.latest_at.asc())
    ).all()
    return [_book_read(b) for b in books]


@router.get("/{book_id}", response_model=BookRead)
def get_book(book_id: int, session: SessionDep) -> BookRead:
    """Get a single book by its database ID."""
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return _book_read(book)


@router.patch("/{book_id}", response_model=BookRead)
def update_book_fields(book_id: int, body: BookUpdate, session: SessionDep) -> BookRead:
    """Partially update a book's metadata (title, author, isbn, etc.).

    Only fields included in the request body are modified.
    Use ``PATCH /{book_id}/status`` for status changes.
    """
    fields = body.model_dump(exclude_unset=True)

    # Handle tag_ids separately (relationship, not a column)
    tag_ids = fields.pop("tag_ids", None)

    if "author_name" in fields:
        author_name = fields.pop("author_name")
        if author_name is not None:
            last_name, first_name, middle_name = parse_author_name(author_name)
            author = get_or_create_author(
                session,
                last_name=last_name,
                first_name=first_name,
                middle_name=middle_name,
            )
            fields["author_id"] = author.id

    if "cover_image_url" in fields and fields["cover_image_url"]:
        new_filename = download_cover(fields["cover_image_url"])
        if new_filename:
            fields["cover_filename"] = new_filename

    book = update_book(session, book_id=book_id, fields=fields)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    if tag_ids is not None:
        tags = list(session.exec(select(Tag).where(Tag.id.in_(tag_ids))).all())  # type: ignore[attr-defined]
        book.tags = tags
        session.add(book)
        session.commit()
        session.refresh(book)

    return _book_read(book)


@router.patch("/{book_id}/status", response_model=BookRead)
def update_status(book_id: int, body: BookStatusUpdate, session: SessionDep) -> BookRead:
    """Update the reading status of a book."""
    book = set_status(session, book_id=book_id, status=body.status)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return _book_read(book)


@router.get("/{book_id}/status-history", response_model=list[StatusUpdateRead])
def get_status_history(book_id: int, session: SessionDep) -> list[StatusUpdateRead]:
    """Return the full status-change history for a book, oldest first."""
    if not session.get(Book, book_id):
        raise HTTPException(status_code=404, detail="Book not found")
    updates = session.exec(
        select(StatusUpdate)
        .where(StatusUpdate.book_id == book_id)
        .order_by(StatusUpdate.changed_at)
    ).all()
    return [StatusUpdateRead.model_validate(u) for u in updates]


@router.patch("/{book_id}/status-history/{update_id}", response_model=StatusUpdateRead)
def update_status_history_entry(
    book_id: int, update_id: int, body: StatusUpdateUpdate, session: SessionDep
) -> StatusUpdateRead:
    """Edit before, after, or timestamp of a single status-history entry."""
    entry = session.get(StatusUpdate, update_id)
    if not entry or entry.book_id != book_id:
        raise HTTPException(status_code=404, detail="Status update not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(entry, field, value)
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return StatusUpdateRead.model_validate(entry)


@router.delete("/{book_id}/status-history/{update_id}", status_code=204)
def delete_status_history_entry(
    book_id: int, update_id: int, session: SessionDep
) -> None:
    """Remove a single status-history entry."""
    entry = session.get(StatusUpdate, update_id)
    if not entry or entry.book_id != book_id:
        raise HTTPException(status_code=404, detail="Status update not found")
    session.delete(entry)
    session.commit()


@router.delete("/{book_id}", status_code=204)
def delete_book(book_id: int, session: SessionDep) -> None:
    """Remove a book from the catalog."""
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    cover_filename = book.cover_filename
    removed = remove_book(session, book_id=book_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Book not found")
    if cover_filename:
        delete_cover(cover_filename)
