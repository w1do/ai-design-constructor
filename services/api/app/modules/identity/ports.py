from collections.abc import Mapping, Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts import ApiKeyPrincipal, UserRecord
from app.core.tokens import hash_token
from app.modules.identity.models import User
from app.modules.identity.repository import (
    UserRepository,
    find_active_api_key_by_hash,
    touch_api_key,
)


def _to_record(user: User) -> UserRecord:
    return UserRecord(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        is_active=user.is_active,
    )


class UsersPortAdapter:
    async def get_user(self, session: AsyncSession, user_id: UUID) -> UserRecord | None:
        user = await UserRepository(session).get_by_id(user_id)
        return _to_record(user) if user is not None else None

    async def get_users(
        self, session: AsyncSession, user_ids: Sequence[UUID]
    ) -> Mapping[UUID, UserRecord]:
        users = await UserRepository(session).get_by_ids(user_ids)
        return {user.id: _to_record(user) for user in users}

    async def find_user_by_email(self, session: AsyncSession, email: str) -> UserRecord | None:
        user = await UserRepository(session).get_by_email(email.strip().lower())
        return _to_record(user) if user is not None else None


class ApiKeyAuthAdapter:
    async def authenticate(self, session: AsyncSession, raw_key: str) -> ApiKeyPrincipal | None:
        api_key = await find_active_api_key_by_hash(session, hash_token(raw_key))
        if api_key is None:
            return None
        touch_api_key(api_key)
        await session.flush()
        return ApiKeyPrincipal(
            id=api_key.id,
            workspace_id=api_key.workspace_id,
            prefix=api_key.prefix,
            scopes=frozenset(api_key.scopes),
            created_by_user_id=api_key.created_by_user_id,
        )
