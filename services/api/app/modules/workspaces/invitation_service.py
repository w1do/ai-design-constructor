from datetime import timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import ActorContext, ActorKind, AuditEvent, MembershipRole
from app.core.db import utc_now
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition, decode_cursor, encode_cursor
from app.core.tokens import generate_opaque_token, hash_token
from app.modules.workspaces.models import Invitation, Workspace
from app.modules.workspaces.repository import (
    InvitationRepository,
    MembershipRepository,
    WorkspaceRepository,
    find_invitation_by_token_hash,
)


class InvitationService:
    def __init__(self, session: AsyncSession, container: Container) -> None:
        self._session = session
        self._container = container

    async def invite(
        self,
        *,
        actor: ActorContext,
        workspace_id: UUID,
        email: str,
        role: MembershipRole,
    ) -> tuple[Invitation, str]:
        if actor.user_id is None:
            raise AppError(ErrorCode.FORBIDDEN, "Приглашение должен создавать пользователь")
        normalized_email = email.strip().lower()
        existing_user = await self._container.users.find_user_by_email(
            self._session, normalized_email
        )
        if existing_user is not None:
            membership = await MembershipRepository(self._session, workspace_id).get_for_user(
                existing_user.id
            )
            if membership is not None:
                raise AppError(
                    ErrorCode.ALREADY_MEMBER,
                    "Пользователь уже состоит в этом workspace",
                )
        await self._container.entitlements.check_limit(workspace_id, "members")
        repository = InvitationRepository(self._session, workspace_id)
        await repository.revoke_pending(normalized_email, utc_now())
        raw_token = generate_opaque_token(32)
        expires_at = utc_now() + timedelta(
            hours=self._container.settings.security.invitation_ttl_hours
        )
        invitation = await repository.create(
            email=normalized_email,
            role=role.value,
            token_hash=hash_token(raw_token),
            invited_by_user_id=actor.user_id,
            expires_at=expires_at,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="invitation.created",
                entity="invitation",
                entity_id=str(invitation.id),
                details={
                    "email": normalized_email,
                    "role": role.value,
                    "expires_at": expires_at.isoformat(),
                },
            ),
        )
        return invitation, raw_token

    async def accept(
        self, *, user_id: UUID, user_email: str, token: str
    ) -> tuple[Workspace, MembershipRole]:
        invitation = await find_invitation_by_token_hash(self._session, hash_token(token))
        if invitation is None:
            raise AppError(ErrorCode.INVITATION_INVALID, "Приглашение недействительно")
        if invitation.accepted_at is not None or invitation.revoked_at is not None:
            raise AppError(
                ErrorCode.INVITATION_INVALID,
                "Приглашение уже использовано или отозвано",
            )
        now = utc_now()
        if invitation.expires_at <= now:
            raise AppError(ErrorCode.INVITATION_EXPIRED, "Срок действия приглашения истёк")
        if invitation.email != user_email.strip().lower():
            raise AppError(
                ErrorCode.FORBIDDEN,
                "Приглашение адресовано другому пользователю",
            )
        membership_repository = MembershipRepository(self._session, invitation.workspace_id)
        existing = await membership_repository.get_for_user(user_id)
        if existing is not None:
            raise AppError(
                ErrorCode.ALREADY_MEMBER,
                "Пользователь уже состоит в этом workspace",
            )
        await self._container.entitlements.check_limit(invitation.workspace_id, "members")
        membership = await membership_repository.create(
            user_id=user_id,
            role=invitation.role,
        )
        invitation.accepted_at = now
        invitation.accepted_by_user_id = user_id
        await self._session.flush()
        workspace = await WorkspaceRepository(self._session).get_by_id(invitation.workspace_id)
        if workspace is None:
            raise AppError(ErrorCode.NOT_FOUND, "Workspace не найден")
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=invitation.workspace_id,
                actor=ActorKind.ADMIN,
                user_id=user_id,
                action="invitation.accepted",
                entity="invitation",
                entity_id=str(invitation.id),
                details={"role": membership.role},
            ),
        )
        return workspace, MembershipRole(membership.role)

    async def list_pending(
        self, *, workspace_id: UUID, cursor: str | None, limit: int
    ) -> tuple[list[Invitation], str | None]:
        repository = InvitationRepository(self._session, workspace_id)
        position = decode_cursor(cursor)
        rows = await repository.list_pending(position, limit + 1)
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            last = page[-1]
            next_cursor = encode_cursor(CursorPosition(created_at=last.created_at, id=last.id))
        return page, next_cursor
