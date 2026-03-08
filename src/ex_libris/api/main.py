"""FastAPI application entry point."""

import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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

# Allow browser clients to call the API directly.
# Set CORS_ORIGINS to a comma-separated list of allowed origins in production.
_origins = [
    o.strip()
    for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(lookup.router, prefix="/lookup", tags=["lookup"])
app.include_router(authors.router, prefix="/authors", tags=["authors"])
app.include_router(books.router, prefix="/books", tags=["books"])


def main() -> None:
    """Entry point for the ``ex-libris-server`` console script."""
    import uvicorn

    uvicorn.run("ex_libris.api.main:app", host="0.0.0.0", port=8000, reload=False)
