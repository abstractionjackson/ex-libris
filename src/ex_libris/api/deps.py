"""FastAPI dependencies: database session and auth."""

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session, select

from ex_libris.database import engine
from ex_libris.models import User

_bearer = HTTPBearer()


def get_session() -> Generator[Session, None, None]:
    """Yield a database session for use in route handlers."""
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(
    token: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
    session: SessionDep,
) -> User:
    """Resolve a JWT bearer token to a User, raising 401 if invalid."""
    from ex_libris.auth import decode_token

    username = decode_token(token.credentials)
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid or expired token")
    user = session.exec(select(User).where(User.username == username)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="User not found")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

