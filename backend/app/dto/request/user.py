"""Request DTOs for user account workflows with custom validation annotations."""

from pydantic import EmailStr
from sqlmodel import Field, SQLModel

from app.core.validators import (
    DobConstraint,
    FullName,
    MinAge18,
    StrongPassword,
    VietnamesePhone,
)
from app.entities.role import Role


class UserCreate(SQLModel):
    email: EmailStr = Field(max_length=255)
    is_active: bool = True
    role: Role = Field(default=Role.USER)
    is_superuser: bool = False
    full_name: FullName = Field(default=None, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    phone_number: VietnamesePhone = Field(default=None, max_length=20)
    dob: MinAge18 = Field(default=None)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: StrongPassword = Field(max_length=128)
    full_name: FullName = Field(default=None, max_length=255)
    phone_number: VietnamesePhone = Field(default=None, max_length=20)
    dob: MinAge18 = Field(default=None)


class UserUpdate(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    role: Role | None = None
    is_superuser: bool | None = None
    full_name: FullName = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    phone_number: VietnamesePhone = Field(default=None, max_length=20)
    dob: MinAge18 = Field(default=None)


class UserUpdateMe(SQLModel):
    full_name: FullName = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)
    phone_number: VietnamesePhone = Field(default=None, max_length=20)
    dob: MinAge18 = Field(default=None)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: StrongPassword = Field(max_length=128)


class NewPassword(SQLModel):
    token: str
    new_password: StrongPassword = Field(max_length=128)


__all__ = [
    "NewPassword",
    "UpdatePassword",
    "UserCreate",
    "UserRegister",
    "UserUpdate",
    "UserUpdateMe",
]
