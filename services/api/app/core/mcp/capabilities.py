from typing import Any

from pydantic import BaseModel, ConfigDict

from app.core.mcp.context import ToolContext
from app.core.mcp.scopes import ALL_SCOPES, SCOPE_DESCRIPTIONS
from app.core.mcp.tools import McpTool, McpToolset, build_tool


class CapabilitiesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


def build_capabilities_tool(toolset: McpToolset) -> McpTool:
    capabilities_tool: McpTool

    async def handle(context: ToolContext, params: CapabilitiesInput) -> dict[str, Any]:
        principal = context.principal
        available = [capabilities_tool, *toolset.visible_for(principal.scopes)]
        hidden = toolset.hidden_for(principal.scopes)
        return {
            "data": {
                "key": {
                    "prefix": principal.prefix,
                    "workspace_id": str(principal.workspace_id),
                    "scopes": sorted(principal.scopes),
                },
                "tools": {
                    "available": [
                        {
                            "name": tool.name,
                            "description": tool.description,
                            "required_scope": tool.scope.value if tool.scope else None,
                        }
                        for tool in available
                    ],
                    "hidden": [
                        {
                            "name": tool.name,
                            "required_scope": tool.scope.value if tool.scope else None,
                            "reason": f"у ключа нет scope {tool.scope.value}" if tool.scope else "",
                        }
                        for tool in hidden
                    ],
                },
                "scopes": [
                    {"value": scope.value, "description": SCOPE_DESCRIPTIONS[scope]}
                    for scope in ALL_SCOPES
                ],
            }
        }

    capabilities_tool = build_tool(
        name="capabilities",
        description=(
            "Что доступно ключу агента: видимые инструменты, "
            "скрытые инструменты с причиной и scope-ы"
        ),
        scope=None,
        input_model=CapabilitiesInput,
        handler=handle,
    )
    return capabilities_tool
