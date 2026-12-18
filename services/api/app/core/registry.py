import importlib
import re
from abc import ABC
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar, cast

from fastapi import APIRouter
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.background import BackgroundJob
from app.core.container import Container
from app.core.mcp.tools import McpTool
from app.core.settings import Settings

MODULE_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


class ModuleConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class ModuleContext:
    settings: Settings
    session_factory: async_sessionmaker[AsyncSession]


class AppModule(ABC):
    name: ClassVar[str]
    requires: ClassVar[tuple[type[Any], ...]] = ()

    def routers(self) -> Sequence[APIRouter]:
        return ()

    def mcp_tools(self) -> Sequence[McpTool]:
        return ()

    def ports(self) -> Mapping[type[Any], object]:
        return {}

    def background_jobs(self, container: Container) -> Sequence[BackgroundJob]:
        return ()


def load_modules(context: ModuleContext) -> list[AppModule]:
    modules: list[AppModule] = []
    for name in context.settings.enabled_modules:
        if not MODULE_NAME_PATTERN.match(name):
            raise ModuleConfigurationError(f"Некорректное имя модуля: {name!r}")
        try:
            module_import = importlib.import_module(f"app.modules.{name}.module")
        except ModuleNotFoundError as exc:
            raise ModuleConfigurationError(f"Модуль {name} не найден") from exc
        factory = getattr(module_import, "create_module", None)
        if not callable(factory):
            raise ModuleConfigurationError(f"Модуль {name} не экспортирует create_module")
        module = cast(AppModule, factory(context))
        if module.name != name:
            raise ModuleConfigurationError(f"Модуль {name} объявил другое имя: {module.name!r}")
        modules.append(module)
    return modules


def collect_ports(modules: Sequence[AppModule]) -> dict[type[Any], object]:
    ports: dict[type[Any], object] = {}
    for module in modules:
        for port_type, implementation in module.ports().items():
            if port_type in ports:
                raise ModuleConfigurationError(f"Порт {port_type.__name__} зарегистрирован дважды")
            ports[port_type] = implementation
    return ports


def validate_requirements(modules: Sequence[AppModule], ports: Mapping[type[Any], object]) -> None:
    for module in modules:
        for required in module.requires:
            if required not in ports:
                raise ModuleConfigurationError(
                    f"Модулю {module.name} нужен порт {required.__name__}, "
                    "но его никто не предоставил"
                )


def resolve_port(ports: Mapping[type[Any], object], port_type: type[Any]) -> object:
    implementation = ports.get(port_type)
    if implementation is None:
        raise ModuleConfigurationError(f"Порт {port_type.__name__} не зарегистрирован")
    return implementation
