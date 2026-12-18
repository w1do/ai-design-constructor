from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import ActorContext, ActorKind, AuditEvent
from app.core.csrf import generate_csrf_token
from app.core.db import utc_now
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition, decode_cursor, encode_cursor
from app.core.tokens import generate_opaque_token, hash_token
from app.modules.identity.models import ApiKey, User
from app.modules.identity.repository import (
    ApiKeyRepository,
    RefreshTokenRepository,
    UserRepository,
)


@dataclass(frozen=True)
class AuthSession:
    user: User
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime
    csrf_token: str


class AuthService:
    def __init__(self, session: AsyncSession, container: Container) -> None:
        self._session = session
        self._container = container
        self._users = UserRepository(session)
        self._refresh_tokens = RefreshTokenRepository(session)

    async def register(self, *, email: str, password: str, display_name: str | None) -> None:
        normalized_email = email.strip().lower()
        password_hash = self._container.passwords.hash(password)
        existing = await self._users.get_by_email(normalized_email)
        if existing is not None:
            return
        name = self._display_name(normalized_email, display_name)
        user = await self._users.create(
            email=normalized_email,
            password_hash=password_hash,
            display_name=name,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=None,
                actor=ActorKind.ADMIN,
                user_id=user.id,
                action="auth.register",
                entity="user",
                entity_id=str(user.id),
            ),
        )

    async def login(self, *, email: str, password: str) -> AuthSession:
        user = await self._users.get_by_email(email.strip().lower())
        if user is None or not user.is_active:
            self._container.passwords.verify_dummy(password)
            raise AppError(ErrorCode.INVALID_CREDENTIALS, "Неверный email или пароль")
        if not self._container.passwords.verify(user.password_hash, password):
            raise AppError(ErrorCode.INVALID_CREDENTIALS, "Неверный email или пароль")
        session = await self._issue_session(user, family_id=uuid4())
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=None,
                actor=ActorKind.ADMIN,
                user_id=user.id,
                action="auth.login",
                entity="user",
                entity_id=str(user.id),
            ),
        )
        return session

    async def refresh(self, raw_refresh_token: str) -> AuthSession:
        token_hash = hash_token(raw_refresh_token)
        stored = await self._refresh_tokens.get_by_hash(token_hash)
        if stored is None:
            raise AppError(ErrorCode.INVALID_REFRESH_TOKEN, "Refresh-токен недействителен")
        now = utc_now()
        if stored.revoked_at is not None:
            await self._refresh_tokens.revoke_all_for_user(stored.user_id, now)
            await self._session.commit()
            raise AppError(ErrorCode.INVALID_REFRESH_TOKEN, "Refresh-токен уже использован")
        if stored.expires_at <= now:
            raise AppError(ErrorCode.INVALID_REFRESH_TOKEN, "Refresh-токен истёк")
        user = await self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise AppError(ErrorCode.INVALID_REFRESH_TOKEN, "Пользователь недоступен")
        new_refresh_token = generate_opaque_token(48)
        new_expires_at = self._container.tokens.refresh_expires_at()
        replacement = await self._refresh_tokens.create(
            user_id=user.id,
            token_hash=hash_token(new_refresh_token),
            family_id=stored.family_id,
            expires_at=new_expires_at,
        )
        stored.revoked_at = now
        stored.replaced_by_id = replacement.id
        await self._session.flush()
        access_token, access_expires_at = self._container.tokens.create_access_token(user.id)
        return AuthSession(
            user=user,
            access_token=access_token,
            access_expires_at=access_expires_at,
            refresh_token=new_refresh_token,
            refresh_expires_at=new_expires_at,
            csrf_token=generate_csrf_token(),
        )

    async def logout(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        stored = await self._refresh_tokens.get_by_hash(hash_token(raw_refresh_token))
        if stored is None:
            return
        await self._refresh_tokens.revoke_family(stored.family_id, utc_now())

    async def _issue_session(self, user: User, *, family_id: UUID) -> AuthSession:
        raw_refresh_token = generate_opaque_token(48)
        refresh_expires_at = self._container.tokens.refresh_expires_at()
        await self._refresh_tokens.create(
            user_id=user.id,
            token_hash=hash_token(raw_refresh_token),
            family_id=family_id,
            expires_at=refresh_expires_at,
        )
        access_token, access_expires_at = self._container.tokens.create_access_token(user.id)
        return AuthSession(
            user=user,
            access_token=access_token,
            access_expires_at=access_expires_at,
            refresh_token=raw_refresh_token,
            refresh_expires_at=refresh_expires_at,
            csrf_token=generate_csrf_token(),
        )

    def _display_name(self, email: str, display_name: str | None) -> str:
        if display_name:
            cleaned = display_name.strip()
            if cleaned:
                return cleaned[:120]
        local_part = email.split("@", 1)[0]
        return local_part[:120] or "Пользователь"


class ApiKeyService:
    def __init__(self, session: AsyncSession, container: Container) -> None:
        self._session = session
        self._container = container

    async def create(
        self,
        *,
        workspace_id: UUID,
        actor: ActorContext,
        name: str,
        scopes: list[str],
    ) -> tuple[ApiKey, str]:
        raw_key = f"uifk_{generate_opaque_token(32)}"
        repository = ApiKeyRepository(self._session, workspace_id)
        api_key = await repository.create(
            created_by_user_id=actor.user_id,
            name=name.strip(),
            prefix=raw_key[:12],
            key_hash=hash_token(raw_key),
            scopes=scopes,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="api_key.created",
                entity="api_key",
                entity_id=str(api_key.id),
                details={
                    "name": api_key.name,
                    "prefix": api_key.prefix,
                    "scopes": list(scopes),
                },
            ),
        )
        return api_key, raw_key

    async def list(
        self, *, workspace_id: UUID, cursor: str | None, limit: int
    ) -> tuple[list[ApiKey], str | None]:
        repository = ApiKeyRepository(self._session, workspace_id)
        position = decode_cursor(cursor)
        rows = await repository.list_page(position, limit + 1)
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            last = page[-1]
            next_cursor = encode_cursor(CursorPosition(created_at=last.created_at, id=last.id))
        return page, next_cursor

    async def revoke(self, *, workspace_id: UUID, actor: ActorContext, api_key_id: UUID) -> ApiKey:
        repository = ApiKeyRepository(self._session, workspace_id)
        api_key = await repository.get_by_id(api_key_id)
        if api_key is None:
            raise AppError(ErrorCode.NOT_FOUND, "Ключ агента не найден")
        if api_key.revoked_at is not None:
            return api_key
        api_key.revoked_at = utc_now()
        await self._session.flush()
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="api_key.revoked",
                entity="api_key",
                entity_id=str(api_key.id),
                details={"prefix": api_key.prefix},
            ),
        )
        return api_key
