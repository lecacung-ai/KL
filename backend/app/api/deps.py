from collections.abc import Generator
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.dto.request.auth import TokenPayload
from app.entities.role import Role
from app.entities.user import User
from app.exceptions.app_exception import AppException
from app.exceptions.error_code import ErrorCode
from app.repositories.invalidated_token_repository import invalidated_token_repository

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)


def get_db() -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def get_current_user(session: SessionDep, token: TokenDep) -> User:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
        )
        token_data = TokenPayload(**payload)
    except (InvalidTokenError, ValidationError):
        raise AppException(ErrorCode.ACCESS_TOKEN_INVALID)

    # Reject refresh tokens from accessing protected resource endpoints
    if payload.get("token_type") == "refresh":
        raise AppException(
            ErrorCode.ACCESS_TOKEN_INVALID,
            detail="Cannot use a refresh token to access resource endpoints",
        )

    # Check if token has been revoked in the InvalidatedToken blacklist repository
    if token_data.jti and invalidated_token_repository.is_invalidated(session, token_data.jti):
        raise AppException(
            ErrorCode.INVALID_TOKEN, detail="Token has been revoked/invalidated"
        )

    user = session.get(User, token_data.sub)
    if not user:
        raise AppException(ErrorCode.USER_NOT_FOUND)
    if not user.is_active:
        raise AppException(ErrorCode.INACTIVE_USER)

    # Validate token_version: if user permissions, role, or credentials changed, reject old token
    token_ver = token_data.token_version if token_data.token_version is not None else 1
    user_ver = getattr(user, "token_version", 1) or 1
    if token_ver < user_ver:
        raise AppException(
            ErrorCode.INVALID_TOKEN,
            detail="Phiên đăng nhập đã bị thu hồi do thay đổi quyền hạn hoặc mật khẩu",
        )

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*required_roles: Role):
    """Dependency factory checking that current user has one of the required roles."""

    def role_checker(current_user: CurrentUser) -> User:
        if current_user.role not in required_roles and not (
            Role.ADMIN in required_roles and current_user.is_superuser
        ):
            raise AppException(
                ErrorCode.FORBIDDEN, detail="The user doesn't have enough privileges"
            )
        return current_user

    return role_checker


def require_permissions(*required_permissions: str):
    """Dependency factory checking whether user has all required permissions."""

    def permission_checker(current_user: CurrentUser, token: TokenDep) -> User:
        # Admin has all permissions
        if current_user.is_admin:
            return current_user

        try:
            payload = jwt.decode(
                token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
            )
            token_scopes = set(payload.get("scope", "").split())
        except Exception:
            token_scopes = set()

        for perm in required_permissions:
            if perm not in token_scopes:
                raise AppException(
                    ErrorCode.FORBIDDEN,
                    detail=f"Permission denied: Missing required permission '{perm}'",
                )
        return current_user

    return permission_checker


def require_roles(*required_roles: str):
    """Dependency factory checking whether user possesses one of the required roles."""

    def role_checker(current_user: CurrentUser, token: TokenDep) -> User:
        if current_user.is_admin:
            return current_user

        try:
            payload = jwt.decode(
                token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
            )
            token_scopes = set(payload.get("scope", "").split())
        except Exception:
            token_scopes = set()

        matched = any(
            f"ROLE_{r}" in token_scopes or r in token_scopes for r in required_roles
        )
        if not matched:
            raise AppException(
                ErrorCode.FORBIDDEN,
                detail=f"Role denied: Requires one of {list(required_roles)}",
            )
        return current_user

    return role_checker


def get_current_active_superuser(current_user: CurrentUser) -> User:
    if current_user.role != Role.ADMIN and not current_user.is_superuser:
        raise AppException(
            ErrorCode.FORBIDDEN, detail="The user doesn't have enough privileges"
        )
    return current_user


# Authorization dependency aliases
has_authority = require_permissions
hasAuthority = require_permissions
has_role = require_roles
hasRole = require_roles
