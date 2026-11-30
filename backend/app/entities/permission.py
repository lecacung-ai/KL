"""Role and Permission entities for Many-to-Many RBAC architecture."""

from typing import TYPE_CHECKING
import uuid

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.entities.user import User


class RolePermissionLink(SQLModel, table=True):
    """Join table linking Roles and Permissions (Many-to-Many, equivalent to @JoinTable in JPA)."""

    __tablename__ = "role_permissions"
    role_name: str = Field(foreign_key="roles.name", primary_key=True, max_length=50)
    permission_name: str = Field(foreign_key="permissions.name", primary_key=True, max_length=100)


class UserRoleLink(SQLModel, table=True):
    """Join table linking Users and Roles (Many-to-Many, equivalent to @JoinTable in JPA)."""

    __tablename__ = "user_roles"
    user_id: uuid.UUID = Field(foreign_key="user.id", primary_key=True)
    role_name: str = Field(foreign_key="roles.name", primary_key=True, max_length=50)


class Permission(SQLModel, table=True):
    """Granular permission entity representing an atomic action in the system."""

    __tablename__ = "permissions"
    name: str = Field(primary_key=True, max_length=100)  # e.g. "USER_CREATE", "DATASET_UPLOAD"
    description: str | None = Field(default=None, max_length=255)

    roles: list["RoleEntity"] = Relationship(
        back_populates="permissions", link_model=RolePermissionLink
    )


class RoleEntity(SQLModel, table=True):
    """Role entity grouping permissions together via Many-to-Many relationship."""

    __tablename__ = "roles"
    name: str = Field(primary_key=True, max_length=50)  # e.g. "ADMIN", "USER", "MANAGER"
    description: str | None = Field(default=None, max_length=255)

    permissions: list[Permission] = Relationship(
        back_populates="roles", link_model=RolePermissionLink
    )
    users: list["User"] = Relationship(
        back_populates="assigned_roles", link_model=UserRoleLink
    )


__all__ = [
    "Permission",
    "RoleEntity",
    "RolePermissionLink",
    "UserRoleLink",
]
