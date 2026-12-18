import json
from typing import Any

import structlog
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult, TextContent
from mcp.types import Tool as MCPTool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.container import Container
from app.core.errors import AppError, ErrorCode, error_payload
from app.core.mcp.context import ToolContext, get_mcp_principal
from app.core.mcp.tools import McpToolset
from app.core.settings import Settings
from app.core.trace import current_trace_id


class UiForgeMcpServer(FastMCP):
    def __init__(
        self,
        *,
        toolset: McpToolset,
        container: Container,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
    ) -> None:
        super().__init__(
            name="ui-forge",
            instructions=(
                "UI Forge: workspace, участники, роли, приглашения, брендирование и ключи агента."
            ),
            transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
            streamable_http_path="/",
            json_response=True,
            stateless_http=True,
            max_request_body_size=settings.api.max_body_bytes,
            log_level="WARNING",
        )
        self._toolset = toolset
        self._container = container
        self._session_factory = session_factory

    async def list_tools(self) -> list[MCPTool]:
        principal = get_mcp_principal()
        return [
            MCPTool(
                name=tool.name,
                title=tool.name,
                description=tool.description,
                inputSchema=tool.input_schema(),
            )
            for tool in self._toolset.visible_for(principal.scopes)
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        principal = get_mcp_principal()
        tool = self._toolset.get(name)
        if tool is None:
            return self._error_result(
                ErrorCode.NOT_FOUND.value, "Инструмент не найден", {"tool": name}
            )
        if not tool.allowed_for(principal.scopes):
            return self._error_result(
                ErrorCode.FORBIDDEN.value,
                "Недостаточно прав ключа для инструмента",
                {
                    "tool": name,
                    "required_scope": tool.scope.value if tool.scope else None,
                },
            )
        try:
            async with self._session_factory() as session, session.begin():
                context = ToolContext(
                    principal=principal, session=session, container=self._container
                )
                outcome = await tool.execute(context, arguments)
        except AppError as exc:
            return self._error_result(exc.code.value, exc.message, exc.details)
        except Exception:
            structlog.get_logger("mcp.server").exception(
                "tool_failed", tool=name, trace_id=current_trace_id()
            )
            return self._error_result(
                ErrorCode.INTERNAL_ERROR.value, "Внутренняя ошибка сервера", {}
            )
        return CallToolResult(
            content=[
                TextContent(
                    type="text",
                    text=json.dumps(outcome.payload, ensure_ascii=False, default=str),
                )
            ],
            isError=outcome.is_error,
        )

    def _error_result(self, code: str, message: str, details: dict[str, Any]) -> CallToolResult:
        payload = error_payload(code, message, details, current_trace_id())
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
            isError=True,
        )
