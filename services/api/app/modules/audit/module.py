from typing import Any

from fastapi import APIRouter

from app.core.contracts import AuditPort
from app.core.registry import AppModule, ModuleContext
from app.modules.audit.ports import AuditPortAdapter


class AuditModule(AppModule):
    name = "audit"

    def routers(self) -> tuple[APIRouter, ...]:
        return ()

    def ports(self) -> dict[type[Any], object]:
        return {AuditPort: AuditPortAdapter()}


def create_module(context: ModuleContext) -> AppModule:
    return AuditModule()
