from app.core.registry import AppModule, ModuleContext


class BillingModule(AppModule):
    name = "billing"


def create_module(context: ModuleContext) -> AppModule:
    return BillingModule()
