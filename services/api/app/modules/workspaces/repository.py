from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import CursorPosition
from app.modules.workspaces.models import Branding, Invitation, Membership, Workspace


@dataclass(frozen=True)
class WorkspaceMemberRow:
    workspace: Workspace
    role: str


class WorkspaceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, workspace_id: UUID) -> Workspace | None:
        statement = select(Workspace).where(Workspace.id == workspace_id)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Workspace | None:
        statement = select(Workspace).where(Workspace.slug == slug)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def create(self, *, name: str, slug: str, created_by_user_id: UUID) -> Workspace:
        workspace = Workspace(
            name=name,
            slug=slug,
            created_by_user_id=created_by_user_id,
        )
        self._session.add(workspace)
        await self._session.flush()
        return workspace

    async def list_for_user(
        self,
        user_id: UUID,
        cursor: CursorPosition | None,
        limit: int,
    ) -> list[WorkspaceMemberRow]:
        statement = (
            select(Workspace, Membership.role)
            .join(Membership, Membership.workspace_id == Workspace.id)
            .where(Membership.user_id == user_id)
        )
        if cursor is not None:
            statement = statement.where(
                or_(
                    Workspace.created_at < cursor.created_at,
                    and_(Workspace.created_at == cursor.created_at, Workspace.id < cursor.id),
                )
            )
        statement = statement.order_by(Workspace.created_at.desc(), Workspace.id.desc()).limit(
            limit
        )
        rows = (await self._session.execute(statement)).all()
        return [WorkspaceMemberRow(workspace=row[0], role=str(row[1])) for row in rows]


class MembershipRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def get_for_user(self, user_id: UUID) -> Membership | None:
        statement = select(Membership).where(
            Membership.workspace_id == self._workspace_id,
            Membership.user_id == user_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def create(self, *, user_id: UUID, role: str) -> Membership:
        membership = Membership(
            workspace_id=self._workspace_id,
            user_id=user_id,
            role=role,
        )
        self._session.add(membership)
        await self._session.flush()
        return membership

    async def list_page(self, cursor: CursorPosition | None, limit: int) -> list[Membership]:
        statement = select(Membership).where(Membership.workspace_id == self._workspace_id)
        if cursor is not None:
            statement = statement.where(
                or_(
                    Membership.created_at < cursor.created_at,
                    and_(
                        Membership.created_at == cursor.created_at,
                        Membership.id < cursor.id,
                    ),
                )
            )
        statement = statement.order_by(Membership.created_at.desc(), Membership.id.desc()).limit(
            limit
        )
        return list((await self._session.execute(statement)).scalars().all())

    async def count_admins(self) -> int:
        statement = (
            select(func.count())
            .select_from(Membership)
            .where(
                Membership.workspace_id == self._workspace_id,
                Membership.role == "admin",
            )
        )
        return int((await self._session.execute(statement)).scalar_one())


class InvitationRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def create(
        self,
        *,
        email: str,
        role: str,
        token_hash: str,
        invited_by_user_id: UUID,
        expires_at: datetime,
    ) -> Invitation:
        invitation = Invitation(
            workspace_id=self._workspace_id,
            email=email,
            role=role,
            token_hash=token_hash,
            invited_by_user_id=invited_by_user_id,
            expires_at=expires_at,
        )
        self._session.add(invitation)
        await self._session.flush()
        return invitation

    async def revoke_pending(self, email: str, revoked_at: datetime) -> None:
        statement = (
            update(Invitation)
            .where(
                Invitation.workspace_id == self._workspace_id,
                Invitation.email == email,
                Invitation.accepted_at.is_(None),
                Invitation.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        await self._session.execute(statement)

    async def list_pending(self, cursor: CursorPosition | None, limit: int) -> list[Invitation]:
        statement = select(Invitation).where(
            Invitation.workspace_id == self._workspace_id,
            Invitation.accepted_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
        if cursor is not None:
            statement = statement.where(
                or_(
                    Invitation.created_at < cursor.created_at,
                    and_(
                        Invitation.created_at == cursor.created_at,
                        Invitation.id < cursor.id,
                    ),
                )
            )
        statement = statement.order_by(Invitation.created_at.desc(), Invitation.id.desc()).limit(
            limit
        )
        return list((await self._session.execute(statement)).scalars().all())


async def find_invitation_by_token_hash(
    session: AsyncSession, token_hash: str
) -> Invitation | None:
    statement = select(Invitation).where(Invitation.token_hash == token_hash)
    return (await session.execute(statement)).scalar_one_or_none()


class BrandingRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def get(self) -> Branding | None:
        statement = select(Branding).where(Branding.workspace_id == self._workspace_id)
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_or_create(self) -> Branding:
        branding = await self.get()
        if branding is not None:
            return branding
        branding = Branding(workspace_id=self._workspace_id)
        self._session.add(branding)
        await self._session.flush()
        return branding
