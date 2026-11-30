"""User role enumeration definition."""

from enum import Enum


class Role(str, Enum):
    """User authorization roles matching enterprise RBAC standards."""

    ADMIN = "ADMIN"
    USER = "USER"


__all__ = ["Role"]
