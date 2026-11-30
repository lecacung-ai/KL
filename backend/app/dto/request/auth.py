"""Authentication request and response payloads matching enterprise standards."""

from sqlmodel import SQLModel


class TokenPayload(SQLModel):
    """Payload decoded from signed JWT access token."""

    sub: str | None = None
    scope: str | None = None
    jti: str | None = None
    exp: int | None = None
    token_version: int = 1
    token_type: str | None = "access"


class RefreshRequest(SQLModel):
    """Request payload for token refresh compliant with RFC 6749."""

    token: str | None = None
    refresh_token: str | None = None
    grant_type: str | None = "refresh_token"

    @property
    def raw_token(self) -> str:
        """Extract token supporting both 'token' and standard 'refresh_token' parameters."""
        return (self.token or self.refresh_token or "").strip()


class IntrospectRequest(SQLModel):
    """Request payload for token introspection (RFC 7662)."""

    token: str


class IntrospectResponse(SQLModel):
    """Response payload for token introspection."""

    valid: bool
    scope: str | None = None


class LogoutRequest(SQLModel):
    """Request payload for token revocation / logout."""

    token: str | None = None


__all__ = [
    "IntrospectRequest",
    "IntrospectResponse",
    "LogoutRequest",
    "RefreshRequest",
    "TokenPayload",
]
