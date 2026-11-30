"""Shared response DTOs."""

from sqlmodel import SQLModel


class Message(SQLModel):
    message: str


class AuthenticationResponse(SQLModel):
    """Standard authentication response DTO."""

    token: str
    authenticated: bool = True
    refresh_token: str | None = None


class Token(SQLModel):
    """OAuth2 compatible Token response DTO."""

    access_token: str
    token_type: str = "bearer"
    refresh_token: str | None = None
    expires_in: int | None = None
    scope: str | None = None

    @property
    def token(self) -> str:
        """Alias for access token compatibility."""
        return self.access_token


__all__ = ["AuthenticationResponse", "Message", "Token"]
