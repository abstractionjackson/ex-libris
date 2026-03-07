"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI

from ex_libris.api.routes import authors, books, lookup
from ex_libris.database import init_db


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    """Run startup tasks before the application begins serving requests."""
    init_db()
    yield


app = FastAPI(
    title="ex-libris API",
    description="RESTful backend for the ex-libris personal book catalog.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(lookup.router, prefix="/lookup", tags=["lookup"])
app.include_router(authors.router, prefix="/authors", tags=["authors"])
app.include_router(books.router, prefix="/books", tags=["books"])


def main() -> None:
    """Entry point for the ``ex-libris-server`` console script."""
    import uvicorn

    uvicorn.run("ex_libris.api.main:app", host="0.0.0.0", port=8000, reload=False)
