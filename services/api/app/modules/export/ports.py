from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.export.repository import ExportRepository


class ProjectFilesPortAdapter:
    async def list_storage_keys(
        self, session: AsyncSession, workspace_id: UUID, project_id: UUID
    ) -> Sequence[str]:
        return await ExportRepository(session, workspace_id).list_storage_keys_for_project(
            project_id
        )
