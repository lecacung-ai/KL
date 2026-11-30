"""Standard API error response DTO with enterprise tracking attributes."""

from typing import Any

from sqlmodel import SQLModel


class ErrorResponse(SQLModel):
    code: str
    message: str
    detail: Any = None
    status: int | None = None
    timestamp: str | None = None
    path: str | None = None
    extra: dict[str, Any] | None = None


__all__ = ["ErrorResponse"]
