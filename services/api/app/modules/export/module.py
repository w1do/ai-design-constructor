from typing import Any

from fastapi import APIRouter

from app.core.contracts import (
    AuditPort,
    CodeAgentPort,
    DesignSystemsPort,
    ProjectFilesPort,
    StoragePort,
)
from app.core.mcp.tools import McpTool
from app.core.registry import AppModule, ModuleContext
from app.modules.export.ports import ProjectFilesPortAdapter
from app.modules.export.routes import exports_router
from app.modules.export.tools import build_tools


class ExportModule(AppModule):
    name = "export"
    requires = (AuditPort, CodeAgentPort, DesignSystemsPort, StoragePort)

    def __init__(self) -> None:
        self._tools = build_tools()

    def routers(self) -> tuple[APIRouter, ...]:
        return (exports_router,)

    def mcp_tools(self) -> list[McpTool]:
        return self._tools

    def ports(self) -> dict[type[Any], object]:
        return {ProjectFilesPort: ProjectFilesPortAdapter()}


def create_module(context: ModuleContext) -> AppModule:
    return ExportModule()
