"""Authentication API routes — setup, login, current user."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlmodel import Session, select

from ex_libris.api.deps import SessionDep
from ex_libris.auth import create_token, hash_password, verify_password
from ex_libris.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

_bearer = HTTPBearer()


class SetupRequest(BaseModel):
    """Payload for first-run account creation."""

    username: str
    password: str


class LoginRequest(BaseModel):
    """Payload for login."""

    username: str
    password: str


class TokenResponse(BaseModel):
    """JWT token response."""

    access_token: str
    token_type: str = "bearer"


class UserRead(BaseModel):
    """Public user info."""

    id: int
    username: str


def _get_user(token: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
              session: SessionDep) -> User:
    """Dependency — resolve a JWT bearer token to a User row."""
    from ex_libris.auth import decode_token  # avoid circular at module level

    username = decode_token(token.credentials)
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    user = session.exec(select(User).where(User.username == username)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


CurrentUser = Annotated[User, Depends(_get_user)]


@router.get("/setup-required")
def setup_required(session: SessionDep) -> dict[str, bool]:
    """Return whether first-run setup is still needed (no users exist)."""
    needed = session.exec(select(User)).first() is None
    return {"setup_required": needed}


@router.post("/setup", status_code=status.HTTP_201_CREATED)
def setup(body: SetupRequest, session: SessionDep) -> TokenResponse:
    """Create the single admin user. Only works when no user exists."""
    if session.exec(select(User)).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Setup already complete. Use /auth/login.",
        )
    if not body.username.strip() or not body.password:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="Username and password are required.")
    user = User(username=body.username.strip(), hashed_password=hash_password(body.password))
    session.add(user)
    session.commit()
    return TokenResponse(access_token=create_token(user.username))


@router.post("/login")
def login(body: LoginRequest, session: SessionDep) -> TokenResponse:
    """Authenticate and return a JWT."""
    user = session.exec(select(User).where(User.username == body.username)).first()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Incorrect username or password.")
    return TokenResponse(access_token=create_token(user.username))


@router.get("/me")
def me(current_user: CurrentUser) -> UserRead:
    """Return info about the currently authenticated user."""
    return UserRead(id=current_user.id, username=current_user.username)
