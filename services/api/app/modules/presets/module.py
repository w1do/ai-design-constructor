from fastapi import APIRouter

from app.core.contracts import AuditPort, DesignSystemsPort, EntitlementsPort
from app.core.mcp.tools import McpTool
from app.core.registry import AppModule, ModuleContext
from app.modules.presets.routes import presets_apply_router, presets_router
from app.modules.presets.tools import build_tools


class PresetsModule(AppModule):
    name = "presets"
    requires = (AuditPort, EntitlementsPort, DesignSystemsPort)

    def __init__(self) -> None:
        self._tools = build_tools()

    def routers(self) -> tuple[APIRouter, ...]:
        return (presets_router, presets_apply_router)

    def mcp_tools(self) -> list[McpTool]:
        return self._tools


def create_module(context: ModuleContext) -> AppModule:
    return PresetsModule()
