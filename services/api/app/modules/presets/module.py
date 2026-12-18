from app.core.registry import AppModule, ModuleContext


class PresetsModule(AppModule):
    name = "presets"


def create_module(context: ModuleContext) -> AppModule:
    return PresetsModule()
