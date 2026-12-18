from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import ActorContext, AuditEvent, MembershipRole
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition, decode_cursor, encode_cursor
from app.modules.workspaces.models import Membership
from app.modules.workspaces.repository import MembershipRepository
from app.modules.workspaces.service_views import MemberView


class MembershipService:
    def __init__(self, session: AsyncSession, container: Container) -> None:
        self._session = session
        self._container = container

    async def list_members(
        self, *, workspace_id: UUID, cursor: str | None, limit: int
    ) -> tuple[list[MemberView], str | None]:
        repository = MembershipRepository(self._session, workspace_id)
        position = decode_cursor(cursor)
        rows = await repository.list_page(position, limit + 1)
        page = rows[:limit]
        users = await self._container.users.get_users(self._session, [row.user_id for row in page])
        views = [
            MemberView(
                membership=row,
                email=users[row.user_id].email if row.user_id in users else "",
                display_name=users[row.user_id].display_name if row.user_id in users else "",
            )
            for row in page
        ]
        next_cursor = None
        if len(rows) > limit and page:
            last = page[-1]
            next_cursor = encode_cursor(CursorPosition(created_at=last.created_at, id=last.id))
        return views, next_cursor

    async def change_role(
        self,
        *,
        actor: ActorContext,
        workspace_id: UUID,
        target_user_id: UUID,
        role: MembershipRole,
    ) -> MemberView:
        repository = MembershipRepository(self._session, workspace_id)
        target = await repository.get_for_user(target_user_id)
        if target is None:
            raise AppError(ErrorCode.NOT_FOUND, "Участник не найден")
        current_role = MembershipRole(target.role)
        if current_role == role:
            return await self._view(workspace_id, target, target_user_id)
        if current_role == MembershipRole.ADMIN and role != MembershipRole.ADMIN:
            if await repository.count_admins() <= 1:
                raise AppError(
                    ErrorCode.LAST_ADMIN,
                    "Нельзя снять роль администратора у последнего администратора",
                )
        target.role = role.value
        await self._session.flush()
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="membership.role_changed",
                entity="membership",
                entity_id=str(target.id),
                details={
                    "user_id": str(target_user_id),
                    "from": current_role.value,
                    "to": role.value,
                },
            ),
        )
        return await self._view(workspace_id, target, target_user_id)

    async def remove(
        self,
        *,
        actor: ActorContext,
        workspace_id: UUID,
        target_user_id: UUID,
    ) -> None:
        repository = MembershipRepository(self._session, workspace_id)
        target = await repository.get_for_user(target_user_id)
        if target is None:
            raise AppError(ErrorCode.NOT_FOUND, "Участник не найден")
        if MembershipRole(target.role) == MembershipRole.ADMIN:
            if await repository.count_admins() <= 1:
                raise AppError(
                    ErrorCode.LAST_ADMIN,
                    "Нельзя удалить последнего администратора",
                )
        removed_role = target.role
        membership_id = target.id
        await self._session.delete(target)
        await self._session.flush()
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="membership.removed",
                entity="membership",
                entity_id=str(membership_id),
                details={"user_id": str(target_user_id), "role": removed_role},
            ),
        )

    async def _view(self, workspace_id: UUID, membership: Membership, user_id: UUID) -> MemberView:
        users = await self._container.users.get_users(self._session, [user_id])
        return MemberView(
            membership=membership,
            email=users[user_id].email if user_id in users else "",
            display_name=users[user_id].display_name if user_id in users else "",
        )
