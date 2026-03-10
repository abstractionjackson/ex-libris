"""Authentication utilities — password hashing and JWT tokens."""

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt

# Secret key for signing JWTs. Set EX_LIBRIS_SECRET_KEY in production.
_SECRET_KEY: str = os.environ.get(
    "EX_LIBRIS_SECRET_KEY",
    secrets.token_hex(32),  # random per process in dev — set env var in prod
)
_ALGORITHM = "HS256"
_TOKEN_EXPIRE_HOURS = 24


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    """Return True if password matches the bcrypt hash."""
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(username: str) -> str:
    """Create a signed JWT for the given username, valid for 24 hours."""
    payload = {
        "sub": username,
        "exp": datetime.now(timezone.utc) + timedelta(hours=_TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, _SECRET_KEY, algorithm=_ALGORITHM)


def decode_token(token: str) -> Optional[str]:
    """Decode a JWT and return the username, or None if invalid/expired."""
    try:
        data = jwt.decode(token, _SECRET_KEY, algorithms=[_ALGORITHM])
        return str(data["sub"])
    except (jwt.PyJWTError, KeyError):
        return None
