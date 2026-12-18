import time

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.container import Container
from app.core.errors import ErrorCode, error_payload
from app.core.mcp.context import mcp_principal_var
from app.core.rate_limit import RateLimiter
from app.core.settings import Settings
from app.core.trace import new_trace_id, trace_id_var

API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
DOCS_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data:; "
    "font-src 'self' https://cdn.jsdelivr.net; connect-src 'self'; frame-ancestors 'none'; "
    "base-uri 'none'; form-action 'self'"
)


def scope_trace_id(scope: Scope) -> str:
    state = scope.get("state")
    if isinstance(state, dict):
        trace_id = state.get("trace_id")
        if isinstance(trace_id, str):
            return trace_id
    return ""


def client_address(scope: Scope) -> str:
    client = scope.get("client")
    if client:
        return str(client[0])
    return "unknown"


class _BodyTooLarge(Exception):
    pass


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        trace_id = new_trace_id()
        scope.setdefault("state", {})["trace_id"] = trace_id
        context_token = trace_id_var.set(trace_id)
        started_at = time.perf_counter()
        logger = structlog.get_logger("http.request")
        path = str(scope.get("path", ""))
        method = str(scope.get("method", ""))
        response_started = False
        response_status = 500
        is_docs = path in {
            f"{self.settings.api.prefix}/docs",
            f"{self.settings.api.prefix}/redoc",
        }

        async def send_with_headers(message: Message) -> None:
            nonlocal response_started, response_status
            if message["type"] == "http.response.start":
                response_started = True
                response_status = int(message["status"])
                headers = MutableHeaders(scope=message)
                headers["X-Trace-Id"] = trace_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                headers["X-Frame-Options"] = "DENY"
                if "content-security-policy" not in headers:
                    headers["Content-Security-Policy"] = DOCS_CSP if is_docs else API_CSP
                headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                if self.settings.security.hsts_enabled:
                    headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
                if path.startswith(self.settings.api.prefix):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception:
            logger.exception(
                "request_failed",
                method=method,
                path=path,
                trace_id=trace_id,
                client=client_address(scope),
            )
            if not response_started:
                response = JSONResponse(
                    status_code=500,
                    content=error_payload(
                        ErrorCode.INTERNAL_ERROR.value,
                        "Внутренняя ошибка сервера",
                        {},
                        trace_id,
                    ),
                )
                await response(scope, receive, send_with_headers)
        finally:
            duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
            logger.info(
                "request_completed",
                method=method,
                path=path,
                status=response_status,
                duration_ms=duration_ms,
                client=client_address(scope),
                trace_id=trace_id,
            )
            trace_id_var.reset(context_token)


class BodyLimitMiddleware:
    def __init__(
        self, app: ASGIApp, max_bytes: int, multipart_max_bytes: int | None = None
    ) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.multipart_max_bytes = multipart_max_bytes or max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        content_type = Headers(scope=scope).get("content-type", "").lower()
        effective_limit = (
            self.multipart_max_bytes
            if content_type.startswith("multipart/form-data")
            else self.max_bytes
        )
        content_length = Headers(scope=scope).get("content-length")
        if content_length is not None:
            try:
                declared_length = int(content_length)
            except ValueError:
                declared_length = 0
            if declared_length > effective_limit:
                await self._reject(scope, receive, send, effective_limit)
                return
        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > effective_limit:
                    raise _BodyTooLarge
            return message

        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLarge:
            if response_started:
                raise
            await self._reject(scope, receive, send, effective_limit)

    async def _reject(self, scope: Scope, receive: Receive, send: Send, limit: int) -> None:
        response = JSONResponse(
            status_code=413,
            content=error_payload(
                ErrorCode.PAYLOAD_TOO_LARGE.value,
                "Размер тела запроса превышен",
                {"max_bytes": limit},
                scope_trace_id(scope),
            ),
        )
        await response(scope, receive, send)


class ApiRateLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        settings: Settings,
        limiter: RateLimiter,
    ) -> None:
        self.app = app
        self.settings = settings
        self.limiter = limiter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = str(scope.get("path", ""))
        if not path.startswith(f"{self.settings.api.prefix}/"):
            await self.app(scope, receive, send)
            return
        result = await self.limiter.check(
            f"api:{client_address(scope)}",
            limit=self.settings.security.rate_limit.api_per_minute,
            window_seconds=self.settings.security.rate_limit.window_seconds,
        )
        if not result.allowed:
            response = JSONResponse(
                status_code=429,
                content=error_payload(
                    ErrorCode.RATE_LIMITED.value,
                    "Превышен лимит запросов",
                    {"retry_after_seconds": result.retry_after_seconds},
                    scope_trace_id(scope),
                ),
                headers={"Retry-After": str(result.retry_after_seconds)},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


class McpAuthMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        settings: Settings,
        container: Container,
        session_factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self.app = app
        self.settings = settings
        self.container = container
        self.session_factory = session_factory

    def _is_mcp_path(self, path: str) -> bool:
        base = self.settings.api.mcp_path
        return path == base or path == f"{base}/" or path.startswith(f"{base}/")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._is_mcp_path(str(scope.get("path", ""))):
            await self.app(scope, receive, send)
            return
        authorization = Headers(scope=scope).get("authorization", "")
        scheme, _, raw_key = authorization.partition(" ")
        if scheme.lower() != "bearer" or not raw_key.strip():
            await self._reject(scope, receive, send)
            return
        async with self.session_factory() as session, session.begin():
            principal = await self.container.api_keys.authenticate(session, raw_key.strip())
        if principal is None:
            await self._reject(scope, receive, send)
            return
        context_token = mcp_principal_var.set(principal)
        try:
            await self.app(scope, receive, send)
        finally:
            mcp_principal_var.reset(context_token)

    async def _reject(self, scope: Scope, receive: Receive, send: Send) -> None:
        response = JSONResponse(
            status_code=401,
            content=error_payload(
                ErrorCode.UNAUTHORIZED.value,
                "Ключ агента не передан или недействителен",
                {},
                scope_trace_id(scope),
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )
        await response(scope, receive, send)
