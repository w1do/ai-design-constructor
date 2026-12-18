import hmac
import secrets

from fastapi import Request

from app.core.errors import AppError, ErrorCode
from app.core.settings import Settings


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def csrf_matches(cookie_token: str | None, header_token: str | None) -> bool:
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token.encode("utf-8"), header_token.encode("utf-8"))


async def verify_csrf(request: Request) -> None:
    settings: Settings = request.app.state.settings
    cookie_token = request.cookies.get(settings.security.csrf_cookie_name)
    header_token = request.headers.get(settings.security.csrf_header_name)
    if not csrf_matches(cookie_token, header_token):
        raise AppError(ErrorCode.CSRF_FAILED, "Не пройдена проверка CSRF")
