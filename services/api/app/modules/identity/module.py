from typing import Any

from fastapi import APIRouter

from app.core.contracts import ApiKeyAuthPort, AuditPort, UsersPort
from app.core.mcp.tools import McpTool
from app.core.registry import AppModule, ModuleContext
from app.modules.identity.ports import ApiKeyAuthAdapter, UsersPortAdapter
from app.modules.identity.routes import api_keys_router, auth_router
from app.modules.identity.tools import build_tools


class IdentityModule(AppModule):
    name = "identity"
    requires = (AuditPort,)

    def __init__(self) -> None:
        self._tools = build_tools()

    def routers(self) -> tuple[APIRouter, ...]:
        return (auth_router, api_keys_router)

    def mcp_tools(self) -> list[McpTool]:
        return self._tools

    def ports(self) -> dict[type[Any], object]:
        return {
            UsersPort: UsersPortAdapter(),
            ApiKeyAuthPort: ApiKeyAuthAdapter(),
        }


def create_module(context: ModuleContext) -> AppModule:
    return IdentityModule()
