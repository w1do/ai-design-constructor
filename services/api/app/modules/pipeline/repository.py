from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utc_now
from app.core.pagination import CursorPosition
from app.modules.pipeline.models import (
    DesignSystemSpec,
    GenerationArtifact,
    GenerationRun,
    Project,
    ReferenceAsset,
)


class ProjectRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def get(self, project_id: UUID) -> Project | None:
        statement = select(Project).where(
            Project.workspace_id == self._workspace_id,
            Project.id == project_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def list_page(self, cursor: CursorPosition | None, limit: int) -> list[Project]:
        statement = select(Project).where(Project.workspace_id == self._workspace_id)
        if cursor is not None:
            statement = statement.where(
                or_(
                    Project.created_at < cursor.created_at,
                    and_(Project.created_at == cursor.created_at, Project.id < cursor.id),
                )
            )
        statement = statement.order_by(Project.created_at.desc(), Project.id.desc()).limit(limit)
        return list((await self._session.execute(statement)).scalars().all())

    async def create(
        self,
        *,
        name: str,
        description: str | None,
        created_by_user_id: UUID | None,
    ) -> Project:
        project = Project(
            workspace_id=self._workspace_id,
            name=name,
            description=description,
            created_by_user_id=created_by_user_id,
        )
        self._session.add(project)
        await self._session.flush()
        return project


class SpecRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def latest(self, project_id: UUID) -> DesignSystemSpec | None:
        statement = (
            select(DesignSystemSpec)
            .where(
                DesignSystemSpec.workspace_id == self._workspace_id,
                DesignSystemSpec.project_id == project_id,
            )
            .order_by(DesignSystemSpec.version.desc())
            .limit(1)
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_version(self, project_id: UUID, version: int) -> DesignSystemSpec | None:
        statement = select(DesignSystemSpec).where(
            DesignSystemSpec.workspace_id == self._workspace_id,
            DesignSystemSpec.project_id == project_id,
            DesignSystemSpec.version == version,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def create(
        self,
        *,
        project_id: UUID,
        version: int,
        content: dict[str, Any],
        openspec: dict[str, Any] | None,
    ) -> DesignSystemSpec:
        spec = DesignSystemSpec(
            workspace_id=self._workspace_id,
            project_id=project_id,
            version=version,
            content=content,
            openspec=openspec,
        )
        self._session.add(spec)
        await self._session.flush()
        return spec


class RunRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def get(self, run_id: UUID) -> GenerationRun | None:
        statement = select(GenerationRun).where(
            GenerationRun.workspace_id == self._workspace_id,
            GenerationRun.id == run_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_for_project(self, project_id: UUID, run_id: UUID) -> GenerationRun | None:
        statement = select(GenerationRun).where(
            GenerationRun.workspace_id == self._workspace_id,
            GenerationRun.project_id == project_id,
            GenerationRun.id == run_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def list_page(
        self, project_id: UUID, cursor: CursorPosition | None, limit: int
    ) -> list[GenerationRun]:
        statement = select(GenerationRun).where(
            GenerationRun.workspace_id == self._workspace_id,
            GenerationRun.project_id == project_id,
        )
        if cursor is not None:
            statement = statement.where(
                or_(
                    GenerationRun.created_at < cursor.created_at,
                    and_(
                        GenerationRun.created_at == cursor.created_at,
                        GenerationRun.id < cursor.id,
                    ),
                )
            )
        statement = statement.order_by(
            GenerationRun.created_at.desc(), GenerationRun.id.desc()
        ).limit(limit)
        return list((await self._session.execute(statement)).scalars().all())

    async def latest_with_reports(self, project_id: UUID) -> GenerationRun | None:
        statement = (
            select(GenerationRun)
            .where(
                GenerationRun.workspace_id == self._workspace_id,
                GenerationRun.project_id == project_id,
                or_(
                    GenerationRun.checklist_report.is_not(None),
                    GenerationRun.assets_report.is_not(None),
                ),
            )
            .order_by(GenerationRun.created_at.desc(), GenerationRun.id.desc())
            .limit(1)
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def create(
        self,
        *,
        project_id: UUID,
        prompt: str,
        reference_ids: list[str],
        created_by_user_id: UUID | None,
        parent_run_id: UUID | None,
        attempt: int,
    ) -> GenerationRun:
        run = GenerationRun(
            workspace_id=self._workspace_id,
            project_id=project_id,
            status="queued",
            prompt=prompt,
            reference_ids=reference_ids,
            references_count=len(reference_ids),
            created_by_user_id=created_by_user_id,
            parent_run_id=parent_run_id,
            attempt=attempt,
        )
        self._session.add(run)
        await self._session.flush()
        return run

    async def claim(self, run_id: UUID) -> GenerationRun | None:
        run = await self.get(run_id)
        if run is None or run.status != "queued":
            return None
        run.status = "running"
        run.stage = "analyze_request"
        run.started_at = utc_now()
        run.error_code = None
        run.error_message = None
        await self._session.flush()
        return run


class QueuedRunRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_queued(self, limit: int) -> list[tuple[UUID, UUID]]:
        statement = (
            select(GenerationRun.id, GenerationRun.workspace_id)
            .where(GenerationRun.status == "queued")
            .order_by(GenerationRun.created_at.asc())
            .limit(limit)
        )
        rows = (await self._session.execute(statement)).all()
        return [(row[1], row[0]) for row in rows]


class ReferenceAssetRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def create(
        self,
        *,
        project_id: UUID,
        filename: str,
        content_type: str,
        size_bytes: int,
        sha256: str,
        storage_key: str,
    ) -> ReferenceAsset:
        asset = ReferenceAsset(
            workspace_id=self._workspace_id,
            project_id=project_id,
            filename=filename,
            content_type=content_type,
            size_bytes=size_bytes,
            sha256=sha256,
            storage_key=storage_key,
        )
        self._session.add(asset)
        await self._session.flush()
        return asset

    async def get(self, project_id: UUID, asset_id: UUID) -> ReferenceAsset | None:
        statement = select(ReferenceAsset).where(
            ReferenceAsset.workspace_id == self._workspace_id,
            ReferenceAsset.project_id == project_id,
            ReferenceAsset.id == asset_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def get_many(self, project_id: UUID, asset_ids: list[UUID]) -> dict[UUID, ReferenceAsset]:
        if not asset_ids:
            return {}
        statement = select(ReferenceAsset).where(
            ReferenceAsset.workspace_id == self._workspace_id,
            ReferenceAsset.project_id == project_id,
            ReferenceAsset.id.in_(asset_ids),
        )
        assets = (await self._session.execute(statement)).scalars().all()
        return {asset.id: asset for asset in assets}

    async def list_storage_keys_for_project(self, project_id: UUID) -> list[str]:
        statement = select(ReferenceAsset.storage_key).where(
            ReferenceAsset.workspace_id == self._workspace_id,
            ReferenceAsset.project_id == project_id,
        )
        return list((await self._session.execute(statement)).scalars().all())

    async def count_for_project(self, project_id: UUID) -> int:
        statement = (
            select(func.count())
            .select_from(ReferenceAsset)
            .where(
                ReferenceAsset.workspace_id == self._workspace_id,
                ReferenceAsset.project_id == project_id,
            )
        )
        return int((await self._session.execute(statement)).scalar_one())

    async def list_page(
        self, project_id: UUID, cursor: CursorPosition | None, limit: int
    ) -> list[ReferenceAsset]:
        statement = select(ReferenceAsset).where(
            ReferenceAsset.workspace_id == self._workspace_id,
            ReferenceAsset.project_id == project_id,
        )
        if cursor is not None:
            statement = statement.where(
                or_(
                    ReferenceAsset.created_at < cursor.created_at,
                    and_(
                        ReferenceAsset.created_at == cursor.created_at,
                        ReferenceAsset.id < cursor.id,
                    ),
                )
            )
        statement = statement.order_by(
            ReferenceAsset.created_at.desc(), ReferenceAsset.id.desc()
        ).limit(limit)
        return list((await self._session.execute(statement)).scalars().all())


class ArtifactRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def create(
        self,
        *,
        run_id: UUID,
        path: str,
        content_type: str,
        size_bytes: int,
        sha256: str,
        storage_key: str,
    ) -> GenerationArtifact:
        artifact = GenerationArtifact(
            workspace_id=self._workspace_id,
            generation_run_id=run_id,
            path=path,
            content_type=content_type,
            size_bytes=size_bytes,
            sha256=sha256,
            storage_key=storage_key,
        )
        self._session.add(artifact)
        await self._session.flush()
        return artifact

    async def list_storage_keys_for_project(self, project_id: UUID) -> list[str]:
        statement = (
            select(GenerationArtifact.storage_key)
            .join(GenerationRun, GenerationArtifact.generation_run_id == GenerationRun.id)
            .where(
                GenerationArtifact.workspace_id == self._workspace_id,
                GenerationRun.workspace_id == self._workspace_id,
                GenerationRun.project_id == project_id,
            )
        )
        return list((await self._session.execute(statement)).scalars().all())

    async def list_for_run(self, run_id: UUID) -> list[GenerationArtifact]:
        statement = select(GenerationArtifact).where(
            GenerationArtifact.workspace_id == self._workspace_id,
            GenerationArtifact.generation_run_id == run_id,
        )
        return list((await self._session.execute(statement)).scalars().all())
