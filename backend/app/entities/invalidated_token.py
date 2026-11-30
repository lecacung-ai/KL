"""Invalidated token entity for tracking revoked JWT IDs (jti)."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


class InvalidatedToken(SQLModel, table=True):
    """Stores revoked token identifiers (jti) to immediately invalidate tokens."""

    id: str = Field(primary_key=True, max_length=64)  # jti (UUID string)
    expiry_time: datetime = Field(
        sa_type=DateTime(timezone=True)  # type: ignore
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_type=DateTime(timezone=True)  # type: ignore
    )


__all__ = ["InvalidatedToken"]
