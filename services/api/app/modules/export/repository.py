from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.export.models import ExportPackage


class ExportRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def create(
        self,
        *,
        export_id: UUID,
        project_id: UUID,
        spec_id: UUID | None,
        spec_version: int,
        manifest: dict[str, Any],
        incomplete: bool,
        missing_components: list[str],
        issues: list[str],
        size_bytes: int,
        sha256: str,
        storage_key: str,
        created_by_user_id: UUID | None,
    ) -> ExportPackage:
        package = ExportPackage(
            id=export_id,
            workspace_id=self._workspace_id,
            project_id=project_id,
            spec_id=spec_id,
            spec_version=spec_version,
            manifest=manifest,
            incomplete=incomplete,
            missing_components=missing_components,
            issues=issues,
            size_bytes=size_bytes,
            sha256=sha256,
            storage_key=storage_key,
            created_by_user_id=created_by_user_id,
        )
        self._session.add(package)
        await self._session.flush()
        return package

    async def list_storage_keys_for_project(self, project_id: UUID) -> list[str]:
        statement = select(ExportPackage.storage_key).where(
            ExportPackage.workspace_id == self._workspace_id,
            ExportPackage.project_id == project_id,
        )
        return list((await self._session.execute(statement)).scalars().all())

    async def get(self, project_id: UUID, export_id: UUID) -> ExportPackage | None:
        statement = select(ExportPackage).where(
            ExportPackage.workspace_id == self._workspace_id,
            ExportPackage.project_id == project_id,
            ExportPackage.id == export_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()
