"""Export and import routes: /export, /import"""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from ex_libris.api.deps import SessionDep
from ex_libris.api.schemas import (
    BookExport,
    ImportResult,
    LibraryExport,
    StatusUpdateExport,
)
from ex_libris.covers import download_cover
from ex_libris.crud import add_book, get_or_create_author
from ex_libris.models import Book, BookFormat, Category, ReadingStatus, StatusUpdate, Tag
from ex_libris.utils import format_author_name, parse_author_name

router = APIRouter()


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------


@router.get("", response_model=LibraryExport, response_model_exclude_none=False)
def export_library(session: SessionDep) -> LibraryExport:
    """Export the full library as a portable JSON document.

    The response includes every book with its author, tags, category,
    status, and complete status-change history.  Author and category are
    represented as human-readable strings (not IDs) so the export is
    portable across installations.
    """
    books = session.exec(select(Book)).all()

    book_exports: list[BookExport] = []
    for book in books:
        author_str = (
            format_author_name(book.author.last_name, book.author.first_name, book.author.middle_name)
            if book.author
            else ""
        )
        history = session.exec(
            select(StatusUpdate)
            .where(StatusUpdate.book_id == book.id)
            .order_by(StatusUpdate.changed_at)
        ).all()

        book_exports.append(
            BookExport(
                title=book.title,
                author=author_str,
                isbn=book.isbn,
                open_library_url=book.open_library_url,
                cover_image_url=book.cover_image_url,
                published_year=book.published_year,
                page_count=book.page_count,
                status=book.status,
                format=book.format,
                rating=book.rating,
                notes=book.notes,
                category=book.category.name if book.category else None,
                tags=[t.name for t in book.tags],
                status_history=[
                    StatusUpdateExport(
                        before=u.before,
                        after=u.after,
                        changed_at=u.changed_at,
                    )
                    for u in history
                ],
            )
        )

    return LibraryExport(
        exported_at=datetime.now(timezone.utc),
        books=book_exports,
    )


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------


def _get_or_create_category(session: SessionDep, name: str) -> Category:
    """Return an existing category by name or create it."""
    category = session.exec(select(Category).where(Category.name == name)).first()
    if category is None:
        category = Category(name=name)
        session.add(category)
        session.commit()
        session.refresh(category)
    return category


def _get_or_create_tag(session: SessionDep, name: str) -> Tag:
    """Return an existing tag by name or create it."""
    tag = session.exec(select(Tag).where(Tag.name == name)).first()
    if tag is None:
        tag = Tag(name=name)
        session.add(tag)
        session.commit()
        session.refresh(tag)
    return tag


def _find_existing_book(session: SessionDep, entry: BookExport) -> Book | None:
    """Locate a book that matches *entry* by ISBN (preferred) or title + author."""
    if entry.isbn:
        book = session.exec(select(Book).where(Book.isbn == entry.isbn)).first()
        if book:
            return book
    last_name, _, _ = parse_author_name(entry.author)
    from sqlmodel import select as sel
    from ex_libris.models import Author
    return session.exec(
        sel(Book)
        .join(Author, Book.author_id == Author.id, isouter=True)
        .where(Book.title == entry.title, Author.last_name == last_name)
    ).first()


@router.post("/import", response_model=ImportResult, status_code=200)
def import_library(payload: LibraryExport, session: SessionDep) -> ImportResult:
    """Import a library export document.

    Each book is matched against existing records by ISBN (if present) or by
    title and author last name.  Matched books are skipped; unmatched books
    are created along with any missing authors, categories, and tags.

    Status history is replayed for newly-imported books.  Cover images are
    downloaded in the background — a failure does not abort the import.

    Returns a summary with counts of imported, skipped, and errored books.
    """
    if payload.version != "1":
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported export version '{payload.version}'. Expected '1'.",
        )

    imported = 0
    skipped = 0
    errors: list[str] = []

    for entry in payload.books:
        try:
            if _find_existing_book(session, entry):
                skipped += 1
                continue

            last_name, first_name, middle_name = parse_author_name(entry.author)
            author = get_or_create_author(
                session,
                last_name=last_name,
                first_name=first_name,
                middle_name=middle_name,
            )

            category_id: int | None = None
            if entry.category:
                cat = _get_or_create_category(session, entry.category)
                category_id = cat.id  # type: ignore[assignment]

            cover_filename: str | None = None
            if entry.cover_image_url:
                cover_filename = download_cover(entry.cover_image_url)

            book = add_book(
                session,
                title=entry.title,
                author_id=author.id,  # type: ignore[arg-type]
                isbn=entry.isbn,
                open_library_url=entry.open_library_url,
                cover_image_url=entry.cover_image_url,
                cover_filename=cover_filename,
                published_year=entry.published_year,
                page_count=entry.page_count,
                category_id=category_id,
                format=entry.format.value,
            )

            # Apply scalar fields that add_book doesn't handle
            book.status = entry.status
            book.rating = entry.rating
            book.notes = entry.notes
            session.add(book)

            # Resolve and attach tags
            if entry.tags:
                book.tags = [_get_or_create_tag(session, name) for name in entry.tags]
                session.add(book)

            # Replay status history
            for event in entry.status_history:
                session.add(
                    StatusUpdate(
                        book_id=book.id,  # type: ignore[arg-type]
                        before=event.before,
                        after=event.after,
                        changed_at=event.changed_at,
                    )
                )

            session.commit()
            imported += 1

        except Exception as exc:
            session.rollback()
            label = entry.isbn or f"{entry.title!r} by {entry.author}"
            errors.append(f"{label}: {exc}")

    return ImportResult(imported=imported, skipped=skipped, errors=errors)
