from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.mcp.context import ToolContext
from app.core.mcp.scopes import ApiKeyScope
from app.core.mcp.tools import McpTool, build_tool
from app.modules.identity.schemas import ApiKeyResponse
from app.modules.identity.service import ApiKeyService


class ApiKeysListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько ключей вернуть")


def build_tools() -> list[McpTool]:
    async def list_api_keys(context: ToolContext, params: ApiKeysListInput) -> dict[str, Any]:
        rows, next_cursor = await ApiKeyService(context.session, context.container).list(
            workspace_id=context.principal.workspace_id,
            cursor=params.cursor,
            limit=params.limit,
        )
        return {
            "data": [ApiKeyResponse.model_validate(row).model_dump(mode="json") for row in rows],
            "next_cursor": next_cursor,
        }

    return [
        build_tool(
            name="api_keys_list",
            description="Ключи агента workspace: префикс, scope-ы и время последнего использования",
            scope=ApiKeyScope.WORKSPACES_MANAGE,
            input_model=ApiKeysListInput,
            handler=list_api_keys,
        )
    ]
