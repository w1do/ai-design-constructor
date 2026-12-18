import hashlib
import secrets
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import jwt

from app.core.db import utc_now
from app.core.errors import AppError, ErrorCode
from app.core.settings import SecuritySettings


def generate_opaque_token(byte_count: int = 32) -> str:
    return secrets.token_urlsafe(byte_count)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class TokenService:
    def __init__(self, settings: SecuritySettings) -> None:
        self._settings = settings

    def create_access_token(self, user_id: UUID) -> tuple[str, datetime]:
        issued_at = utc_now()
        expires_at = issued_at + timedelta(seconds=self._settings.access_token_ttl_seconds)
        payload = {
            "sub": str(user_id),
            "type": "access",
            "jti": uuid4().hex,
            "iat": int(issued_at.timestamp()),
            "exp": int(expires_at.timestamp()),
            "iss": self._settings.jwt_issuer,
            "aud": self._settings.jwt_audience,
        }
        token = jwt.encode(
            payload,
            self._settings.secret_key.get_secret_value(),
            algorithm="HS256",
        )
        return str(token), expires_at

    def decode_access_token(self, token: str) -> UUID:
        try:
            payload = jwt.decode(
                token,
                self._settings.secret_key.get_secret_value(),
                algorithms=["HS256"],
                audience=self._settings.jwt_audience,
                issuer=self._settings.jwt_issuer,
                options={"require": ["exp", "iat", "sub", "type", "iss", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise AppError(
                ErrorCode.UNAUTHORIZED, "Некорректный или истёкший токен доступа"
            ) from exc
        if payload.get("type") != "access":
            raise AppError(ErrorCode.UNAUTHORIZED, "Некорректный тип токена")
        subject = payload.get("sub")
        try:
            return UUID(str(subject))
        except (ValueError, TypeError) as exc:
            raise AppError(ErrorCode.UNAUTHORIZED, "Некорректный токен доступа") from exc

    def refresh_expires_at(self) -> datetime:
        return utc_now() + timedelta(seconds=self._settings.refresh_token_ttl_seconds)
