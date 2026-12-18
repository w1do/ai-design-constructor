from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from app.core.errors import AppError, ErrorCode, error_payload, pydantic_validation_details
from app.core.mcp.context import ToolContext
from app.core.mcp.scopes import ApiKeyScope
from app.core.trace import current_trace_id


@dataclass(frozen=True)
class ToolOutcome:
    payload: dict[str, Any]
    is_error: bool = False


@dataclass(frozen=True)
class McpTool:
    name: str
    description: str
    scope: ApiKeyScope | None
    input_model: type[BaseModel]
    execute: Callable[[ToolContext, Mapping[str, Any]], Awaitable[ToolOutcome]]

    def input_schema(self) -> dict[str, Any]:
        return self.input_model.model_json_schema()

    def allowed_for(self, scopes: frozenset[str]) -> bool:
        return self.scope is None or self.scope.value in scopes


def build_tool[InputT: BaseModel](
    *,
    name: str,
    description: str,
    scope: ApiKeyScope | None,
    input_model: type[InputT],
    handler: Callable[[ToolContext, InputT], Awaitable[dict[str, Any]]],
) -> McpTool:
    async def execute(context: ToolContext, arguments: Mapping[str, Any]) -> ToolOutcome:
        try:
            params = input_model.model_validate(arguments)
        except ValidationError as exc:
            return ToolOutcome(
                payload=error_payload(
                    ErrorCode.VALIDATION_FAILED.value,
                    "Некорректные аргументы инструмента",
                    pydantic_validation_details(exc),
                    current_trace_id(),
                ),
                is_error=True,
            )
        try:
            payload = await handler(context, params)
        except AppError as exc:
            return ToolOutcome(
                payload=error_payload(exc.code.value, exc.message, exc.details, current_trace_id()),
                is_error=True,
            )
        return ToolOutcome(payload=payload)

    return McpTool(
        name=name,
        description=description,
        scope=scope,
        input_model=input_model,
        execute=execute,
    )


class McpToolset:
    def __init__(self, tools: Sequence[McpTool]) -> None:
        self._tools: dict[str, McpTool] = {}
        for tool in tools:
            if tool.name in self._tools:
                raise ValueError(f"Дубликат MCP-инструмента: {tool.name}")
            self._tools[tool.name] = tool

    def all(self) -> list[McpTool]:
        return list(self._tools.values())

    def get(self, name: str) -> McpTool | None:
        return self._tools.get(name)

    def visible_for(self, scopes: frozenset[str]) -> list[McpTool]:
        return [tool for tool in self._tools.values() if tool.allowed_for(scopes)]

    def hidden_for(self, scopes: frozenset[str]) -> list[McpTool]:
        return [tool for tool in self._tools.values() if not tool.allowed_for(scopes)]
