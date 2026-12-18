from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import ActorContext, AuditEvent
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition, decode_cursor, encode_cursor
from app.modules.pipeline.models import GenerationRun
from app.modules.pipeline.reference_service import ReferenceInput, ReferenceService
from app.modules.pipeline.repository import (
    ProjectRepository,
    ReferenceAssetRepository,
    RunRepository,
)


class GenerationService:
    def __init__(self, session: AsyncSession, container: Container, workspace_id: UUID) -> None:
        self._session = session
        self._container = container
        self._workspace_id = workspace_id
        self._projects = ProjectRepository(session, workspace_id)
        self._references = ReferenceAssetRepository(session, workspace_id)
        self._runs = RunRepository(session, workspace_id)

    async def _enforce_launch_limits(self, workspace_id: UUID) -> None:
        await self._container.entitlements.check_limit(workspace_id, "generations")
        result = await self._container.rate_limiter.check(
            f"generation:{workspace_id}",
            limit=self._container.settings.pipeline.generations_per_minute,
            window_seconds=self._container.settings.security.rate_limit.window_seconds,
        )
        if not result.allowed:
            raise AppError(
                ErrorCode.RATE_LIMITED,
                "Слишком много запусков генерации, повторите позже",
                details={"retry_after_seconds": result.retry_after_seconds},
                headers={"Retry-After": str(result.retry_after_seconds)},
            )

    def _clean_prompt(self, prompt: str) -> str:
        cleaned = prompt.strip()
        if not cleaned:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Промт не может быть пустым",
                details={
                    "errors": [{"field": "prompt", "code": "too_short", "message": "Промт пустой"}]
                },
            )
        if len(cleaned) > self._container.settings.pipeline.max_prompt_chars:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Промт слишком длинный",
                details={
                    "errors": [
                        {
                            "field": "prompt",
                            "code": "too_long",
                            "message": "Промт превышает допустимую длину",
                        }
                    ]
                },
            )
        return cleaned

    def _unique_ids(self, reference_ids: Sequence[UUID]) -> list[UUID]:
        unique: list[UUID] = []
        for reference_id in reference_ids:
            if reference_id not in unique:
                unique.append(reference_id)
        if len(unique) > self._container.settings.pipeline.max_references:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Слишком много референсов",
                details={
                    "errors": [
                        {
                            "field": "reference_ids",
                            "code": "too_many_references",
                            "message": "Превышен лимит референсов",
                        }
                    ]
                },
            )
        return unique

    async def start(
        self,
        *,
        actor: ActorContext,
        project_id: UUID,
        prompt: str,
        reference_ids: Sequence[UUID],
        inputs: list[ReferenceInput],
    ) -> GenerationRun:
        if await self._projects.get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        cleaned_prompt = self._clean_prompt(prompt)
        selected_ids = self._unique_ids(reference_ids)
        existing = await self._references.get_many(project_id, selected_ids)
        if len(existing) != len(selected_ids):
            raise AppError(ErrorCode.NOT_FOUND, "Референс не найден")
        limit = self._container.settings.pipeline.max_references
        if len(selected_ids) + len(inputs) > limit:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                f"Принять можно не больше {limit} референсов",
                details={
                    "errors": [
                        {
                            "field": "files",
                            "code": "too_many_references",
                            "message": f"Принять можно не больше {limit} референсов",
                        }
                    ]
                },
            )
        reference_service = ReferenceService(self._session, self._container, self._workspace_id)
        if inputs:
            reference_service.validate_inputs(inputs)
        await self._enforce_launch_limits(self._workspace_id)
        stored_assets = []
        if inputs:
            stored_assets = await reference_service.upload(
                actor=actor, project_id=project_id, inputs=inputs
            )
        all_ids = [str(asset_id) for asset_id in selected_ids]
        all_ids.extend(str(asset.id) for asset in stored_assets)
        run = await self._runs.create(
            project_id=project_id,
            prompt=cleaned_prompt,
            reference_ids=all_ids,
            created_by_user_id=actor.user_id,
            parent_run_id=None,
            attempt=1,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="generation.started",
                entity="generation_run",
                entity_id=str(run.id),
                details={
                    "project_id": str(project_id),
                    "references_count": len(all_ids),
                },
            ),
        )
        return run

    async def retry(self, *, actor: ActorContext, project_id: UUID, run_id: UUID) -> GenerationRun:
        if await self._projects.get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        previous = await self._runs.get_for_project(project_id, run_id)
        if previous is None:
            raise AppError(ErrorCode.NOT_FOUND, "Генерация не найдена")
        if previous.status in {"queued", "running"}:
            raise AppError(
                ErrorCode.CONFLICT,
                "Генерация ещё выполняется",
                details={"run_id": str(previous.id), "status": previous.status},
            )
        reference_ids = list(previous.reference_ids or [])
        await self._enforce_launch_limits(self._workspace_id)
        run = await self._runs.create(
            project_id=project_id,
            prompt=previous.prompt or "",
            reference_ids=reference_ids,
            created_by_user_id=actor.user_id,
            parent_run_id=previous.id,
            attempt=previous.attempt + 1,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="generation.retried",
                entity="generation_run",
                entity_id=str(run.id),
                details={
                    "project_id": str(project_id),
                    "parent_run_id": str(previous.id),
                    "attempt": run.attempt,
                },
            ),
        )
        return run

    async def list_runs(
        self, *, project_id: UUID, cursor: str | None, limit: int
    ) -> tuple[list[GenerationRun], str | None]:
        if await self._projects.get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        position = decode_cursor(cursor)
        rows = await self._runs.list_page(project_id, position, limit + 1)
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            last = page[-1]
            next_cursor = encode_cursor(CursorPosition(created_at=last.created_at, id=last.id))
        return page, next_cursor

    async def get_run(self, *, project_id: UUID, run_id: UUID) -> GenerationRun:
        if await self._projects.get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        run = await self._runs.get_for_project(project_id, run_id)
        if run is None:
            raise AppError(ErrorCode.NOT_FOUND, "Генерация не найдена")
        return run
