from typing import Any

from fastapi import APIRouter
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.contracts import AuditPort, EntitlementsPort, PaymentProviderPort
from app.core.mcp.tools import McpTool
from app.core.registry import AppModule, ModuleContext
from app.core.settings import Settings
from app.modules.billing.entitlements import BillingEntitlements
from app.modules.billing.providers import build_payment_provider
from app.modules.billing.routes import billing_router
from app.modules.billing.tools import build_tools


class BillingModule(AppModule):
    name = "billing"
    requires = (AuditPort,)

    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._tools = build_tools()

    def routers(self) -> tuple[APIRouter, ...]:
        return (billing_router,)

    def mcp_tools(self) -> list[McpTool]:
        return self._tools

    def ports(self) -> dict[type[Any], object]:
        return {
            EntitlementsPort: BillingEntitlements(self._session_factory),
            PaymentProviderPort: build_payment_provider(self._settings),
        }


def create_module(context: ModuleContext) -> AppModule:
    return BillingModule(context.settings, context.session_factory)
