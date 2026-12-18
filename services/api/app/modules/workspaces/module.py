from typing import Any

from fastapi import APIRouter

from app.core.contracts import AuditPort, EntitlementsPort, MembershipsPort, UsersPort
from app.core.mcp.tools import McpTool
from app.core.registry import AppModule, ModuleContext
from app.modules.workspaces.ports import MembershipsPortAdapter
from app.modules.workspaces.routes import invitations_router, workspaces_router
from app.modules.workspaces.tools import build_tools


class WorkspacesModule(AppModule):
    name = "workspaces"
    requires = (AuditPort, UsersPort, EntitlementsPort)

    def __init__(self) -> None:
        self._tools = build_tools()

    def routers(self) -> tuple[APIRouter, ...]:
        return (workspaces_router, invitations_router)

    def mcp_tools(self) -> list[McpTool]:
        return self._tools

    def ports(self) -> dict[type[Any], object]:
        return {MembershipsPort: MembershipsPortAdapter()}


def create_module(context: ModuleContext) -> AppModule:
    return WorkspacesModule()
