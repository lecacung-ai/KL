"""HTTP controller for Role and Permission RBAC endpoints."""

from typing import Any

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.api.deps import SessionDep, get_current_active_superuser
from app.dto.request.rbac import (
    AssignRoleRequest,
    PermissionCreate,
    PermissionResponse,
    RoleCreate,
    RoleResponse,
)
from app.dto.response.common import Message
from app.entities.permission import (
    Permission,
    RoleEntity,
    RolePermissionLink,
    UserRoleLink,
)
from app.entities.user import User
from app.exceptions.app_exception import AppException
from app.exceptions.error_code import ErrorCode

router = APIRouter(prefix="/rbac", tags=["rbac"])


@router.get(
    "/permissions",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=list[PermissionResponse],
)
def list_permissions(session: SessionDep) -> Any:
    """List all available granular permissions."""
    permissions = session.exec(select(Permission)).all()
    return [
        PermissionResponse(name=p.name, description=p.description)
        for p in permissions
    ]


@router.post(
    "/permissions",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=PermissionResponse,
)
def create_permission(session: SessionDep, request: PermissionCreate) -> Any:
    """Create a new granular permission (Admin only)."""
    existing = session.get(Permission, request.name)
    if existing:
        raise AppException(
            ErrorCode.BAD_REQUEST, detail=f"Permission '{request.name}' already exists"
        )
    perm = Permission(name=request.name, description=request.description)
    session.add(perm)
    session.commit()
    session.refresh(perm)
    return PermissionResponse(name=perm.name, description=perm.description)


@router.get(
    "/roles",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=list[RoleResponse],
)
def list_roles(session: SessionDep) -> Any:
    """List all roles and their Many-to-Many linked permissions."""
    roles = session.exec(select(RoleEntity)).all()
    results = []
    for r in roles:
        perm_names = [p.name for p in r.permissions]
        results.append(
            RoleResponse(name=r.name, description=r.description, permissions=perm_names)
        )
    return results


@router.post(
    "/roles",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=RoleResponse,
)
def create_role(session: SessionDep, request: RoleCreate) -> Any:
    """Create a new role and bind permissions via RolePermissionLink (Many-to-Many)."""
    existing = session.get(RoleEntity, request.name)
    if existing:
        raise AppException(
            ErrorCode.BAD_REQUEST, detail=f"Role '{request.name}' already exists"
        )
    role = RoleEntity(name=request.name, description=request.description)
    session.add(role)
    session.commit()

    # Link permissions via Many-to-Many link table
    assigned_perms = []
    for perm_name in request.permissions:
        perm = session.get(Permission, perm_name)
        if perm:
            link = RolePermissionLink(role_name=role.name, permission_name=perm.name)
            session.add(link)
            assigned_perms.append(perm.name)
    session.commit()

    return RoleResponse(
        name=role.name, description=role.description, permissions=assigned_perms
    )


@router.post(
    "/assign-role",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=Message,
)
def assign_role(session: SessionDep, request: AssignRoleRequest) -> Any:
    """Assign a role to a user via UserRoleLink (Many-to-Many) and bump token_version."""
    user = session.get(User, request.user_id)
    if not user:
        raise AppException(ErrorCode.USER_NOT_FOUND)
    role = session.get(RoleEntity, request.role_name)
    if not role:
        raise AppException(
            ErrorCode.RESOURCE_NOT_FOUND,
            detail=f"Role '{request.role_name}' does not exist",
        )

    link = session.get(UserRoleLink, (user.id, role.name))
    if not link:
        new_link = UserRoleLink(user_id=user.id, role_name=role.name)
        session.add(new_link)
        user.token_version = (getattr(user, "token_version", 1) or 1) + 1
        session.add(user)
        session.commit()

    return Message(
        message=f"Successfully assigned role '{role.name}' to user '{user.email}'"
    )


@router.post(
    "/revoke-role",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=Message,
)
def revoke_role(session: SessionDep, request: AssignRoleRequest) -> Any:
    """Revoke a role from a user (demotion) and immediately invalidate existing active tokens."""
    user = session.get(User, request.user_id)
    if not user:
        raise AppException(ErrorCode.USER_NOT_FOUND)
    role = session.get(RoleEntity, request.role_name)
    if not role:
        raise AppException(
            ErrorCode.RESOURCE_NOT_FOUND,
            detail=f"Role '{request.role_name}' does not exist",
        )

    link = session.get(UserRoleLink, (user.id, role.name))
    if link:
        session.delete(link)
        user.token_version = (getattr(user, "token_version", 1) or 1) + 1
        session.add(user)
        session.commit()

    return Message(
        message=f"Successfully revoked role '{role.name}' from user '{user.email}' and invalidated active sessions"
    )
