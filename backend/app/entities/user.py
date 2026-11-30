"""User persistence entity."""

from typing import TYPE_CHECKING
import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, Relationship

from app.entities.base import UserBase, get_datetime_utc
from app.entities.permission import RoleEntity, UserRoleLink
from app.entities.role import Role

if TYPE_CHECKING:
    from app.entities.item import Item


class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    items: list["Item"] = Relationship(back_populates="owner", cascade_delete=True)

    # Many-to-Many relationship with roles and permissions
    assigned_roles: list[RoleEntity] = Relationship(
        back_populates="users", link_model=UserRoleLink
    )

    @property
    def is_admin(self) -> bool:
        """Check if user has admin privileges."""
        return (
            self.role == Role.ADMIN
            or self.is_superuser
            or any(getattr(r, "name", "") == "ADMIN" for r in (self.assigned_roles or []))
        )


__all__ = ["User"]
