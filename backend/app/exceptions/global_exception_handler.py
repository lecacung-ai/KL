"""Global FastAPI exception handlers with advanced customizable HTTP status codes."""

from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.exc import IntegrityError

from app.dto.response.error import ErrorResponse
from app.exceptions.app_exception import AppException
from app.exceptions.error_code import ErrorCode

logger = logging.getLogger(__name__)


def _error_body(
    code: ErrorCode,
    detail: Any | None = None,
    status: int | None = None,
    request: Request | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    effective_status = status if status is not None else code.http_status
    now_iso = datetime.now(timezone.utc).isoformat()
    path = str(request.url.path) if request else None

    return ErrorResponse(
        code=code.code,
        message=code.message,
        status=effective_status,
        detail=code.message if detail is None else detail,
        timestamp=now_iso,
        path=path,
        extra=extra if extra else None,
    ).model_dump(exclude_none=True)


async def app_exception_handler(_request: Request, exc: AppException) -> JSONResponse:
    """Handle domain AppException supporting customizable HTTP status codes."""
    code = exc.error_code
    # Customizable HTTP status: uses exc.http_status (which can override code.http_status)
    status_code = exc.http_status
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(
            _error_body(
                code,
                detail=exc.detail,
                status=status_code,
                request=_request,
                extra=exc.extra,
            )
        ),
    )


async def http_exception_handler(
    _request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    code = ErrorCode.for_http_status(exc.status_code)
    return JSONResponse(
        status_code=exc.status_code,
        content=jsonable_encoder(
            _error_body(
                code,
                detail=exc.detail,
                status=exc.status_code,
                request=_request,
            )
        ),
        headers=exc.headers,
    )


async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Advanced validation handler formatting field-level errors clearly."""
    code = ErrorCode.UNPROCESSABLE_ENTITY

    formatted_errors = []
    for err in exc.errors():
        loc = [str(x) for x in err.get("loc", []) if x not in ("body", "query", "path")]
        field = ".".join(loc) or "body"
        msg = err.get("msg", "Invalid value")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        formatted_errors.append({
            "field": field,
            "message": msg,
            "msg": msg,
            "type": err.get("type", "validation_error"),
        })

    return JSONResponse(
        status_code=code.http_status,
        content=jsonable_encoder(
            _error_body(
                code,
                detail=formatted_errors,
                status=code.http_status,
                request=_request,
            )
        ),
    )


async def integrity_error_handler(
    _request: Request, exc: IntegrityError
) -> JSONResponse:
    """Handle database constraint violations.
    Catches concurrent duplicate key violations and returns HTTP 409 Conflict.
    """
    logger.warning("Database integrity violation caught: %s", getattr(exc, "orig", exc))
    orig_msg = str(getattr(exc, "orig", exc)).lower()

    if "unique" in orig_msg or "duplicate key" in orig_msg or "already exists" in orig_msg:
        code = ErrorCode.EMAIL_CONFLICT  # HTTP 409
        detail = "Dữ liệu hoặc tài khoản này đã tồn tại trong hệ thống (Duplicate entry)"
    elif "foreign key" in orig_msg:
        code = ErrorCode.BAD_REQUEST
        detail = "Dữ liệu tham chiếu không hợp lệ hoặc không tồn tại (Foreign key constraint violation)"
    else:
        code = ErrorCode.BAD_REQUEST
        detail = "Vi phạm ràng buộc toàn vẹn cơ sở dữ liệu"

    return JSONResponse(
        status_code=code.http_status,
        content=jsonable_encoder(
            _error_body(
                code,
                detail=detail,
                status=code.http_status,
                request=_request,
            )
        ),
    )


async def unhandled_exception_handler(
    _request: Request, exc: Exception
) -> JSONResponse:
    logger.error(
        "Unhandled application exception",
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    code = ErrorCode.INTERNAL_SERVER_ERROR
    return JSONResponse(
        status_code=code.http_status,
        content=jsonable_encoder(
            _error_body(
                code,
                detail="An unexpected internal server error occurred",
                status=code.http_status,
                request=_request,
            )
        ),
    )
