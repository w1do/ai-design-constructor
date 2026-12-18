from app.core.registry import AppModule, ModuleContext


class PipelineModule(AppModule):
    name = "pipeline"


def create_module(context: ModuleContext) -> AppModule:
    return PipelineModule()
