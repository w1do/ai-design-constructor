import contextlib
import importlib
from collections.abc import AsyncIterator
from collections.abc import Mapping as MappingCollection
from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mcp.server.fastmcp.server import StreamableHTTPASGIApp
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Route

from app.core.background import BackgroundJob, run_background_jobs
from app.core.container import Container
from app.core.contracts import (
    ApiKeyAuthPort,
    AuditPort,
    EntitlementsPort,
    FreeEntitlements,
    MembershipsPort,
    NoApiKeys,
    NoMemberships,
    NoProjectFiles,
    NoUsers,
    NullAudit,
    ProjectFilesPort,
    StoragePort,
    UsersPort,
)
from app.core.db import build_engine, build_session_factory
from app.core.errors import AppError, ErrorCode, error_payload, validation_details
from app.core.idempotency import IdempotencyService
from app.core.logging import configure_logging
from app.core.mcp.capabilities import build_capabilities_tool
from app.core.mcp.server import UiForgeMcpServer
from app.core.mcp.tools import McpToolset
from app.core.middleware import (
    ApiRateLimitMiddleware,
    BodyLimitMiddleware,
    McpAuthMiddleware,
    RequestContextMiddleware,
)
from app.core.passwords import PasswordService
from app.core.rate_limit import MemoryRateLimitBackend, RateLimiter
from app.core.registry import (
    ModuleContext,
    collect_ports,
    load_modules,
    resolve_port,
    validate_requirements,
)
from app.core.settings import Settings, get_settings
from app.core.storage import LocalFileStorage
from app.core.tokens import TokenService
from app.health import health_router

HTTP_ERROR_MESSAGES: dict[int, tuple[ErrorCode, str]] = {
    400: (ErrorCode.VALIDATION_FAILED, "Некорректный запрос"),
    401: (ErrorCode.UNAUTHORIZED, "Требуется авторизация"),
    403: (ErrorCode.FORBIDDEN, "Доступ запрещён"),
    404: (ErrorCode.NOT_FOUND, "Ресурс не найден"),
    405: (ErrorCode.METHOD_NOT_ALLOWED, "Метод не поддерживается"),
}


def request_trace_id(request: Request) -> str:
    trace_id = getattr(request.state, "trace_id", "")
    return str(trace_id)


def build_container(
    settings: Settings,
    tokens: TokenService,
    limiter: RateLimiter,
    ports: dict[type[Any], object],
) -> Container:
    return Container(
        settings=settings,
        tokens=tokens,
        rate_limiter=limiter,
        audit=cast(AuditPort, resolve_port(ports, AuditPort)),
        users=cast(UsersPort, resolve_port(ports, UsersPort)),
        memberships=cast(MembershipsPort, resolve_port(ports, MembershipsPort)),
        entitlements=cast(EntitlementsPort, resolve_port(ports, EntitlementsPort)),
        api_keys=cast(ApiKeyAuthPort, resolve_port(ports, ApiKeyAuthPort)),
        idempotency=IdempotencyService(),
        passwords=PasswordService(),
        ports=ports,
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(
                exc.code.value, exc.message, exc.details, request_trace_id(request)
            ),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=error_payload(
                ErrorCode.VALIDATION_FAILED.value,
                "Некорректные данные запроса",
                validation_details(list(exc.errors())),
                request_trace_id(request),
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code, message = HTTP_ERROR_MESSAGES.get(
            exc.status_code, (ErrorCode.HTTP_ERROR, "Ошибка запроса")
        )
        headers = dict(exc.headers) if exc.headers else None
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(code.value, message, {}, request_trace_id(request)),
            headers=headers,
        )


def create_app(
    settings: Settings | None = None,
    *,
    port_overrides: MappingCollection[type[Any], object] | None = None,
) -> FastAPI:
    effective_settings = settings or get_settings()
    configure_logging()
    importlib.import_module("app.models")
    engine = build_engine(effective_settings)
    session_factory = build_session_factory(engine)
    tokens = TokenService(effective_settings.security)
    limiter = RateLimiter(MemoryRateLimitBackend(), effective_settings.security.rate_limit)
    module_context = ModuleContext(settings=effective_settings, session_factory=session_factory)
    modules = load_modules(module_context)
    ports = collect_ports(modules)
    if port_overrides:
        ports.update(port_overrides)
    ports.setdefault(EntitlementsPort, FreeEntitlements())
    ports.setdefault(AuditPort, NullAudit())
    ports.setdefault(StoragePort, LocalFileStorage(effective_settings.storage.root))
    ports.setdefault(ProjectFilesPort, NoProjectFiles())
    validate_requirements(modules, ports)
    ports.setdefault(UsersPort, NoUsers())
    ports.setdefault(MembershipsPort, NoMemberships())
    ports.setdefault(ApiKeyAuthPort, NoApiKeys())
    container = build_container(effective_settings, tokens, limiter, ports)
    module_tools = [tool for module in modules for tool in module.mcp_tools()]
    base_toolset = McpToolset(module_tools)
    capabilities_tool = build_capabilities_tool(base_toolset)
    toolset = McpToolset([capabilities_tool, *module_tools])
    mcp_server = UiForgeMcpServer(
        toolset=toolset,
        container=container,
        session_factory=session_factory,
        settings=effective_settings,
    )
    mcp_server.streamable_http_app()
    mcp_http_app = StreamableHTTPASGIApp(mcp_server.session_manager)
    background_jobs: list[BackgroundJob] = [
        job for module in modules for job in module.background_jobs(container)
    ]

    @contextlib.asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        async with mcp_server.session_manager.run():
            if effective_settings.services.background_jobs_enabled and background_jobs:
                async with run_background_jobs(background_jobs):
                    yield
            else:
                yield
        await engine.dispose()

    api_prefix = effective_settings.api.prefix
    docs_enabled = effective_settings.api.docs_enabled
    application = FastAPI(
        title=effective_settings.api.title,
        version=effective_settings.api.version,
        description="Backend конструктора дизайн-систем UI Forge",
        openapi_url=f"{api_prefix}/openapi.json",
        docs_url=f"{api_prefix}/docs" if docs_enabled else None,
        redoc_url=None,
        lifespan=lifespan,
    )
    application.state.settings = effective_settings
    application.state.engine = engine
    application.state.session_factory = session_factory
    application.state.container = container
    application.state.rate_limiter = limiter
    application.state.mcp_server = mcp_server
    application.state.mcp_toolset = toolset

    register_exception_handlers(application)
    for module in modules:
        for router in module.routers():
            application.include_router(router, prefix=api_prefix)
    application.include_router(health_router)
    application.router.routes.append(
        Route(
            effective_settings.api.mcp_path,
            endpoint=mcp_http_app,
            include_in_schema=False,
        )
    )

    if effective_settings.security.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=list(effective_settings.security.cors_origins),
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
            allow_headers=[
                "Authorization",
                "Content-Type",
                "X-CSRF-Token",
                "X-Workspace-Id",
                "Idempotency-Key",
            ],
            expose_headers=["X-Trace-Id"],
        )
    application.add_middleware(
        ApiRateLimitMiddleware,
        settings=effective_settings,
        limiter=limiter,
    )
    application.add_middleware(
        BodyLimitMiddleware,
        max_bytes=effective_settings.api.max_body_bytes,
        multipart_max_bytes=effective_settings.api.multipart_max_body_bytes,
    )
    application.add_middleware(
        McpAuthMiddleware,
        settings=effective_settings,
        container=container,
        session_factory=session_factory,
    )
    application.add_middleware(
        RequestContextMiddleware,
        settings=effective_settings,
    )
    return application
