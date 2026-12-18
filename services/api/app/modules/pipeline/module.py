from typing import Any

from fastapi import APIRouter

from app.core.background import BackgroundJob
from app.core.container import Container
from app.core.contracts import (
    AuditPort,
    CodeAgentPort,
    DesignSystemsPort,
    EntitlementsPort,
    LlmPort,
    ProjectFilesPort,
    StoragePort,
)
from app.core.mcp.tools import McpTool
from app.core.registry import AppModule, ModuleContext
from app.modules.pipeline.assets import AssetsSearchClient, MediaAssetsClient
from app.modules.pipeline.code_agent import DeterministicCodeAgent, LlmCodeAgent
from app.modules.pipeline.generation_worker import GenerationWorker
from app.modules.pipeline.llm import LlmClient
from app.modules.pipeline.ports import DesignSystemsPortAdapter
from app.modules.pipeline.routes import llm_router, projects_router
from app.modules.pipeline.tools import build_tools


class PipelineModule(AppModule):
    name = "pipeline"
    requires = (AuditPort, EntitlementsPort, ProjectFilesPort, StoragePort)

    def __init__(self, context: ModuleContext) -> None:
        self._context = context
        self._tools = build_tools()
        self._llm = LlmClient(context.settings.llm)

    def routers(self) -> tuple[APIRouter, ...]:
        return (projects_router, llm_router)

    def mcp_tools(self) -> list[McpTool]:
        return self._tools

    def ports(self) -> dict[type[Any], object]:
        code_agent: object = DeterministicCodeAgent()
        if self._context.settings.pipeline.code_agent == "llm":
            code_agent = LlmCodeAgent(self._llm)
        ports: dict[type[Any], object] = {
            LlmPort: self._llm,
            CodeAgentPort: code_agent,
            DesignSystemsPort: DesignSystemsPortAdapter(),
        }
        media_assets = self._context.settings.media_assets
        if media_assets.enabled and media_assets.mcp_url:
            ports[AssetsSearchClient] = MediaAssetsClient(media_assets)
        return ports

    def background_jobs(self, container: Container) -> list[BackgroundJob]:
        return [
            GenerationWorker(
                self._context.settings,
                self._context.session_factory,
                container,
            )
        ]


def create_module(context: ModuleContext) -> AppModule:
    return PipelineModule(context)
