from app.core.registry import AppModule, ModuleContext


class ExportModule(AppModule):
    name = "export"


def create_module(context: ModuleContext) -> AppModule:
    return ExportModule()
