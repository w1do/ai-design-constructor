from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from uiforge_design_system import SpecIssue, apply_patch, validate_spec

from app.core.container import Container
from app.core.contracts import ActorContext, AuditEvent, SpecRecord
from app.core.errors import AppError, ErrorCode
from app.modules.pipeline.models import DesignSystemSpec
from app.modules.pipeline.repository import ProjectRepository, SpecRepository


def issue_payload(issues: Sequence[SpecIssue]) -> list[dict[str, str]]:
    return [{"path": issue.path, "code": issue.code, "message": issue.message} for issue in issues]


def spec_record(spec: DesignSystemSpec) -> SpecRecord:
    return SpecRecord(
        id=spec.id,
        workspace_id=spec.workspace_id,
        project_id=spec.project_id,
        version=spec.version,
        content=dict(spec.content),
        openspec=dict(spec.openspec) if spec.openspec is not None else None,
        created_at=spec.created_at,
        updated_at=spec.updated_at,
    )


class SpecService:
    def __init__(self, session: AsyncSession, container: Container, workspace_id: UUID) -> None:
        self._session = session
        self._container = container
        self._workspace_id = workspace_id
        self._projects = ProjectRepository(session, workspace_id)
        self._specs = SpecRepository(session, workspace_id)

    async def show(self, project_id: UUID, version: int | None = None) -> DesignSystemSpec:
        if await self._projects.get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        spec = (
            await self._specs.get_version(project_id, version)
            if version is not None
            else await self._specs.latest(project_id)
        )
        if spec is None:
            raise AppError(ErrorCode.NOT_FOUND, "Спека не найдена")
        return spec

    async def patch(
        self,
        *,
        actor: ActorContext,
        project_id: UUID,
        version: int,
        patch: Sequence[Mapping[str, Any]],
    ) -> DesignSystemSpec:
        if await self._projects.get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        current = await self._specs.latest(project_id)
        if current is None:
            raise AppError(ErrorCode.NOT_FOUND, "Спека не найдена")
        if current.version != version:
            raise AppError(
                ErrorCode.CONFLICT,
                "Версия спеки устарела",
                details={
                    "current_version": current.version,
                    "provided_version": version,
                },
            )
        validated = validate_spec(current.content)
        if validated.spec is None:
            raise AppError(
                ErrorCode.INTERNAL_ERROR,
                "Сохранённая спека повреждена",
                details={"errors": issue_payload(validated.errors)},
            )
        result = apply_patch(validated.spec, patch)
        if not result.applied:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Патч не прошёл валидацию",
                details={"errors": issue_payload(result.errors)},
            )
        new_version = current.version + 1
        created = await self._specs.create(
            project_id=project_id,
            version=new_version,
            content=result.spec.model_dump(mode="json"),
            openspec=dict(current.openspec) if current.openspec is not None else None,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="spec.patched",
                entity="design_system_spec",
                entity_id=str(created.id),
                details={
                    "project_id": str(project_id),
                    "from_version": current.version,
                    "to_version": new_version,
                },
            ),
        )
        return created
