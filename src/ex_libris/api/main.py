"""FastAPI application entry point."""

import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from ex_libris.api.deps import get_current_user
from ex_libris.api.routes import authors, books, categories, export, lookup, tags
from ex_libris.api.routes import auth
from ex_libris.covers import get_covers_dir
from ex_libris.database import init_db


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    """Run startup tasks before the application begins serving requests."""
    init_db()
    get_covers_dir().mkdir(parents=True, exist_ok=True)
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
    for o in os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Auth routes are public (login, setup, setup-required check).
app.include_router(auth.router)

# All data routes require a valid JWT.
_auth = [Depends(get_current_user)]
app.include_router(lookup.router, prefix="/lookup", tags=["lookup"], dependencies=_auth)
app.include_router(authors.router, prefix="/authors", tags=["authors"], dependencies=_auth)
app.include_router(books.router, prefix="/books", tags=["books"], dependencies=_auth)
app.include_router(categories.router, prefix="/categories", tags=["categories"], dependencies=_auth)
app.include_router(tags.router, prefix="/tags", tags=["tags"], dependencies=_auth)
app.include_router(export.router, prefix="/export", tags=["export"], dependencies=_auth)

# Cover images are served publicly so they can be embedded in external sites
# without authentication. The directory is created at startup (lifespan above).
_covers_dir = get_covers_dir()
_covers_dir.mkdir(parents=True, exist_ok=True)
app.mount("/covers", StaticFiles(directory=str(_covers_dir)), name="covers")


def main() -> None:
    """Entry point for the ``ex-libris-server`` console script."""
    import uvicorn

    uvicorn.run("ex_libris.api.main:app", host="0.0.0.0", port=8000, reload=False)
