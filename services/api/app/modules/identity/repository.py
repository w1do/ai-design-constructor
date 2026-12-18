from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utc_now
from app.core.pagination import CursorPosition
from app.modules.identity.models import ApiKey, RefreshToken, User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        statement = select(User).where(User.id == user_id)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        statement = select(User).where(User.email == email)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_by_ids(self, user_ids: Sequence[UUID]) -> list[User]:
        if not user_ids:
            return []
        statement = select(User).where(User.id.in_(list(user_ids)))
        return list((await self._session.execute(statement)).scalars().all())

    async def create(self, *, email: str, password_hash: str, display_name: str) -> User:
        user = User(email=email, password_hash=password_hash, display_name=display_name)
        self._session.add(user)
        await self._session.flush()
        return user


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        user_id: UUID,
        token_hash: str,
        family_id: UUID,
        expires_at: datetime,
    ) -> RefreshToken:
        token = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            family_id=family_id,
            expires_at=expires_at,
        )
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        statement = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def revoke_family(self, family_id: UUID, revoked_at: datetime) -> None:
        statement = (
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        await self._session.execute(statement)

    async def revoke_all_for_user(self, user_id: UUID, revoked_at: datetime) -> None:
        statement = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        await self._session.execute(statement)


class ApiKeyRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def create(
        self,
        *,
        created_by_user_id: UUID | None,
        name: str,
        prefix: str,
        key_hash: str,
        scopes: list[str],
    ) -> ApiKey:
        api_key = ApiKey(
            workspace_id=self._workspace_id,
            created_by_user_id=created_by_user_id,
            name=name,
            prefix=prefix,
            key_hash=key_hash,
            scopes=list(scopes),
        )
        self._session.add(api_key)
        await self._session.flush()
        return api_key

    async def get_by_id(self, api_key_id: UUID) -> ApiKey | None:
        statement = select(ApiKey).where(
            ApiKey.id == api_key_id,
            ApiKey.workspace_id == self._workspace_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def list_page(self, cursor: CursorPosition | None, limit: int) -> list[ApiKey]:
        statement = select(ApiKey).where(ApiKey.workspace_id == self._workspace_id)
        if cursor is not None:
            statement = statement.where(
                or_(
                    ApiKey.created_at < cursor.created_at,
                    and_(ApiKey.created_at == cursor.created_at, ApiKey.id < cursor.id),
                )
            )
        statement = statement.order_by(ApiKey.created_at.desc(), ApiKey.id.desc()).limit(limit)
        return list((await self._session.execute(statement)).scalars().all())


async def find_active_api_key_by_hash(session: AsyncSession, key_hash: str) -> ApiKey | None:
    statement = select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.revoked_at.is_(None))
    return (await session.execute(statement)).scalar_one_or_none()


def touch_api_key(api_key: ApiKey) -> None:
    api_key.last_used_at = utc_now()
