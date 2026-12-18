from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from uiforge_design_system import validate_spec

from app.core.contracts import SpecRecord
from app.core.errors import AppError, ErrorCode
from app.modules.pipeline.repository import ProjectRepository, SpecRepository
from app.modules.pipeline.spec_service import issue_payload, spec_record


class DesignSystemsPortAdapter:
    async def latest_spec(
        self, session: AsyncSession, workspace_id: UUID, project_id: UUID
    ) -> SpecRecord | None:
        spec = await SpecRepository(session, workspace_id).latest(project_id)
        return spec_record(spec) if spec is not None else None

    async def apply_spec(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        project_id: UUID,
        content: Mapping[str, Any],
        openspec: Mapping[str, Any] | None,
    ) -> SpecRecord:
        if await ProjectRepository(session, workspace_id).get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        validated = validate_spec(content)
        if validated.spec is None:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Спека не прошла валидацию",
                details={"errors": issue_payload(validated.errors)},
            )
        repository = SpecRepository(session, workspace_id)
        latest = await repository.latest(project_id)
        version = latest.version + 1 if latest is not None else 1
        created = await repository.create(
            project_id=project_id,
            version=version,
            content=validated.spec.model_dump(mode="json"),
            openspec=dict(openspec) if openspec is not None else None,
        )
        return spec_record(created)
