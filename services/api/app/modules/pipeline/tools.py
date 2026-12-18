import base64
import binascii
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import ActorContext
from app.core.errors import AppError, ErrorCode
from app.core.mcp.context import ToolContext
from app.core.mcp.scopes import ApiKeyScope
from app.core.mcp.tools import McpTool, build_tool
from app.modules.pipeline.generation_service import GenerationService
from app.modules.pipeline.llm_service import LlmCheckService
from app.modules.pipeline.project_service import ProjectService
from app.modules.pipeline.reference_service import ReferenceInput, ReferenceService
from app.modules.pipeline.serializers import (
    project_payload,
    reference_payload,
    run_payload,
    spec_payload,
)
from app.modules.pipeline.spec_service import SpecService


class ProjectsListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько проектов вернуть")


class ProjectsShowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")


class ProjectsCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160, description="Название проекта")
    description: str | None = Field(default=None, max_length=4000, description="Описание")
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        description="Ключ идемпотентности: повтор с тем же ключом не создаёт дубль",
    )


class ProjectsUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)


class ProjectsDeleteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    confirm: bool = Field(
        default=False, description="Подтверждение удаления: без true действие не выполняется"
    )


class ReferenceFileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str | None = Field(default=None, max_length=255, description="Имя файла")
    content_base64: str = Field(
        min_length=1, max_length=15_000_000, description="Изображение PNG, JPEG или WebP в base64"
    )


class ProjectsReferenceUploadInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    files: list[ReferenceFileInput] = Field(
        min_length=1, max_length=50, description="Референсы до 50 штук"
    )
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        description="Ключ идемпотентности: повтор с тем же ключом не создаёт дубль",
    )


class ProjectsReferencesListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько референсов вернуть")


class GenerationStartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    prompt: str = Field(min_length=1, description="Промт проекта")
    reference_ids: list[UUID] = Field(
        default_factory=list, description="Референсы проекта, загруженные ранее"
    )
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        description="Ключ идемпотентности: повтор с тем же ключом не создаёт дубль",
    )


class GenerationStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    run_id: UUID = Field(description="Идентификатор генерации")


class GenerationRetryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    run_id: UUID = Field(description="Идентификатор генерации")


class GenerationsListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько генераций вернуть")


class SpecsShowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    version: int | None = Field(default=None, ge=1, description="Версия спеки")


class SpecsPatchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    version: int = Field(ge=1, description="Ожидаемая текущая версия спеки")
    patch: list[dict[str, Any]] = Field(
        min_length=1, max_length=100, description="Операции JSON Patch"
    )


class LlmCheckInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _agent(context: ToolContext) -> ActorContext:
    return ActorContext.agent(context.principal.created_by_user_id, context.principal.id)


def _decode_reference(item: ReferenceFileInput) -> ReferenceInput:
    try:
        data = base64.b64decode(item.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AppError(
            ErrorCode.VALIDATION_FAILED,
            "Референс передан не в корректном base64",
        ) from exc
    return ReferenceInput(filename=item.filename, data=data)


def build_tools() -> list[McpTool]:
    async def list_projects(context: ToolContext, params: ProjectsListInput) -> dict[str, Any]:
        rows, next_cursor = await ProjectService(
            context.session, context.container, context.principal.workspace_id
        ).list(cursor=params.cursor, limit=params.limit)
        return {
            "data": [project_payload(row).model_dump(mode="json") for row in rows],
            "next_cursor": next_cursor,
        }

    async def show_project(context: ToolContext, params: ProjectsShowInput) -> dict[str, Any]:
        project = await ProjectService(
            context.session, context.container, context.principal.workspace_id
        ).get(params.project_id)
        return {"data": project_payload(project).model_dump(mode="json")}

    async def create_project(context: ToolContext, params: ProjectsCreateInput) -> dict[str, Any]:
        service = ProjectService(context.session, context.container, context.principal.workspace_id)
        request = params.model_dump(mode="json", exclude={"idempotency_key"})
        replay = await context.container.idempotency.replay(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="projects_create",
            key=params.idempotency_key,
            request=request,
        )
        if replay is not None:
            return replay
        project = await service.create(
            actor=_agent(context),
            name=params.name,
            description=params.description,
        )
        payload = {"data": project_payload(project).model_dump(mode="json")}
        await context.container.idempotency.remember(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="projects_create",
            key=params.idempotency_key,
            request=request,
            response=payload,
        )
        return payload

    async def update_project(context: ToolContext, params: ProjectsUpdateInput) -> dict[str, Any]:
        fields = params.model_fields_set
        project = await ProjectService(
            context.session, context.container, context.principal.workspace_id
        ).update(
            actor=_agent(context),
            project_id=params.project_id,
            name=params.name,
            description=params.description,
            set_name="name" in fields,
            set_description="description" in fields,
        )
        return {"data": project_payload(project).model_dump(mode="json")}

    async def delete_project(context: ToolContext, params: ProjectsDeleteInput) -> dict[str, Any]:
        if not params.confirm:
            raise AppError(
                ErrorCode.CONFIRMATION_REQUIRED,
                "Подтвердите удаление проекта: передайте confirm=true",
                details={"action": "projects_delete", "project_id": str(params.project_id)},
            )
        await ProjectService(
            context.session, context.container, context.principal.workspace_id
        ).delete(actor=_agent(context), project_id=params.project_id)
        return {"data": {"project_id": str(params.project_id), "deleted": True}}

    async def upload_references(
        context: ToolContext, params: ProjectsReferenceUploadInput
    ) -> dict[str, Any]:
        request = params.model_dump(mode="json", exclude={"idempotency_key"})
        replay = await context.container.idempotency.replay(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="projects_reference_upload",
            key=params.idempotency_key,
            request=request,
        )
        if replay is not None:
            return replay
        inputs = [_decode_reference(item) for item in params.files]
        assets = await ReferenceService(
            context.session, context.container, context.principal.workspace_id
        ).upload(actor=_agent(context), project_id=params.project_id, inputs=inputs)
        payload = {"data": [reference_payload(asset).model_dump(mode="json") for asset in assets]}
        await context.container.idempotency.remember(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="projects_reference_upload",
            key=params.idempotency_key,
            request=request,
            response=payload,
        )
        return payload

    async def list_references(
        context: ToolContext, params: ProjectsReferencesListInput
    ) -> dict[str, Any]:
        rows, next_cursor = await ReferenceService(
            context.session, context.container, context.principal.workspace_id
        ).list(project_id=params.project_id, cursor=params.cursor, limit=params.limit)
        return {
            "data": [reference_payload(row).model_dump(mode="json") for row in rows],
            "next_cursor": next_cursor,
        }

    async def start_generation(
        context: ToolContext, params: GenerationStartInput
    ) -> dict[str, Any]:
        request = params.model_dump(mode="json", exclude={"idempotency_key"})
        replay = await context.container.idempotency.replay(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="generation_start",
            key=params.idempotency_key,
            request=request,
        )
        if replay is not None:
            return replay
        run = await GenerationService(
            context.session, context.container, context.principal.workspace_id
        ).start(
            actor=_agent(context),
            project_id=params.project_id,
            prompt=params.prompt,
            reference_ids=params.reference_ids,
            inputs=[],
        )
        payload = {"data": run_payload(run).model_dump(mode="json")}
        await context.container.idempotency.remember(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="generation_start",
            key=params.idempotency_key,
            request=request,
            response=payload,
        )
        return payload

    async def generation_status(
        context: ToolContext, params: GenerationStatusInput
    ) -> dict[str, Any]:
        run = await GenerationService(
            context.session, context.container, context.principal.workspace_id
        ).get_run(project_id=params.project_id, run_id=params.run_id)
        return {"data": run_payload(run).model_dump(mode="json")}

    async def retry_generation(
        context: ToolContext, params: GenerationRetryInput
    ) -> dict[str, Any]:
        run = await GenerationService(
            context.session, context.container, context.principal.workspace_id
        ).retry(
            actor=_agent(context),
            project_id=params.project_id,
            run_id=params.run_id,
        )
        return {"data": run_payload(run).model_dump(mode="json")}

    async def list_generations(
        context: ToolContext, params: GenerationsListInput
    ) -> dict[str, Any]:
        rows, next_cursor = await GenerationService(
            context.session, context.container, context.principal.workspace_id
        ).list_runs(project_id=params.project_id, cursor=params.cursor, limit=params.limit)
        return {
            "data": [run_payload(row).model_dump(mode="json") for row in rows],
            "next_cursor": next_cursor,
        }

    async def show_spec(context: ToolContext, params: SpecsShowInput) -> dict[str, Any]:
        spec = await SpecService(
            context.session, context.container, context.principal.workspace_id
        ).show(params.project_id, params.version)
        return {"data": spec_payload(spec).model_dump(mode="json")}

    async def patch_spec(context: ToolContext, params: SpecsPatchInput) -> dict[str, Any]:
        spec = await SpecService(
            context.session, context.container, context.principal.workspace_id
        ).patch(
            actor=_agent(context),
            project_id=params.project_id,
            version=params.version,
            patch=params.patch,
        )
        return {"data": spec_payload(spec).model_dump(mode="json")}

    async def check_llm(context: ToolContext, params: LlmCheckInput) -> dict[str, Any]:
        result = await LlmCheckService(context.container).check()
        return {"data": result.model_dump(mode="json")}

    return [
        build_tool(
            name="projects_list",
            description="Проекты workspace с курсорной пагинацией",
            scope=ApiKeyScope.PROJECTS_VIEW,
            input_model=ProjectsListInput,
            handler=list_projects,
        ),
        build_tool(
            name="projects_show",
            description="Карточка проекта",
            scope=ApiKeyScope.PROJECTS_VIEW,
            input_model=ProjectsShowInput,
            handler=show_project,
        ),
        build_tool(
            name="projects_create",
            description="Создать проект; требует idempotency_key",
            scope=ApiKeyScope.PROJECTS_MANAGE,
            input_model=ProjectsCreateInput,
            handler=create_project,
        ),
        build_tool(
            name="projects_update",
            description="Переименовать или изменить описание проекта",
            scope=ApiKeyScope.PROJECTS_MANAGE,
            input_model=ProjectsUpdateInput,
            handler=update_project,
        ),
        build_tool(
            name="projects_delete",
            description="Удалить проект; требует confirm=true",
            scope=ApiKeyScope.PROJECTS_MANAGE,
            input_model=ProjectsDeleteInput,
            handler=delete_project,
        ),
        build_tool(
            name="projects_reference_upload",
            description="Загрузить до 50 референсов base64; требует idempotency_key",
            scope=ApiKeyScope.PROJECTS_MANAGE,
            input_model=ProjectsReferenceUploadInput,
            handler=upload_references,
        ),
        build_tool(
            name="projects_references_list",
            description="Референсы проекта с курсорной пагинацией",
            scope=ApiKeyScope.PROJECTS_VIEW,
            input_model=ProjectsReferencesListInput,
            handler=list_references,
        ),
        build_tool(
            name="generation_start",
            description="Запустить генерацию по промту и референсам проекта",
            scope=ApiKeyScope.GENERATION_RUN,
            input_model=GenerationStartInput,
            handler=start_generation,
        ),
        build_tool(
            name="generation_status",
            description="Статус, этап и ошибка генерации",
            scope=ApiKeyScope.PROJECTS_VIEW,
            input_model=GenerationStatusInput,
            handler=generation_status,
        ),
        build_tool(
            name="generation_retry",
            description="Повторить генерацию новым запуском",
            scope=ApiKeyScope.GENERATION_RUN,
            input_model=GenerationRetryInput,
            handler=retry_generation,
        ),
        build_tool(
            name="generations_list",
            description="История генераций проекта",
            scope=ApiKeyScope.PROJECTS_VIEW,
            input_model=GenerationsListInput,
            handler=list_generations,
        ),
        build_tool(
            name="specs_show",
            description="Текущая или указанная версия JSON-спеки проекта",
            scope=ApiKeyScope.PROJECTS_VIEW,
            input_model=SpecsShowInput,
            handler=show_spec,
        ),
        build_tool(
            name="specs_patch",
            description="Внести JSON Patch в спеку с проверкой версии и схемы",
            scope=ApiKeyScope.SPECS_MANAGE,
            input_model=SpecsPatchInput,
            handler=patch_spec,
        ),
        build_tool(
            name="llm_check",
            description="Проверить соединение с настроенной LLM",
            scope=ApiKeyScope.LLM_CHECK,
            input_model=LlmCheckInput,
            handler=check_llm,
        ),
    ]
