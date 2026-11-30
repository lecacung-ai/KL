"""Custom domain validation annotations and constraint validators."""

from datetime import date, datetime
import re
from typing import Annotated, Any

from pydantic import AfterValidator


# ============================================================================
# 1. Strong Password Constraint (@StrongPassword / @PasswordConstraint)
# ============================================================================

def validate_strong_password(value: str) -> str:
    """Validate password meets enterprise complexity rules:
    - At least 8 characters
    - At least one uppercase letter (A-Z)
    - At least one lowercase letter (a-z)
    - At least one digit (0-9)
    - At least one special character (@$!%*?&#^_-.)
    """
    if len(value) < 8:
        raise ValueError("Mật khẩu phải chứa ít nhất 8 ký tự")
    if not re.search(r"[A-Z]", value):
        raise ValueError("Mật khẩu phải chứa ít nhất một chữ cái in hoa (A-Z)")
    if not re.search(r"[a-z]", value):
        raise ValueError("Mật khẩu phải chứa ít nhất một chữ cái thường (a-z)")
    if not re.search(r"[0-9]", value):
        raise ValueError("Mật khẩu phải chứa ít nhất một chữ số (0-9)")
    if not re.search(r"[@$!%*?&#^_\-\.]", value):
        raise ValueError("Mật khẩu phải chứa ít nhất một ký tự đặc biệt (@$!%*?&#^_-.)")
    return value


StrongPassword = Annotated[str, AfterValidator(validate_strong_password)]


# ============================================================================
# 2. Date of Birth Constraint (@DobConstraint)
# ============================================================================

def validate_dob(value: date | datetime | str | None, min_age: int = 18) -> date | None:
    """Validate minimum age based on date of birth."""
    if value is None:
        return None
    if isinstance(value, str):
        try:
            parsed_date = datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("Ngày sinh phải theo định dạng YYYY-MM-DD")
    elif isinstance(value, datetime):
        parsed_date = value.date()
    else:
        parsed_date = value

    today = date.today()
    # Calculate precise age
    age = (
        today.year
        - parsed_date.year
        - ((today.month, today.day) < (parsed_date.month, parsed_date.day))
    )
    if age < min_age:
        raise ValueError(
            f"Người dùng phải đủ từ {min_age} tuổi trở lên (tuổi hiện tại: {age})"
        )
    if parsed_date > today:
        raise ValueError("Ngày sinh không thể là ngày trong tương lai")
    return parsed_date


def DobConstraint(min_age: int = 18) -> Any:
    """Custom annotation factory validating minimum age based on date of birth."""
    return Annotated[date | None, AfterValidator(lambda v: validate_dob(v, min_age=min_age))]


# Pre-configured ready-to-use age annotations
MinAge18 = DobConstraint(min_age=18)
MinAge16 = DobConstraint(min_age=16)


# ============================================================================
# 3. Vietnamese Mobile Phone Constraint (@PhoneNumber)
# ============================================================================

def validate_vietnamese_phone(value: str | None) -> str | None:
    """Validate and normalize Vietnamese 10-digit mobile phone numbers."""
    if value is None or not value.strip():
        return None
    cleaned = re.sub(r"[\s\-\.]", "", value.strip())
    # Normalize +84 or 84 to 0
    if cleaned.startswith("+84"):
        cleaned = "0" + cleaned[3:]
    elif cleaned.startswith("84") and len(cleaned) == 11:
        cleaned = "0" + cleaned[2:]

    pattern = r"^(03|05|07|08|09)[0-9]{8}$"
    if not re.match(pattern, cleaned):
        raise ValueError(
            "Số điện thoại không hợp lệ (phải gồm 10 số thuộc các đầu mạng Việt Nam: 03, 05, 07, 08, 09)"
        )
    return cleaned


VietnamesePhone = Annotated[str | None, AfterValidator(validate_vietnamese_phone)]


# ============================================================================
# 4. Full Name Constraint (@FullName)
# ============================================================================

def validate_full_name(value: str | None) -> str | None:
    """Validate full name: cleans whitespace, forbids digits/symbols, ensures at least 2 words."""
    if value is None or not value.strip():
        return None
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < 2:
        raise ValueError("Họ và tên phải có ít nhất 2 ký tự")
    if re.search(r"[0-9]", cleaned):
        raise ValueError("Họ và tên không được chứa chữ số")
    if re.search(r"[!@#$%^&*()_+=\[\]{};':\"\\|,.<>/?]", cleaned):
        raise ValueError("Họ và tên không được chứa ký tự đặc biệt")
    words = cleaned.split()
    if len(words) < 2:
        raise ValueError("Vui lòng nhập đầy đủ cả Họ và Tên (ít nhất 2 từ)")
    return cleaned


FullName = Annotated[str | None, AfterValidator(validate_full_name)]


__all__ = [
    "DobConstraint",
    "FullName",
    "MinAge16",
    "MinAge18",
    "StrongPassword",
    "VietnamesePhone",
    "validate_dob",
    "validate_full_name",
    "validate_strong_password",
    "validate_vietnamese_phone",
]
