import json
from typing import Any

import pytest
from app.core.contracts import MembershipRole
from app.core.rbac import ROLE_PERMISSIONS, Permission, role_has_permission
from app.core.registry import ModuleConfigurationError, ModuleContext, load_modules
from app.core.settings import (
    DEFAULT_DEV_SECRET_KEY,
    DatabaseSettings,
    LlmSettings,
    PlategaSettings,
    RateLimitSettings,
    SecuritySettings,
    ServicesSettings,
    Settings,
    StorageSettings,
)
from pydantic import SecretStr, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from support import (
    DEFAULT_PASSWORD,
    TEST_SECRET_KEY,
    build_settings,
    create_account,
    make_client,
    register_user,
    running_app,
)


def test_settings_defaults_and_llm_configuration() -> None:
    settings = Settings(_env_file=None)
    assert settings.llm.base_url == "https://opencode.ai/zen/go/v1"
    assert settings.llm.model == "deepseek-v4.1-flash"
    assert settings.llm.session_id.startswith("uiforge-")
    assert settings.llm.max_output_tokens == 40000
    assert settings.llm.reasoning_effort == "low"
    assert settings.llm.api_key is None
    assert settings.api.prefix == "/api/v1"
    assert settings.api.mcp_path == "/mcp"
    assert settings.security.access_token_ttl_seconds == 900
    assert settings.security.refresh_token_ttl_seconds == 2592000
    assert settings.security.invitation_ttl_hours == 168
    assert settings.platega.base_url == "https://api.platega.io"
    assert settings.enabled_modules == [
        "identity",
        "workspaces",
        "audit",
        "pipeline",
        "presets",
        "export",
        "billing",
    ]
    assert settings.llm.timeout_seconds == 600.0


def test_settings_reads_nested_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UIFORGE_SECURITY__ACCESS_TOKEN_TTL_SECONDS", "1200")
    monkeypatch.setenv("UIFORGE_LLM__MODEL", "custom-model")
    monkeypatch.setenv("UIFORGE_LLM__API_KEY", "sk-env-secret")
    monkeypatch.setenv("UIFORGE_LLM__TRUSTED_HOSTS", '["HTTPS://API.Example.COM:443/v1"]')
    monkeypatch.setenv("UIFORGE_ENABLED_MODULES", '["identity","audit"]')
    monkeypatch.setenv("UIFORGE_SECURITY__CORS_ORIGINS", '["https://app.example.com"]')
    monkeypatch.setenv("UIFORGE_SECURITY__COOKIE_SAMESITE", "none")
    monkeypatch.setenv("UIFORGE_SECURITY__COOKIE_SECURE", "true")
    settings = Settings(_env_file=None)
    assert settings.security.access_token_ttl_seconds == 1200
    assert settings.llm.model == "custom-model"
    assert settings.llm.api_key is not None
    assert settings.llm.api_key.get_secret_value() == "sk-env-secret"
    assert settings.llm.trusted_hosts == ["api.example.com"]
    assert settings.enabled_modules == ["identity", "audit"]
    assert settings.security.cors_origins == ["https://app.example.com"]
    assert settings.security.cookie_samesite == "none"
    assert settings.security.cookie_secure is True


def test_llm_trusted_hosts_are_normalized() -> None:
    settings = LlmSettings(
        trusted_hosts=[
            " HTTPS://OpenCode.AI:443/v1/ ",
            "opencode.ai:8443",
            "Example.com/path",
            "opencode.ai",
        ]
    )
    assert settings.trusted_hosts == ["opencode.ai", "example.com"]


@pytest.mark.parametrize(
    "host",
    [
        "",
        "*",
        "*.example.com",
        "bad host",
        "user@example.com",
        "http://",
        "example.com:bad",
        "_service.example.com",
    ],
)
def test_llm_trusted_hosts_reject_invalid_values(host: str) -> None:
    with pytest.raises(ValidationError):
        LlmSettings(trusted_hosts=[host])


def test_settings_reject_unknown_env_and_invalid_values() -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate({"unknown_setting": "1"})
    with pytest.raises(ValidationError):
        SecuritySettings(cors_origins=["*"])
    with pytest.raises(ValidationError):
        SecuritySettings(cors_origins=["http://localhost:3000/path"])
    with pytest.raises(ValidationError):
        SecuritySettings(secret_key=SecretStr("too-short"))
    with pytest.raises(ValidationError):
        SecuritySettings(cookie_samesite="none", cookie_secure=False)
    with pytest.raises(ValidationError):
        PlategaSettings(merchant_id="merchant", secret=SecretStr("secret"))
    with pytest.raises(ValidationError):
        LlmSettings(base_url="ftp://example.com")
    with pytest.raises(ValidationError):
        LlmSettings(max_output_tokens=255)
    with pytest.raises(ValidationError):
        LlmSettings(session_id=" ")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database={"url": "postgresql://user:pass@localhost/db"})
    with pytest.raises(ValidationError):
        Settings(_env_file=None, enabled_modules=["Bad-Module"])


def test_settings_production_requires_real_secret_and_secure_cookies() -> None:
    production = Settings(
        _env_file=None,
        environment="production",
        security=SecuritySettings(
            secret_key=SecretStr("production-secret-key-0123456789abcdef"),
            cookie_secure=True,
        ),
    )
    assert production.environment == "production"
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="production",
            security=SecuritySettings(secret_key=SecretStr(DEFAULT_DEV_SECRET_KEY)),
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="production",
            security=SecuritySettings(
                secret_key=SecretStr("production-secret-key-0123456789abcdef"),
                cookie_secure=False,
            ),
        )


def test_settings_mask_secrets() -> None:
    settings = Settings(
        _env_file=None,
        llm=LlmSettings(api_key=SecretStr("sk-very-secret-value")),
        platega=PlategaSettings(
            merchant_id="merchant-1",
            secret=SecretStr("platega-secret-value"),
            webhook_secret=SecretStr("webhook-secret-value"),
        ),
        security=SecuritySettings(secret_key=SecretStr("jwt-secret-value-0123456789abcdefghij")),
    )
    dumped = json.dumps(settings.safe_dump())
    assert "sk-very-secret-value" not in dumped
    assert "platega-secret-value" not in dumped
    assert "webhook-secret-value" not in dumped
    assert "jwt-secret-value-0123456789abcdefghij" not in dumped
    assert "**********" in dumped
    representation = repr(settings)
    assert "sk-very-secret-value" not in representation
    assert "jwt-secret-value-0123456789abcdefghij" not in representation


async def test_request_logs_are_json_and_hide_secrets(capsys: pytest.CaptureFixture[str]) -> None:
    async with running_app(build_settings()) as app:
        async with make_client(app) as client:
            email = "logs@example.com"
            await register_user(client, email, display_name="Логи")
            login = await client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": DEFAULT_PASSWORD},
            )
            assert login.status_code == 200
            token = str(login.json()["data"]["access_token"])
            await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    captured = capsys.readouterr().out
    lines = [line for line in captured.splitlines() if line.strip().startswith("{")]
    assert lines
    for line in lines:
        json.loads(line)
    assert DEFAULT_PASSWORD not in captured
    assert token not in captured
    completed = [json.loads(line) for line in lines if "request_completed" in line]
    assert any(item.get("path") == "/api/v1/auth/login" for item in completed)
    assert any(item.get("trace_id") for item in completed)


def test_rbac_matrix() -> None:
    admin = ROLE_PERMISSIONS[MembershipRole.ADMIN]
    editor = ROLE_PERMISSIONS[MembershipRole.EDITOR]
    viewer = ROLE_PERMISSIONS[MembershipRole.VIEWER]
    assert admin == frozenset(Permission)
    assert {Permission.PROJECT_WRITE, Permission.PRESET_WRITE, Permission.EXPORT_CREATE} <= editor
    assert not (
        {Permission.MEMBERS_MANAGE, Permission.BRANDING_MANAGE, Permission.API_KEYS_MANAGE} & editor
    )
    assert viewer <= editor < admin
    assert not any(
        permission.value.endswith((".write", ".manage", ".create")) for permission in viewer
    )
    assert role_has_permission(MembershipRole.ADMIN, Permission.BRANDING_MANAGE)
    assert not role_has_permission(MembershipRole.VIEWER, Permission.PROJECT_WRITE)


def test_unknown_module_fails_fast(settings: Settings) -> None:
    broken = settings.model_copy(update={"enabled_modules": ["identity", "unknown_module"]})
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(engine)
    context = ModuleContext(settings=broken, session_factory=factory)
    with pytest.raises(ModuleConfigurationError):
        load_modules(context)


async def test_app_without_workspaces_module_has_no_workspace_routes() -> None:
    settings = build_settings(enabled_modules=["identity", "audit"])
    async with running_app(settings) as app:
        async with make_client(app) as client:
            email = "nomodule@example.com"
            assert (await register_user(client, email)).status_code == 201
            login = await client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": DEFAULT_PASSWORD},
            )
            assert login.status_code == 200
            token = login.json()["data"]["access_token"]
            response = await client.get(
                "/api/v1/workspaces", headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 404
            assert response.json()["error"]["code"] == "not_found"


async def test_default_modules_serve_projects_presets_and_billing(tmp_path: Any) -> None:
    settings = Settings(
        _env_file=None,
        environment="test",
        database=DatabaseSettings(url="sqlite+aiosqlite:///:memory:"),
        security=SecuritySettings(
            secret_key=SecretStr(TEST_SECRET_KEY),
            cookie_secure=False,
            rate_limit=RateLimitSettings(
                enabled=True,
                api_per_minute=1000,
                auth_attempts_per_minute=1000,
            ),
        ),
        services=ServicesSettings(frontend_url="http://frontend.test"),
        storage=StorageSettings(root=str(tmp_path / "storage")),
    )
    async with running_app(settings) as app:
        account = await create_account(app)
        try:
            for path in (
                "/api/v1/projects",
                "/api/v1/presets",
                "/api/v1/billing/subscription",
            ):
                response = await account.client.get(path, headers=account.headers())
                assert response.status_code == 200
        finally:
            await account.client.aclose()
