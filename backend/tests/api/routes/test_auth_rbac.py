"""Comprehensive unit and integration test suite for authentication, authorization, and security features:
- Access Token and Refresh Token lifecycle
- Refresh Token Rotation and Replay Attack Prevention (RFC 6819)
- Token Invalidation and Blacklist Repository (RFC 7662 Introspection & Logout)
- Realtime Demotion and Token Version Revocation
- Custom Field Validation Annotations (@StrongPassword, @DobConstraint, @VietnamesePhone, @FullName)
- RBAC Many-to-Many Roles and Granular Permissions
- Database-Level Concurrency and Unique Constraints
"""

from datetime import date, datetime, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.core.validators import (
    DobConstraint,
    FullName,
    MinAge18,
    StrongPassword,
    VietnamesePhone,
    validate_dob,
    validate_full_name,
    validate_strong_password,
    validate_vietnamese_phone,
)
from app.dto.request.user import UserCreate, UserRegister
from app.entities.role import Role
from app.entities.user import User
from tests.utils.utils import random_email, random_lower_string


# ============================================================================
# 1. Custom Validation Annotations Unit Tests
# ============================================================================

def test_strong_password_validator_success():
    """Verify strong password meeting all criteria passes validation."""
    valid_pass = "Admin@12345"
    assert validate_strong_password(valid_pass) == valid_pass


def test_strong_password_validator_failures():
    """Verify weak passwords fail with clear error messages."""
    # Under 8 chars
    with pytest.raises(ValueError, match="ít nhất 8 ký tự"):
        validate_strong_password("Ad@1")

    # Missing uppercase
    with pytest.raises(ValueError, match="chữ cái in hoa"):
        validate_strong_password("admin@12345")

    # Missing lowercase
    with pytest.raises(ValueError, match="chữ cái thường"):
        validate_strong_password("ADMIN@12345")

    # Missing digit
    with pytest.raises(ValueError, match="chữ số"):
        validate_strong_password("Admin@Secret")

    # Missing special symbol
    with pytest.raises(ValueError, match="ký tự đặc biệt"):
        validate_strong_password("Admin123456")


def test_dob_constraint_validator():
    """Verify age calculation and minimum age boundary constraint."""
    # Valid: 25 years old
    dob_valid = date(date.today().year - 25, 1, 1)
    assert validate_dob(dob_valid, min_age=18) == dob_valid

    # Underage: 15 years old
    dob_underage = date(date.today().year - 15, 1, 1)
    with pytest.raises(ValueError, match="từ 18 tuổi trở lên"):
        validate_dob(dob_underage, min_age=18)

    # Future date
    dob_future = date(date.today().year + 1, 1, 1)
    with pytest.raises(ValueError, match="không thể là ngày trong tương lai"):
        validate_dob(dob_future, min_age=18)


def test_vietnamese_phone_validator():
    """Verify Vietnamese mobile phone number validation and prefix normalization."""
    # Standard 10 digits
    assert validate_vietnamese_phone("0912345678") == "0912345678"

    # International +84 prefix normalized to 0
    assert validate_vietnamese_phone("+84 987 654 321") == "0987654321"
    assert validate_vietnamese_phone("84912345678") == "0912345678"

    # Invalid prefixes (not 03, 05, 07, 08, 09)
    with pytest.raises(ValueError, match="không hợp lệ"):
        validate_vietnamese_phone("0123456789")

    # Non-digit characters
    with pytest.raises(ValueError, match="không hợp lệ"):
        validate_vietnamese_phone("091234ABCD")


def test_full_name_validator():
    """Verify full name whitespace cleaning, number/symbol checks, and multi-word constraint."""
    # Extra whitespace normalized
    assert validate_full_name("  Nguyen   Van   A  ") == "Nguyen Van A"

    # Single word rejected (must have at least First and Last name)
    with pytest.raises(ValueError, match="ít nhất 2 từ"):
        validate_full_name("Nguyen")

    # Contains numbers
    with pytest.raises(ValueError, match="không được chứa chữ số"):
        validate_full_name("Nguyen Van 123")


# ============================================================================
# 2. Token Pair Generation on Login (OAuth2 Standard)
# ============================================================================

def test_login_returns_token_pair_with_scope(client: TestClient) -> None:
    """Verify login returns both access_token and refresh_token with scope."""
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    r = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    assert r.status_code == 200
    data = r.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0
    assert "ROLE_ADMIN" in data.get("scope", "")


# ============================================================================
# 3. Refresh Token Flow & Token Rotation (RFC 6819)
# ============================================================================

def test_refresh_token_flow(client: TestClient) -> None:
    """Verify POST /login/refresh returns a fresh token pair."""
    # Step 1: Login to get initial tokens
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    login_res = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    assert login_res.status_code == 200
    tokens = login_res.json()
    initial_refresh_token = tokens["refresh_token"]

    # Step 2: Call /login/refresh using format {"token": ...}
    refresh_res = client.post(
        f"{settings.API_V1_STR}/login/refresh",
        json={"token": initial_refresh_token},
    )
    assert refresh_res.status_code == 200
    new_tokens = refresh_res.json()
    assert "access_token" in new_tokens
    assert "refresh_token" in new_tokens
    assert new_tokens["access_token"] != tokens["access_token"]


def test_refresh_token_rotation_prevents_replay_attack(client: TestClient) -> None:
    """Verify token rotation: used refresh token is blacklisted and cannot be reused."""
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    login_res = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    tokens = login_res.json()
    refresh_token = tokens["refresh_token"]

    # First refresh: Should succeed
    res1 = client.post(
        f"{settings.API_V1_STR}/login/refresh",
        json={"token": refresh_token},
    )
    assert res1.status_code == 200

    # Second refresh with SAME token: Should be rejected as Replay Attack
    res2 = client.post(
        f"{settings.API_V1_STR}/login/refresh",
        json={"token": refresh_token},
    )
    assert res2.status_code in [400, 401]


# ============================================================================
# 4. Token Blacklist & Introspection (RFC 7662)
# ============================================================================

def test_logout_and_blacklist_introspect(client: TestClient) -> None:
    """Verify logout registers token in blacklist and introspect returns valid=false."""
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    login_res = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    tokens = login_res.json()
    access_token = tokens["access_token"]

    # Introspect before logout: valid
    intro_before = client.post(
        f"{settings.API_V1_STR}/login/introspect",
        json={"token": access_token},
    )
    assert intro_before.status_code == 200
    assert intro_before.json()["valid"] is True

    # Logout
    logout_res = client.post(
        f"{settings.API_V1_STR}/login/logout",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert logout_res.status_code == 200

    # Introspect after logout: invalid (blacklisted)
    intro_after = client.post(
        f"{settings.API_V1_STR}/login/introspect",
        json={"token": access_token},
    )
    assert intro_after.status_code == 200
    assert intro_after.json()["valid"] is False

    # Calling protected endpoint with blacklisted token: rejected with 401
    call_res = client.post(
        f"{settings.API_V1_STR}/login/test-token",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert call_res.status_code == 401


# ============================================================================
# 5. Realtime Demotion via token_version & Logout-All
# ============================================================================

def test_logout_all_devices_revokes_token(client: TestClient) -> None:
    """Verify logout-all increments token_version and invalidates active tokens."""
    login_data = {
        "username": settings.FIRST_SUPERUSER,
        "password": settings.FIRST_SUPERUSER_PASSWORD,
    }
    login_res = client.post(f"{settings.API_V1_STR}/login/access-token", data=login_data)
    tokens = login_res.json()
    access_token = tokens["access_token"]

    # Logout all devices
    logout_all_res = client.post(
        f"{settings.API_V1_STR}/login/logout-all",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert logout_all_res.status_code == 200

    # Old token version should now be rejected on protected endpoints
    call_res = client.post(
        f"{settings.API_V1_STR}/login/test-token",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert call_res.status_code == 401


# ============================================================================
# 6. RBAC Many-to-Many & Granular Permission Endpoints
# ============================================================================

def test_rbac_endpoints(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    """Verify RBAC role and permission listings."""
    # List permissions
    r_perm = client.get(
        f"{settings.API_V1_STR}/rbac/permissions",
        headers=superuser_token_headers,
    )
    assert r_perm.status_code == 200
    perms = r_perm.json()
    assert isinstance(perms, list)
    assert any(p["name"] == "USER_READ" for p in perms)

    # List roles
    r_roles = client.get(
        f"{settings.API_V1_STR}/rbac/roles",
        headers=superuser_token_headers,
    )
    assert r_roles.status_code == 200
    roles = r_roles.json()
    assert isinstance(roles, list)
    assert any(r["name"] == "ADMIN" for r in roles)


# ============================================================================
# 7. Concurrency & Database-Level Unique Constraints
# ============================================================================

def test_database_level_unique_constraint_on_duplicate(client: TestClient) -> None:
    """Verify that database-level UNIQUE constraint catches duplicate registrations
    and returns a clean HTTP 409 Conflict without unhandled 500 exceptions.
    """
    email = f"concurrent_{random_lower_string()}@example.com"
    payload = {
        "email": email,
        "password": "Password@123",
        "full_name": "Concurrent Tester",
    }
    # First registration: succeeds
    res1 = client.post(f"{settings.API_V1_STR}/users/signup", json=payload)
    assert res1.status_code == 200

    # Second registration with identical email (simulating race condition)
    res2 = client.post(f"{settings.API_V1_STR}/users/signup", json=payload)
    assert res2.status_code in [400, 409]
    assert res2.json()["code"] in ["USER_002", "USER_003"]

    # Case-insensitive duplicate (e.g. UPPERCASE EMAIL)
    payload_upper = {
        "email": email.upper(),
        "password": "Password@123",
        "full_name": "Concurrent Tester",
    }
    res3 = client.post(f"{settings.API_V1_STR}/users/signup", json=payload_upper)
    assert res3.status_code in [400, 409]
