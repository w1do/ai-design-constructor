from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts import MembershipRecord, MembershipRole
from app.modules.workspaces.repository import MembershipRepository


class MembershipsPortAdapter:
    async def get_membership(
        self, session: AsyncSession, workspace_id: UUID, user_id: UUID
    ) -> MembershipRecord | None:
        membership = await MembershipRepository(session, workspace_id).get_for_user(user_id)
        if membership is None:
            return None
        return MembershipRecord(
            workspace_id=workspace_id,
            user_id=user_id,
            role=MembershipRole(membership.role),
        )
