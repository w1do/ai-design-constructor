from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import ActorContext, AuditEvent, ProjectFilesPort, StoragePort
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition, decode_cursor, encode_cursor
from app.modules.pipeline.models import Project
from app.modules.pipeline.repository import (
    ArtifactRepository,
    ProjectRepository,
    ReferenceAssetRepository,
)


class ProjectService:
    def __init__(self, session: AsyncSession, container: Container, workspace_id: UUID) -> None:
        self._session = session
        self._container = container
        self._workspace_id = workspace_id
        self._projects = ProjectRepository(session, workspace_id)

    async def list(self, *, cursor: str | None, limit: int) -> tuple[list[Project], str | None]:
        position = decode_cursor(cursor)
        rows = await self._projects.list_page(position, limit + 1)
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            last = page[-1]
            next_cursor = encode_cursor(CursorPosition(created_at=last.created_at, id=last.id))
        return page, next_cursor

    async def get(self, project_id: UUID) -> Project:
        project = await self._projects.get(project_id)
        if project is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        return project

    async def create(
        self,
        *,
        actor: ActorContext,
        name: str,
        description: str | None,
    ) -> Project:
        await self._container.entitlements.check_limit(self._workspace_id, "projects")
        project = await self._projects.create(
            name=name,
            description=description.strip() if description else None,
            created_by_user_id=actor.user_id,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="project.created",
                entity="project",
                entity_id=str(project.id),
                details={"name": project.name},
            ),
        )
        return project

    async def update(
        self,
        *,
        actor: ActorContext,
        project_id: UUID,
        name: str | None,
        description: str | None,
        set_name: bool,
        set_description: bool,
    ) -> Project:
        project = await self.get(project_id)
        changed: list[str] = []
        if set_name and name is not None:
            project.name = name
            changed.append("name")
        if set_description:
            project.description = description.strip() if description else None
            changed.append("description")
        if not changed:
            return project
        await self._session.flush()
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="project.updated",
                entity="project",
                entity_id=str(project.id),
                details={"fields": changed},
            ),
        )
        return project

    async def delete(self, *, actor: ActorContext, project_id: UUID) -> None:
        project = await self.get(project_id)
        storage: StoragePort = self._container.resolve(StoragePort)
        export_files: ProjectFilesPort = self._container.resolve(ProjectFilesPort)
        keys = [
            *await ReferenceAssetRepository(
                self._session, self._workspace_id
            ).list_storage_keys_for_project(project_id),
            *await ArtifactRepository(
                self._session, self._workspace_id
            ).list_storage_keys_for_project(project_id),
            *await export_files.list_storage_keys(self._session, self._workspace_id, project_id),
        ]
        await self._session.delete(project)
        await self._session.flush()
        for key in keys:
            await storage.delete(self._workspace_id, key)
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="project.deleted",
                entity="project",
                entity_id=str(project_id),
            ),
        )
