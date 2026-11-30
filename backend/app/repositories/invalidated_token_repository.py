"""Repository layer for managing revoked / blacklisted JWT tokens."""

from datetime import datetime, timezone

from sqlmodel import Session, col, delete, select

from app.entities.invalidated_token import InvalidatedToken


class InvalidatedTokenRepository:
    """Handles persistence and lookups for invalidated JWT tokens (Token Blacklist)."""

    def is_invalidated(self, session: Session, jti: str) -> bool:
        """Check if token identifier jti is blacklisted."""
        if not jti:
            return False
        record = session.exec(
            select(InvalidatedToken).where(InvalidatedToken.id == jti)
        ).first()
        return record is not None

    def invalidate(
        self, session: Session, jti: str, expiry_time: datetime | None = None
    ) -> InvalidatedToken:
        """Persist a token jti into the blacklist until expiry_time."""
        if not expiry_time:
            # Default to 30 days if not provided
            expiry_time = datetime.now(timezone.utc)
        record = session.get(InvalidatedToken, jti)
        if not record:
            record = InvalidatedToken(id=jti, expiry_time=expiry_time)
            session.add(record)
            session.commit()
            session.refresh(record)
        return record

    def cleanup_expired(self, session: Session) -> int:
        """Delete tokens whose expiry time has passed to keep the table compact."""
        now = datetime.now(timezone.utc)
        statement = delete(InvalidatedToken).where(InvalidatedToken.expiry_time < now)
        result = session.exec(statement)
        session.commit()
        return getattr(result, "rowcount", 0)


invalidated_token_repository = InvalidatedTokenRepository()

__all__ = ["InvalidatedTokenRepository", "invalidated_token_repository"]
