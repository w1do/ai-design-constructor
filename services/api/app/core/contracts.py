from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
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

    async def check_limit(self, workspace_id: UUID, resource: str) -> None: ...


class PaymentStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELED = "canceled"
    FAILED = "failed"


@dataclass(frozen=True)
class PaymentCheckout:
    provider_payment_id: str
    payment_url: str


@dataclass(frozen=True)
class PaymentState:
    provider_payment_id: str
    status: PaymentStatus
    amount_minor: int | None = None


class PaymentProviderError(RuntimeError):
    pass


class PaymentProviderPort(Protocol):
    name: str

    async def create_payment(
        self,
        *,
        payment_id: UUID,
        workspace_id: UUID,
        plan_code: str,
        amount_minor: int,
        currency: str,
        return_url: str,
        failed_url: str,
    ) -> PaymentCheckout: ...

    async def get_payment(self, provider_payment_id: str) -> PaymentState: ...

    def verify_callback(self, headers: Mapping[str, str]) -> bool: ...


class StoragePort(Protocol):
    async def save(self, workspace_id: UUID, key: str, data: bytes) -> str: ...

    async def load(self, workspace_id: UUID, storage_key: str) -> bytes: ...

    async def delete(self, workspace_id: UUID, storage_key: str) -> None: ...


class ProjectFilesPort(Protocol):
    async def list_storage_keys(
        self, session: AsyncSession, workspace_id: UUID, project_id: UUID
    ) -> Sequence[str]: ...


class LlmPort(Protocol):
    async def chat(self, messages: Sequence[Mapping[str, str]]) -> str: ...

    async def check_connection(self) -> None: ...


@dataclass(frozen=True)
class CodeAgentResult:
    files: Mapping[str, str]
    targets: tuple[str, ...]
    manifest: Mapping[str, Any]
    incomplete: bool
    missing_components: tuple[str, ...]
    issues: tuple[str, ...]


class CodeAgentPort(Protocol):
    async def generate(
        self,
        *,
        openspec: Mapping[str, Any] | None,
        spec: Mapping[str, Any],
        targets: Sequence[str],
        checklist_report: Mapping[str, Any] | None = None,
        assets_report: Mapping[str, Any] | None = None,
    ) -> CodeAgentResult: ...


@dataclass(frozen=True)
class SpecRecord:
    id: UUID
    workspace_id: UUID
    project_id: UUID
    version: int
    content: Mapping[str, Any]
    openspec: Mapping[str, Any] | None
    created_at: datetime
    updated_at: datetime


class DesignSystemsPort(Protocol):
    async def latest_spec(
        self, session: AsyncSession, workspace_id: UUID, project_id: UUID
    ) -> SpecRecord | None: ...

    async def apply_spec(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        project_id: UUID,
        content: Mapping[str, Any],
        openspec: Mapping[str, Any] | None,
    ) -> SpecRecord: ...


class ApiKeyAuthPort(Protocol):
    async def authenticate(self, session: AsyncSession, raw_key: str) -> ApiKeyPrincipal | None: ...


class FreeEntitlements:
    async def can_use_white_label(self, workspace_id: UUID) -> bool:
        return False

    async def check_limit(self, workspace_id: UUID, resource: str) -> None:
        return None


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


class NoProjectFiles:
    async def list_storage_keys(
        self, session: AsyncSession, workspace_id: UUID, project_id: UUID
    ) -> Sequence[str]:
        return ()
