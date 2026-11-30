from datetime import UTC, datetime, timedelta
from typing import Any
import uuid

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pwdlib.hashers.bcrypt import BcryptHasher
from jwt.exceptions import InvalidTokenError

from app.core.config import settings
from app.entities.role import Role

password_hash = PasswordHash(
    (
        Argon2Hasher(),
        BcryptHasher(),
    )
)


ALGORITHM = "HS256"


def create_access_token(
    subject: str | Any,
    expires_delta: timedelta,
    role: str | Role = Role.USER,
    scope: str | None = None,
    token_version: int = 1,
) -> str:
    """Create signed JWT access token containing subject, scope (e.g. ROLE_ADMIN), token_version, and unique jti."""
    expire = datetime.now(UTC) + expires_delta
    role_str = role.value if hasattr(role, "value") else str(role)
    scope_str = scope if scope is not None else f"ROLE_{role_str}"
    jti = str(uuid.uuid4())
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "scope": scope_str,
        "jti": jti,
        "token_version": token_version,
        "token_type": "access",
    }
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def create_refresh_token(
    subject: str | Any,
    expires_delta: timedelta | None = None,
    token_version: int = 1,
) -> str:
    """Create signed JWT refresh token compliant with RFC 6749 standard.
    - Long-lived (e.g. 7 days)
    - Has unique jti for rotation & blacklisting
    - token_type: 'refresh' (cannot be used directly to access protected APIs)
    - Bound to token_version to immediately revoke on password/role change
    """
    if expires_delta is None:
        expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    expire = datetime.now(UTC) + expires_delta
    jti = str(uuid.uuid4())
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "jti": jti,
        "token_version": token_version,
        "token_type": "refresh",
        "iat": datetime.now(UTC),
    }
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)


def verify_password(
    plain_password: str, hashed_password: str
) -> tuple[bool, str | None]:
    return password_hash.verify_and_update(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return password_hash.hash(password)


def generate_password_reset_token(email: str) -> str:
    delta = timedelta(hours=settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS)
    now = datetime.now(UTC)
    expires = now + delta
    return jwt.encode(
        {"exp": expires.timestamp(), "nbf": now, "sub": email},
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )


def verify_password_reset_token(token: str) -> str | None:
    try:
        decoded_token = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[ALGORITHM]
        )
        return str(decoded_token["sub"])
    except InvalidTokenError:
        return None
