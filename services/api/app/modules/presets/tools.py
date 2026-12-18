from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import ActorContext
from app.core.mcp.context import ToolContext
from app.core.mcp.scopes import ApiKeyScope
from app.core.mcp.tools import McpTool, build_tool
from app.modules.presets.serializers import (
    applied_spec,
    preset_detail,
    preset_revision,
    preset_summary,
)
from app.modules.presets.service import PresetService


class PresetsListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search: str | None = Field(default=None, max_length=120, description="Поиск по имени и тегам")
    tags: list[str] = Field(default_factory=list, max_length=20, description="Теги пресетов")
    project_type: str | None = Field(default=None, max_length=40, description="Тип проекта")
    match: Literal["any", "all"] = Field(default="any", description="Режим совпадения тегов")
    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько пресетов вернуть")


class PresetsShowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset_id: str = Field(min_length=1, max_length=64, description="Идентификатор пресета")


class PresetsCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120, description="Название пресета")
    description: str | None = Field(default=None, max_length=2000, description="Описание")
    tags: list[str] = Field(default_factory=list, max_length=20, description="Теги")
    content: dict[str, Any] = Field(description="JSON-спека дизайн-системы")
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        description="Ключ идемпотентности: повтор с тем же ключом не создаёт дубль",
    )


class PresetsApplyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    preset_id: str = Field(min_length=1, max_length=64, description="Идентификатор пресета")


class PresetsRevisionsListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset_key: str = Field(
        min_length=1,
        max_length=128,
        description="Ключ пресета: builtin:<slug> или UUID пользовательского пресета",
    )
    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько ревизий вернуть")


class PresetsRollbackInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset_key: str = Field(
        min_length=1,
        max_length=128,
        description="Ключ пресета: builtin:<slug> или UUID пользовательского пресета",
    )
    revision: int = Field(ge=1, description="Номер ревизии, к которой откатить пресет")


def _agent(context: ToolContext) -> ActorContext:
    return ActorContext.agent(context.principal.created_by_user_id, context.principal.id)


def build_tools() -> list[McpTool]:
    async def list_presets(context: ToolContext, params: PresetsListInput) -> dict[str, Any]:
        views, next_cursor = await PresetService(
            context.session, context.container, context.principal.workspace_id
        ).list_presets(
            search=params.search,
            tags=params.tags,
            project_type=params.project_type,
            match=params.match,
            cursor=params.cursor,
            limit=params.limit,
        )
        return {
            "data": [preset_summary(view).model_dump(mode="json") for view in views],
            "next_cursor": next_cursor,
        }

    async def show_preset(context: ToolContext, params: PresetsShowInput) -> dict[str, Any]:
        view = await PresetService(
            context.session, context.container, context.principal.workspace_id
        ).show(params.preset_id)
        return {"data": preset_detail(view).model_dump(mode="json")}

    async def create_preset(context: ToolContext, params: PresetsCreateInput) -> dict[str, Any]:
        request = params.model_dump(mode="json", exclude={"idempotency_key"})
        replay = await context.container.idempotency.replay(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="presets_create",
            key=params.idempotency_key,
            request=request,
        )
        if replay is not None:
            return replay
        view = await PresetService(
            context.session, context.container, context.principal.workspace_id
        ).create(
            actor=_agent(context),
            name=params.name,
            description=params.description,
            tags=params.tags,
            content=params.content,
        )
        payload = {"data": preset_detail(view).model_dump(mode="json")}
        await context.container.idempotency.remember(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="presets_create",
            key=params.idempotency_key,
            request=request,
            response=payload,
        )
        return payload

    async def apply_preset(context: ToolContext, params: PresetsApplyInput) -> dict[str, Any]:
        record = await PresetService(
            context.session, context.container, context.principal.workspace_id
        ).apply(
            actor=_agent(context),
            project_id=params.project_id,
            preset_ref=params.preset_id,
        )
        return {"data": applied_spec(record).model_dump(mode="json")}

    async def list_preset_revisions(
        context: ToolContext, params: PresetsRevisionsListInput
    ) -> dict[str, Any]:
        views, next_cursor = await PresetService(
            context.session, context.container, context.principal.workspace_id
        ).list_revisions(
            params.preset_key,
            cursor=params.cursor,
            limit=params.limit,
        )
        return {
            "data": [preset_revision(view).model_dump(mode="json") for view in views],
            "next_cursor": next_cursor,
        }

    async def rollback_preset(context: ToolContext, params: PresetsRollbackInput) -> dict[str, Any]:
        view = await PresetService(
            context.session, context.container, context.principal.workspace_id
        ).rollback(
            actor=_agent(context),
            preset_key=params.preset_key,
            revision=params.revision,
        )
        return {"data": preset_detail(view).model_dump(mode="json")}

    return [
        build_tool(
            name="presets_list",
            description="Пресеты: встроенные и пользовательские workspace, поиск и теги",
            scope=ApiKeyScope.PRESETS_VIEW,
            input_model=PresetsListInput,
            handler=list_presets,
        ),
        build_tool(
            name="presets_show",
            description="Пресет с JSON-спекой",
            scope=ApiKeyScope.PRESETS_VIEW,
            input_model=PresetsShowInput,
            handler=show_preset,
        ),
        build_tool(
            name="presets_create",
            description="Создать пользовательский пресет; требует idempotency_key",
            scope=ApiKeyScope.PRESETS_MANAGE,
            input_model=PresetsCreateInput,
            handler=create_preset,
        ),
        build_tool(
            name="presets_apply",
            description="Применить пресет к проекту новой версией спеки",
            scope=ApiKeyScope.PRESETS_MANAGE,
            input_model=PresetsApplyInput,
            handler=apply_preset,
        ),
        build_tool(
            name="presets_revisions_list",
            description="История ревизий встроенного или пользовательского пресета",
            scope=ApiKeyScope.PRESETS_VIEW,
            input_model=PresetsRevisionsListInput,
            handler=list_preset_revisions,
        ),
        build_tool(
            name="presets_rollback",
            description="Откатить пресет к прошлой ревизии, сохранив историю и проекты",
            scope=ApiKeyScope.PRESETS_MANAGE,
            input_model=PresetsRollbackInput,
            handler=rollback_preset,
        ),
    ]
