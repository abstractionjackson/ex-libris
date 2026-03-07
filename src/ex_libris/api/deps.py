"""FastAPI dependency: database session injection."""

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from sqlmodel import Session

from ex_libris.database import engine


def get_session() -> Generator[Session, None, None]:
    """Yield a database session for use in route handlers."""
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
