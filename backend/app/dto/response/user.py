"""User response DTOs."""

from datetime import date, datetime
import uuid

from pydantic import EmailStr
from sqlmodel import Field, SQLModel

from app.entities.role import Role


class UserPublic(SQLModel):
    email: EmailStr = Field(max_length=255)
    is_active: bool = True
    role: Role = Role.USER
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)
    phone_number: str | None = Field(default=None, max_length=20)
    dob: date | None = None
    token_version: int = 1
    id: uuid.UUID
    created_at: datetime | None = None


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


__all__ = ["UserPublic", "UsersPublic"]
