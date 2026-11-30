"""Authentication application service handling tokens, user verification, and security policies."""

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi.responses import HTMLResponse
from sqlmodel import Session, select

from app.core import security
from app.core.config import settings
from app.core.security import (
    generate_password_reset_token,
    get_password_hash,
    verify_password,
    verify_password_reset_token,
)
from app.dto.request.auth import IntrospectResponse
from app.dto.request.user import NewPassword
from app.dto.response.common import Message, Token
from app.entities.user import User
from app.exceptions.app_exception import AppException
from app.exceptions.error_code import ErrorCode
from app.repositories.invalidated_token_repository import (
    InvalidatedTokenRepository,
    invalidated_token_repository,
)
from app.repositories.user_repository import UserRepository, user_repository
from app.services.email_service import generate_reset_password_email, send_email

DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


class AuthService:
    """Service handling authentication, password recovery, and token management."""

    def __init__(self, repository: UserRepository = user_repository) -> None:
        self.repository = repository

    def authenticate_user(self, session: Session, email: str, password: str) -> User:
        """Authenticate user with email and password, throwing AppException if invalid."""
        user = self.repository.get_by_email(session, email)
        if not user:
            verify_password(password, DUMMY_HASH)
            raise AppException(ErrorCode.INVALID_CREDENTIALS)

        verified, updated_hash = verify_password(password, user.hashed_password)
        if not verified:
            raise AppException(ErrorCode.INVALID_CREDENTIALS)

        if updated_hash:
            user.hashed_password = updated_hash
            self.repository.save(session, user)

        if not user.is_active:
            raise AppException(ErrorCode.INACTIVE_USER)

        return user

    def build_scope(self, session: Session, user: User) -> str:
        """Build space-separated scope containing all assigned roles and granular permissions."""
        scopes: set[str] = set()

        # 1. Add primary role
        if user.role:
            scopes.add(f"ROLE_{user.role.value}")
        if user.is_superuser:
            scopes.add("ROLE_ADMIN")

        # 2. Add Many-to-Many assigned roles & permissions from DB
        try:
            from app.entities.permission import RoleEntity, UserRoleLink

            user_roles = session.exec(
                select(RoleEntity).join(UserRoleLink).where(UserRoleLink.user_id == user.id)
            ).all()
            for r in user_roles:
                scopes.add(f"ROLE_{r.name}")
                for p in r.permissions:
                    scopes.add(p.name)
        except Exception:
            pass

        # 3. Add default standard permissions if DB links not yet seeded
        if "ROLE_ADMIN" in scopes:
            scopes.update([
                "USER_READ", "USER_CREATE", "USER_UPDATE", "USER_DELETE",
                "DATASET_READ", "DATASET_UPLOAD", "DATASET_DELETE",
                "ANALYTICS_EXECUTE", "REPORT_EXPORT", "ADMIN_ACCESS"
            ])
        else:
            scopes.update([
                "DATASET_READ", "DATASET_UPLOAD", "ANALYTICS_EXECUTE", "REPORT_EXPORT"
            ])

        return " ".join(sorted(scopes))

    def login(self, session: Session, username: str, password: str) -> Token:
        """Authenticate user credentials and generate signed access token and refresh token."""
        user = self.authenticate_user(session, username, password)
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        scope_str = self.build_scope(session, user)
        token_ver = getattr(user, "token_version", 1) or 1
        access_token = security.create_access_token(
            user.id,
            expires_delta=access_token_expires,
            role=user.role,
            scope=scope_str,
            token_version=token_ver,
        )
        refresh_token = security.create_refresh_token(
            user.id,
            token_version=token_ver,
        )
        return Token(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=int(access_token_expires.total_seconds()),
            scope=scope_str,
        )

    def refresh_token(self, session: Session, token_str: str) -> Token:
        """Refresh an expired token and return a new token pair.
        - Verifies signature and refreshable window
        - Checks if token is already in Blacklist
        - Invalidates old token (Refresh Token Rotation - RFC 6819)
        - Verifies user status and token_version
        - Issues new Access Token and new Refresh Token
        """
        if not token_str:
            raise AppException(ErrorCode.INVALID_TOKEN, detail="Token is required for refresh")

        try:
            # Decode signature without rejecting expired access tokens within grace window
            payload = jwt.decode(
                token_str,
                settings.SECRET_KEY,
                algorithms=[security.ALGORITHM],
                options={"verify_signature": True, "verify_exp": False},
            )
        except Exception:
            raise AppException(ErrorCode.INVALID_TOKEN, detail="Invalid token signature")

        jti = payload.get("jti")
        sub = payload.get("sub")
        token_ver = payload.get("token_version", 1)
        token_type = payload.get("token_type", "access")

        if not sub:
            raise AppException(ErrorCode.INVALID_TOKEN, detail="Token has no subject")

        # 1. Replay attack check: If token is already blacklisted, reject immediately
        if jti and invalidated_token_repository.is_invalidated(session, jti):
            raise AppException(
                ErrorCode.INVALID_TOKEN,
                detail="Token has already been revoked or refreshed (Replay attack detected)",
            )

        # 2. Check refreshable lifetime
        now_ts = datetime.now(timezone.utc).timestamp()
        exp_ts = payload.get("exp") or 0
        iat_ts = payload.get("iat") or (exp_ts - settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
        max_refresh_ts = iat_ts + (settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600)

        if token_type == "refresh" and exp_ts and now_ts > exp_ts:
            raise AppException(ErrorCode.INVALID_TOKEN, detail="Refresh token has expired, please log in again")
        elif now_ts > max_refresh_ts:
            raise AppException(ErrorCode.INVALID_TOKEN, detail="Refresh window has expired, please log in again")

        # 3. Invalidate old token (Rotation)
        if jti:
            expiry_dt = (
                datetime.fromtimestamp(max_refresh_ts, tz=timezone.utc)
                if max_refresh_ts
                else datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
            )
            invalidated_token_repository.invalidate(session, jti, expiry_dt)

        # 4. Check user status & token_version
        user = session.get(User, sub)
        if not user:
            raise AppException(ErrorCode.USER_NOT_FOUND)
        if not user.is_active:
            raise AppException(ErrorCode.INACTIVE_USER)

        user_token_ver = getattr(user, "token_version", 1) or 1
        if token_ver < user_token_ver:
            raise AppException(
                ErrorCode.INVALID_TOKEN,
                detail="Phiên đăng nhập đã bị thu hồi do thay đổi quyền hạn hoặc mật khẩu",
            )

        # 5. Issue new access token + refresh token
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        scope_str = self.build_scope(session, user)
        new_access_token = security.create_access_token(
            user.id,
            expires_delta=access_token_expires,
            role=user.role,
            scope=scope_str,
            token_version=user_token_ver,
        )
        new_refresh_token = security.create_refresh_token(
            user.id,
            token_version=user_token_ver,
        )

        return Token(
            access_token=new_access_token,
            refresh_token=new_refresh_token,
            expires_in=int(access_token_expires.total_seconds()),
            scope=scope_str,
        )

    def introspect(self, session: Session, token: str) -> IntrospectResponse:
        """Introspect a token to verify validity, check blacklist status, and return scope (RFC 7662)."""
        try:
            payload = jwt.decode(
                token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
            )
            jti = payload.get("jti")
            sub = payload.get("sub")
            token_ver = payload.get("token_version", 1)

            if jti and invalidated_token_repository.is_invalidated(session, jti):
                return IntrospectResponse(valid=False, scope=None)

            if sub:
                user = session.get(User, sub)
                if not user or not user.is_active:
                    return IntrospectResponse(valid=False, scope=None)
                if token_ver < (getattr(user, "token_version", 1) or 1):
                    return IntrospectResponse(valid=False, scope=None)

            return IntrospectResponse(
                valid=True,
                scope=payload.get("scope")
            )
        except Exception:
            return IntrospectResponse(valid=False, scope=None)

    def logout(self, session: Session, token: str) -> Message:
        """Revoke a token by registering its jti in the InvalidatedToken blacklist."""
        try:
            payload = jwt.decode(
                token, settings.SECRET_KEY, algorithms=[security.ALGORITHM]
            )
            jti = payload.get("jti")
            exp = payload.get("exp")
            if jti:
                expiry_dt = (
                    datetime.fromtimestamp(exp, tz=timezone.utc)
                    if exp
                    else datetime.now(timezone.utc) + timedelta(days=8)
                )
                invalidated_token_repository.invalidate(session, jti, expiry_dt)
        except Exception:
            pass
        return Message(message="Successfully logged out and token invalidated")

    def logout_all(self, session: Session, user: User) -> Message:
        """Revoke all active sessions across all devices by incrementing token_version."""
        user.token_version = (getattr(user, "token_version", 1) or 1) + 1
        self.repository.save(session, user)
        return Message(message="Successfully logged out of all devices")

    def recover_password(self, session: Session, email: str) -> Message:
        """Send a password recovery email if the user exists."""
        user = self.repository.get_by_email(session, email)
        if user:
            password_reset_token = generate_password_reset_token(email=email)
            email_data = generate_reset_password_email(
                email_to=user.email, email=email, token=password_reset_token
            )
            send_email(
                email_to=user.email,
                subject=email_data.subject,
                html_content=email_data.html_content,
            )
        return Message(
            message="If that email is registered, we sent a password recovery link"
        )

    def reset_password(self, session: Session, body: NewPassword) -> Message:
        """Reset user password using token."""
        email = verify_password_reset_token(token=body.token)
        if not email:
            raise AppException(ErrorCode.INVALID_TOKEN)

        user = self.repository.get_by_email(session, email)
        if not user:
            raise AppException(ErrorCode.INVALID_TOKEN)
        if not user.is_active:
            raise AppException(ErrorCode.INACTIVE_USER)

        user.hashed_password = get_password_hash(body.new_password)
        user.token_version = (getattr(user, "token_version", 1) or 1) + 1
        self.repository.save(session, user)
        return Message(message="Password updated successfully")

    def recover_password_html_content(self, session: Session, email: str) -> HTMLResponse:
        """Generate HTML preview for password recovery email (superuser only)."""
        user = self.repository.get_by_email(session, email)
        if not user:
            raise AppException(
                ErrorCode.USER_NOT_FOUND,
                detail="The user with this username does not exist in the system.",
            )

        password_reset_token = generate_password_reset_token(email=email)
        email_data = generate_reset_password_email(
            email_to=user.email, email=email, token=password_reset_token
        )
        return HTMLResponse(
            content=email_data.html_content, headers={"subject:": email_data.subject}
        )


auth_service = AuthService()
