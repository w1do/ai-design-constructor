import re
import secrets
import unicodedata
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import ActorContext, AuditEvent, MembershipRole
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition, decode_cursor, encode_cursor
from app.modules.workspaces.models import Workspace
from app.modules.workspaces.repository import (
    MembershipRepository,
    WorkspaceMemberRow,
    WorkspaceRepository,
)

SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
NON_ALPHANUMERIC = re.compile(r"[^a-z0-9]+")


class WorkspaceService:
    def __init__(self, session: AsyncSession, container: Container) -> None:
        self._session = session
        self._container = container
        self._workspaces = WorkspaceRepository(session)

    async def create(self, *, actor: ActorContext, name: str, slug: str | None = None) -> Workspace:
        if actor.user_id is None:
            raise AppError(ErrorCode.FORBIDDEN, "Ключ агента должен принадлежать пользователю")
        clean_name = name.strip()
        if not clean_name:
            raise AppError(ErrorCode.VALIDATION_FAILED, "Название workspace не может быть пустым")
        if slug is not None:
            clean_slug = slug.strip().lower()
            if not SLUG_PATTERN.match(clean_slug):
                raise AppError(ErrorCode.VALIDATION_FAILED, "Некорректный слаг workspace")
            if await self._workspaces.get_by_slug(clean_slug) is not None:
                raise AppError(ErrorCode.CONFLICT, "Workspace с таким слагом уже существует")
        else:
            clean_slug = await self._unique_slug(clean_name)
        workspace = await self._workspaces.create(
            name=clean_name,
            slug=clean_slug,
            created_by_user_id=actor.user_id,
        )
        await MembershipRepository(self._session, workspace.id).create(
            user_id=actor.user_id,
            role=MembershipRole.ADMIN.value,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace.id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="workspace.created",
                entity="workspace",
                entity_id=str(workspace.id),
                details={"name": workspace.name, "slug": workspace.slug},
            ),
        )
        return workspace

    async def list_mine(
        self, *, user_id: UUID, cursor: str | None, limit: int
    ) -> tuple[list[WorkspaceMemberRow], str | None]:
        position = decode_cursor(cursor)
        rows = await self._workspaces.list_for_user(user_id, position, limit + 1)
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            last = page[-1].workspace
            next_cursor = encode_cursor(CursorPosition(created_at=last.created_at, id=last.id))
        return page, next_cursor

    async def get(self, workspace_id: UUID) -> Workspace:
        workspace = await self._workspaces.get_by_id(workspace_id)
        if workspace is None:
            raise AppError(ErrorCode.NOT_FOUND, "Workspace не найден")
        return workspace

    async def update(self, *, actor: ActorContext, workspace_id: UUID, name: str) -> Workspace:
        workspace = await self.get(workspace_id)
        clean_name = name.strip()
        if not clean_name:
            raise AppError(ErrorCode.VALIDATION_FAILED, "Название workspace не может быть пустым")
        workspace.name = clean_name
        await self._session.flush()
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace.id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="workspace.updated",
                entity="workspace",
                entity_id=str(workspace.id),
                details={"name": workspace.name},
            ),
        )
        return workspace

    async def _unique_slug(self, name: str) -> str:
        normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
        base = NON_ALPHANUMERIC.sub("-", normalized.lower()).strip("-")
        if not base:
            base = "workspace"
        base = base[:40].strip("-") or "workspace"
        for _ in range(5):
            candidate = f"{base}-{secrets.token_hex(3)}"
            if await self._workspaces.get_by_slug(candidate) is None:
                return candidate
        return f"workspace-{secrets.token_hex(8)}"
