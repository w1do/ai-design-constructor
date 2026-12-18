from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import ActorContext
from app.core.mcp.context import ToolContext
from app.core.mcp.scopes import ApiKeyScope
from app.core.mcp.tools import McpTool, build_tool
from app.modules.export.serializers import export_payload
from app.modules.export.service import ExportService


class ExportBuildInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        description="Ключ идемпотентности: повтор с тем же ключом не создаёт дубль",
    )


class ExportDownloadInfoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID = Field(description="Идентификатор проекта")
    export_id: UUID = Field(description="Идентификатор экспорт-пакета")


def _agent(context: ToolContext) -> ActorContext:
    return ActorContext.agent(context.principal.created_by_user_id, context.principal.id)


def build_tools() -> list[McpTool]:
    async def build_export(context: ToolContext, params: ExportBuildInput) -> dict[str, Any]:
        request = params.model_dump(mode="json", exclude={"idempotency_key"})
        replay = await context.container.idempotency.replay(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="export_build",
            key=params.idempotency_key,
            request=request,
        )
        if replay is not None:
            return replay
        package = await ExportService(
            context.session, context.container, context.principal.workspace_id
        ).build(actor=_agent(context), project_id=params.project_id)
        payload = {
            "data": export_payload(package, context.container.settings.api.prefix).model_dump(
                mode="json"
            )
        }
        await context.container.idempotency.remember(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="export_build",
            key=params.idempotency_key,
            request=request,
            response=payload,
        )
        return payload

    async def download_info(
        context: ToolContext, params: ExportDownloadInfoInput
    ) -> dict[str, Any]:
        package = await ExportService(
            context.session, context.container, context.principal.workspace_id
        ).get(project_id=params.project_id, export_id=params.export_id)
        return {
            "data": export_payload(package, context.container.settings.api.prefix).model_dump(
                mode="json"
            )
        }

    return [
        build_tool(
            name="export_build",
            description=(
                "Собрать экспорт-пакет из текущей JSON-спеки: React, Astro, README, manifest"
            ),
            scope=ApiKeyScope.EXPORTS_BUILD,
            input_model=ExportBuildInput,
            handler=build_export,
        ),
        build_tool(
            name="export_download_info",
            description="Манифест экспорт-пакета, неполнота и ссылка на скачивание",
            scope=ApiKeyScope.PROJECTS_VIEW,
            input_model=ExportDownloadInfoInput,
            handler=download_info,
        ),
    ]
