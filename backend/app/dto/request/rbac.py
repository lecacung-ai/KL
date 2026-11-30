"""RBAC DTO schemas for Role and Permission management."""

import uuid
from sqlmodel import SQLModel


class PermissionCreate(SQLModel):
    name: str
    description: str | None = None


class PermissionResponse(SQLModel):
    name: str
    description: str | None = None


class RoleCreate(SQLModel):
    name: str
    description: str | None = None
    permissions: list[str] = []


class RoleResponse(SQLModel):
    name: str
    description: str | None = None
    permissions: list[str] = []


class AssignRoleRequest(SQLModel):
    user_id: uuid.UUID
    role_name: str


__all__ = [
    "AssignRoleRequest",
    "PermissionCreate",
    "PermissionResponse",
    "RoleCreate",
    "RoleResponse",
]
