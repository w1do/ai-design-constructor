from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Any

from pydantic import ValidationError


class ErrorCode(StrEnum):
    VALIDATION_FAILED = "validation_failed"
    UNAUTHORIZED = "unauthorized"
    INVALID_CREDENTIALS = "invalid_credentials"
    INVALID_REFRESH_TOKEN = "invalid_refresh_token"
    CSRF_FAILED = "csrf_failed"
    FORBIDDEN = "forbidden"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    ALREADY_MEMBER = "already_member"
    LAST_ADMIN = "last_admin"
    INVITATION_EXPIRED = "invitation_expired"
    INVITATION_INVALID = "invitation_invalid"
    IDEMPOTENCY_CONFLICT = "idempotency_conflict"
    WORKSPACE_REQUIRED = "workspace_required"
    PLAN_REQUIRED = "plan_required"
    LIMIT_EXCEEDED = "limit_exceeded"
    PAYMENT_FAILED = "payment_failed"
    LLM_NOT_CONFIGURED = "llm_not_configured"
    LLM_UNAVAILABLE = "llm_unavailable"
    BUILD_FAILED = "build_failed"
    RATE_LIMITED = "rate_limited"
    PAYLOAD_TOO_LARGE = "payload_too_large"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    CONFIRMATION_REQUIRED = "confirmation_required"
    INTERNAL_ERROR = "internal_error"
    HTTP_ERROR = "http_error"


ERROR_STATUS: dict[ErrorCode, int] = {
    ErrorCode.VALIDATION_FAILED: 422,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.INVALID_CREDENTIALS: 401,
    ErrorCode.INVALID_REFRESH_TOKEN: 401,
    ErrorCode.CSRF_FAILED: 403,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.CONFLICT: 409,
    ErrorCode.ALREADY_MEMBER: 409,
    ErrorCode.LAST_ADMIN: 409,
    ErrorCode.INVITATION_EXPIRED: 410,
    ErrorCode.INVITATION_INVALID: 400,
    ErrorCode.IDEMPOTENCY_CONFLICT: 409,
    ErrorCode.WORKSPACE_REQUIRED: 400,
    ErrorCode.PLAN_REQUIRED: 402,
    ErrorCode.LIMIT_EXCEEDED: 402,
    ErrorCode.PAYMENT_FAILED: 502,
    ErrorCode.LLM_NOT_CONFIGURED: 503,
    ErrorCode.LLM_UNAVAILABLE: 502,
    ErrorCode.BUILD_FAILED: 422,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.PAYLOAD_TOO_LARGE: 413,
    ErrorCode.METHOD_NOT_ALLOWED: 405,
    ErrorCode.CONFIRMATION_REQUIRED: 409,
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.HTTP_ERROR: 500,
}


class AppError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        details: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details: dict[str, Any] = dict(details or {})
        self.headers: dict[str, str] = dict(headers or {})
        self.status_code = status_code if status_code is not None else ERROR_STATUS[code]


def error_payload(
    code: str,
    message: str,
    details: Mapping[str, Any] | None = None,
    trace_id: str = "",
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": dict(details or {}),
            "trace_id": trace_id,
        }
    }


def validation_details(errors: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "errors": [
            {
                "field": ".".join(str(part) for part in error.get("loc", ())),
                "message": str(error.get("msg", "")),
                "type": str(error.get("type", "")),
            }
            for error in errors
        ]
    }


def pydantic_validation_details(exc: ValidationError) -> dict[str, Any]:
    return validation_details([dict(error) for error in exc.errors()])
