"""Open Library lookup routes: /lookup"""

from fastapi import APIRouter, HTTPException, Query

from ex_libris.api.schemas import (
    LookupResult,
    ValidateUrlRequest,
    ValidateUrlResponse,
    WorkDetailsRead,
)
from ex_libris.exceptions import BookLookupError
from ex_libris.lookup import fetch_work_details, lookup_book, validate_open_library_url

router = APIRouter()


@router.get("", response_model=list[LookupResult])
def search_open_library(
    title: str = Query(..., description="Book title to search for"),
    author: str = Query(..., description="Author name to search for"),
) -> list[LookupResult]:
    """Search Open Library for books matching *title* and *author*.

    Returns a ranked list of candidates. Raises **502** if Open Library is
    unreachable.
    """
    try:
        results = lookup_book(title, author)
    except BookLookupError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return [
        LookupResult(title=r.title, author=r.author, isbn=r.isbn, url=r.url, cover_image_url=r.cover_image_url)
        for r in results
    ]


@router.get("/work", response_model=WorkDetailsRead)
def get_work_details(
    url: str = Query(..., description="Open Library work URL"),
) -> WorkDetailsRead:
    """Fetch detailed metadata for a specific Open Library work URL.

    Raises **400** if the URL is not a valid Open Library works URL, **502**
    if the fetch fails.
    """
    try:
        validate_open_library_url(url)
    except BookLookupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        work = fetch_work_details(url)
    except BookLookupError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return WorkDetailsRead(
        title=work.title or "",
        author=work.author or "",
        isbn=work.isbn,
        published_year=work.published_year,
        page_count=work.page_count,
        url=work.url,
        cover_image_url=work.cover_image_url,
    )


@router.post("/validate-url", response_model=ValidateUrlResponse)
def validate_url(body: ValidateUrlRequest) -> ValidateUrlResponse:
    """Validate that a URL is a properly-formatted Open Library work URL.

    Raises **400** if the URL fails format validation or is unreachable.
    """
    try:
        validated = validate_open_library_url(body.url)
    except BookLookupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ValidateUrlResponse(url=validated)
