import asyncio
import contextlib
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import uuid4

import httpx
from app.application import create_app
from app.core.db import Base
from app.core.settings import (
    ApiSettings,
    DatabaseSettings,
    LlmSettings,
    MediaAssetsSettings,
    PipelineSettings,
    PlategaSettings,
    RateLimitSettings,
    SecuritySettings,
    ServicesSettings,
    Settings,
    StorageSettings,
)
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

TEST_SECRET_KEY = "test-secret-key-with-enough-length-0123456789"
DEFAULT_PASSWORD = "correct-horse-battery"


def build_settings(
    *,
    database_url: str = "sqlite+aiosqlite:///:memory:",
    auth_attempts_per_minute: int = 1000,
    api_per_minute: int = 1000,
    max_body_bytes: int = 2 * 1024 * 1024,
    invitation_ttl_hours: int = 168,
    cookie_secure: bool = False,
    cookie_samesite: Literal["lax", "strict", "none"] = "lax",
    enabled_modules: list[str] | None = None,
    cors_origins: list[str] | None = None,
    llm_api_key: str | None = None,
    llm_base_url: str | None = None,
    llm_trusted_hosts: list[str] | None = None,
    llm_max_attempts: int = 1,
    llm_backoff_seconds: float = 0.0,
    storage_root: str | None = None,
    worker_interval_seconds: float | None = None,
    generations_per_minute: int | None = None,
    multipart_max_body_bytes: int | None = None,
    pipeline_settings: dict[str, Any] | None = None,
    media_assets_settings: dict[str, Any] | None = None,
) -> Settings:
    security = SecuritySettings(
        secret_key=SecretStr(TEST_SECRET_KEY),
        cookie_secure=cookie_secure,
        cookie_samesite=cookie_samesite,
        invitation_ttl_hours=invitation_ttl_hours,
        cors_origins=cors_origins if cors_origins is not None else ["http://localhost:3000"],
        rate_limit=RateLimitSettings(
            enabled=True,
            api_per_minute=api_per_minute,
            auth_attempts_per_minute=auth_attempts_per_minute,
            window_seconds=60,
        ),
    )
    llm_fields: dict[str, Any] = {
        "api_key": SecretStr(llm_api_key) if llm_api_key else None,
        "max_attempts": llm_max_attempts,
        "backoff_seconds": llm_backoff_seconds,
    }
    if llm_base_url is not None:
        llm_fields["base_url"] = llm_base_url
    if llm_trusted_hosts is not None:
        llm_fields["trusted_hosts"] = llm_trusted_hosts
    pipeline_fields: dict[str, Any] = {}
    if worker_interval_seconds is not None:
        pipeline_fields["worker_interval_seconds"] = worker_interval_seconds
    if generations_per_minute is not None:
        pipeline_fields["generations_per_minute"] = generations_per_minute
    if pipeline_settings:
        pipeline_fields.update(pipeline_settings)
    api_fields: dict[str, Any] = {"max_body_bytes": max_body_bytes}
    if multipart_max_body_bytes is not None:
        api_fields["multipart_max_body_bytes"] = multipart_max_body_bytes
    return Settings(
        _env_file=None,
        environment="test",
        enabled_modules=enabled_modules or ["identity", "workspaces", "audit"],
        database=DatabaseSettings(url=database_url),
        security=security,
        services=ServicesSettings(frontend_url="http://frontend.test"),
        api=ApiSettings(**api_fields),
        llm=LlmSettings(**llm_fields),
        platega=PlategaSettings(),
        storage=StorageSettings(**({"root": storage_root} if storage_root else {})),
        pipeline=PipelineSettings(**pipeline_fields),
        media_assets=MediaAssetsSettings(**(media_assets_settings or {})),
    )


@contextlib.asynccontextmanager
async def running_app(
    settings: Settings,
    *,
    port_overrides: dict[type[Any], object] | None = None,
) -> AsyncIterator[FastAPI]:
    application = create_app(settings, port_overrides=port_overrides)
    ready = asyncio.Event()
    stop = asyncio.Event()
    failures: list[BaseException] = []

    async def run_lifespan() -> None:
        try:
            async with application.router.lifespan_context(application):
                ready.set()
                await stop.wait()
        except BaseException as exc:
            failures.append(exc)
            ready.set()

    lifespan_task = asyncio.create_task(run_lifespan())
    await ready.wait()
    if failures:
        raise failures[0]
    try:
        engine = application.state.engine
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield application
    finally:
        stop.set()
        await lifespan_task
        if failures:
            raise failures[0]


def make_client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    )


def auth_headers(token: str, *, workspace_id: str | None = None, **extra: str) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}", **extra}
    if workspace_id is not None:
        headers["X-Workspace-Id"] = workspace_id
    return headers


class ApiError(AssertionError):
    pass


def error_code(response: httpx.Response) -> str:
    body: Any = response.json()
    if not isinstance(body, dict) or "error" not in body:
        raise ApiError(f"Ожидался конверт ошибки: {response.text}")
    code: str = str(body["error"]["code"])
    return code


@dataclass
class Account:
    client: httpx.AsyncClient
    email: str
    password: str
    access_token: str
    refresh_token: str
    csrf_token: str
    user_id: str
    display_name: str
    workspace_id: str | None = None
    workspace_slug: str | None = None
    extra_workspaces: list[str] = field(default_factory=list)

    def headers(
        self, *, workspace: bool = True, extra: dict[str, str] | None = None
    ) -> dict[str, str]:
        workspace_id = self.workspace_id if workspace else None
        return auth_headers(self.access_token, workspace_id=workspace_id, **(extra or {}))

    def workspace_headers(
        self, workspace_id: str, extra: dict[str, str] | None = None
    ) -> dict[str, str]:
        return auth_headers(self.access_token, workspace_id=workspace_id, **(extra or {}))


AccountFactory = Callable[..., Awaitable[Account]]


async def register_user(
    client: httpx.AsyncClient,
    email: str,
    password: str = DEFAULT_PASSWORD,
    display_name: str | None = None,
) -> httpx.Response:
    payload: dict[str, Any] = {"email": email, "password": password}
    if display_name is not None:
        payload["display_name"] = display_name
    response = await client.post("/api/v1/auth/register", json=payload)
    return response


async def login_user(
    client: httpx.AsyncClient, email: str, password: str = DEFAULT_PASSWORD
) -> tuple[dict[str, Any], str, str]:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    if response.status_code != 200:
        raise ApiError(f"Логин не удался: {response.status_code} {response.text}")
    data: dict[str, Any] = response.json()["data"]
    refresh_token = response.cookies.get("uiforge_refresh") or ""
    return data, refresh_token, str(data["csrf_token"])


async def fetch_me(client: httpx.AsyncClient, access_token: str) -> dict[str, Any]:
    response = await client.get("/api/v1/auth/me", headers=auth_headers(access_token))
    if response.status_code != 200:
        raise ApiError(f"GET /auth/me: {response.status_code} {response.text}")
    data: dict[str, Any] = response.json()["data"]
    return data


async def create_account(
    app: FastAPI,
    *,
    email: str | None = None,
    password: str = DEFAULT_PASSWORD,
    display_name: str | None = None,
    create_workspace: bool = True,
    workspace_name: str = "Тестовый workspace",
    workspace_slug: str | None = None,
) -> Account:
    client = make_client(app)
    address = email or f"user-{uuid4().hex[:12]}@example.com"
    registered = await register_user(client, address, password, display_name)
    if registered.status_code != 201:
        raise ApiError(f"Регистрация не удалась: {registered.status_code} {registered.text}")
    tokens, refresh_token, csrf_token = await login_user(client, address, password)
    access_token = str(tokens["access_token"])
    me = await fetch_me(client, access_token)
    account = Account(
        client=client,
        email=address,
        password=password,
        access_token=access_token,
        refresh_token=refresh_token,
        csrf_token=csrf_token,
        user_id=str(me["id"]),
        display_name=str(me["display_name"]),
    )
    if create_workspace:
        payload: dict[str, Any] = {"name": workspace_name}
        if workspace_slug is not None:
            payload["slug"] = workspace_slug
        response = await client.post(
            "/api/v1/workspaces",
            json=payload,
            headers=account.headers(workspace=False),
        )
        if response.status_code != 201:
            raise ApiError(f"Создание workspace: {response.status_code} {response.text}")
        workspace = response.json()["data"]
        account.workspace_id = str(workspace["id"])
        account.workspace_slug = str(workspace["slug"])
    return account


async def create_workspace(account: Account, name: str = "Второй workspace") -> str:
    response = await account.client.post(
        "/api/v1/workspaces",
        json={"name": name},
        headers=account.headers(workspace=False),
    )
    if response.status_code != 201:
        raise ApiError(f"Создание workspace: {response.status_code} {response.text}")
    workspace_id = str(response.json()["data"]["id"])
    account.extra_workspaces.append(workspace_id)
    return workspace_id


async def create_api_key(
    account: Account,
    *,
    scopes: list[str],
    name: str = "Агент",
    workspace_id: str | None = None,
) -> dict[str, Any]:
    response = await account.client.post(
        "/api/v1/api-keys",
        json={"name": name, "scopes": scopes},
        headers=account.workspace_headers(workspace_id or account.workspace_id or ""),
    )
    if response.status_code != 201:
        raise ApiError(f"Создание ключа: {response.status_code} {response.text}")
    data: dict[str, Any] = response.json()["data"]
    return data


async def invite_member(
    account: Account,
    email: str,
    role: str,
    workspace_id: str | None = None,
) -> dict[str, Any]:
    response = await account.client.post(
        "/api/v1/workspaces/current/invitations",
        json={"email": email, "role": role},
        headers=account.workspace_headers(workspace_id or account.workspace_id or ""),
    )
    if response.status_code != 201:
        raise ApiError(f"Приглашение: {response.status_code} {response.text}")
    data: dict[str, Any] = response.json()["data"]
    return data


async def add_member(
    app: FastAPI,
    owner: Account,
    *,
    role: str,
    email: str | None = None,
    workspace_id: str | None = None,
) -> Account:
    address = email or f"member-{uuid4().hex[:12]}@example.com"
    invitation = await invite_member(owner, address, role, workspace_id=workspace_id)
    member = await create_account(app=app, email=address, create_workspace=False)
    response = await member.client.post(
        "/api/v1/invitations/accept",
        json={"token": invitation["token"]},
        headers=member.headers(workspace=False),
    )
    if response.status_code != 200:
        raise ApiError(f"Принятие приглашения: {response.status_code} {response.text}")
    member.workspace_id = workspace_id or owner.workspace_id
    return member


@contextlib.asynccontextmanager
async def opened_session(app: FastAPI) -> AsyncIterator[AsyncSession]:
    async with app.state.session_factory() as session:
        yield session
