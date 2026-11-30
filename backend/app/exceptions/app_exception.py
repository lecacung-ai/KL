"""Application-level exception carrying a stable error code and customizable HTTP status."""

from typing import Any

from app.exceptions.error_code import ErrorCode


class AppException(Exception):
    """Domain exception allowing customizable error code, message detail, and HTTP status."""

    def __init__(
        self,
        error_code: ErrorCode,
        detail: str | None = None,
        http_status: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        self.error_code = error_code
        self.detail = detail if detail is not None else error_code.message
        # Customizable HTTP status code: overrides default error_code.http_status if provided
        self.http_status = (
            http_status if http_status is not None else error_code.http_status
        )
        self.extra = extra or {}
        super().__init__(self.detail)
