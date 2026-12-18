from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


class ActorKind(StrEnum):
    ADMIN = "admin"
    AGENT = "agent"
    SYSTEM = "system"


class MembershipRole(StrEnum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


@dataclass(frozen=True)
class ActorContext:
    kind: ActorKind
    user_id: UUID | None
    api_key_id: UUID | None = None

    @classmethod
    def human(cls, user_id: UUID) -> "ActorContext":
        return cls(kind=ActorKind.ADMIN, user_id=user_id)

    @classmethod
    def agent(cls, user_id: UUID | None, api_key_id: UUID) -> "ActorContext":
        return cls(kind=ActorKind.AGENT, user_id=user_id, api_key_id=api_key_id)

    @classmethod
    def system(cls) -> "ActorContext":
        return cls(kind=ActorKind.SYSTEM, user_id=None)


@dataclass(frozen=True)
class UserRecord:
    id: UUID
    email: str
    display_name: str
    is_active: bool


@dataclass(frozen=True)
class MembershipRecord:
    workspace_id: UUID
    user_id: UUID
    role: MembershipRole


@dataclass(frozen=True)
class ApiKeyPrincipal:
    id: UUID
    workspace_id: UUID
    prefix: str
    scopes: frozenset[str]
    created_by_user_id: UUID | None


@dataclass(frozen=True)
class AuditEvent:
    workspace_id: UUID | None
    actor: ActorKind
    user_id: UUID | None
    action: str
    entity: str
    entity_id: str | None = None
    details: Mapping[str, Any] | None = None


class AuditPort(Protocol):
    async def record(self, session: AsyncSession, event: AuditEvent) -> None: ...


class UsersPort(Protocol):
    async def get_user(self, session: AsyncSession, user_id: UUID) -> UserRecord | None: ...

    async def get_users(
        self, session: AsyncSession, user_ids: Sequence[UUID]
    ) -> Mapping[UUID, UserRecord]: ...

    async def find_user_by_email(self, session: AsyncSession, email: str) -> UserRecord | None: ...


class MembershipsPort(Protocol):
    async def get_membership(
        self, session: AsyncSession, workspace_id: UUID, user_id: UUID
    ) -> MembershipRecord | None: ...


class EntitlementsPort(Protocol):
    async def can_use_white_label(self, workspace_id: UUID) -> bool: ...


class ApiKeyAuthPort(Protocol):
    async def authenticate(self, session: AsyncSession, raw_key: str) -> ApiKeyPrincipal | None: ...


class FreeEntitlements:
    async def can_use_white_label(self, workspace_id: UUID) -> bool:
        return False


class NullAudit:
    async def record(self, session: AsyncSession, event: AuditEvent) -> None:
        return None


class NoUsers:
    async def get_user(self, session: AsyncSession, user_id: UUID) -> UserRecord | None:
        return None

    async def get_users(
        self, session: AsyncSession, user_ids: Sequence[UUID]
    ) -> Mapping[UUID, UserRecord]:
        return {}

    async def find_user_by_email(self, session: AsyncSession, email: str) -> UserRecord | None:
        return None


class NoMemberships:
    async def get_membership(
        self, session: AsyncSession, workspace_id: UUID, user_id: UUID
    ) -> MembershipRecord | None:
        return None


class NoApiKeys:
    async def authenticate(self, session: AsyncSession, raw_key: str) -> ApiKeyPrincipal | None:
        return None
