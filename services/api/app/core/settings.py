import re
from functools import lru_cache
from typing import Any, Literal
from urllib.parse import urlparse
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DEV_SECRET_KEY = "dev-only-secret-key-change-me-0123456789"
DEFAULT_LLM_SESSION_ID = f"uiforge-{uuid4().hex}"
_HOST_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_HOSTNAME_RE = re.compile(rf"^{_HOST_LABEL}(?:\.{_HOST_LABEL})*$")


def _normalize_trusted_host(value: str) -> str:
    cleaned = value.strip()
    if not cleaned or "*" in cleaned:
        raise ValueError(f"Некорректный доверенный хост: {value!r}")
    parsed = urlparse(cleaned if "://" in cleaned else f"//{cleaned}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"Учётные данные в доверенном хосте запрещены: {value!r}")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"Некорректный порт доверенного хоста: {value!r}") from exc
    host = (parsed.hostname or "").lower().rstrip(".")
    if len(host) > 253 or not _HOSTNAME_RE.fullmatch(host):
        raise ValueError(f"Некорректный доверенный хост: {value!r}")
    return host


class NestedSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LlmSettings(NestedSettings):
    base_url: str = "https://opencode.ai/zen/go/v1"
    api_key: SecretStr | None = None
    model: str = "deepseek-v4.1-flash"
    session_id: str = DEFAULT_LLM_SESSION_ID
    max_output_tokens: int = Field(default=40000, ge=256)
    reasoning_effort: Literal["low", "medium", "high"] | None = "low"
    trusted_hosts: list[str] = Field(default_factory=list)
    timeout_seconds: float = Field(default=600.0, ge=1.0, le=600.0)
    max_attempts: int = Field(default=3, ge=1, le=10)
    backoff_seconds: float = Field(default=1.0, ge=0.0, le=30.0)

    @field_validator("trusted_hosts")
    @classmethod
    def normalize_trusted_hosts(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in values:
            host = _normalize_trusted_host(value)
            if host not in normalized:
                normalized.append(host)
        return normalized

    @field_validator("api_key", mode="before")
    @classmethod
    def empty_api_key_to_none(cls, value: Any) -> Any:
        if value == "":
            return None
        return value

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("LLM base_url должен быть адресом http:// или https://")
        return value.rstrip("/")

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or any(char.isspace() for char in cleaned):
            raise ValueError("LLM session_id должен быть непустым и без пробелов")
        return cleaned


class ServicesSettings(NestedSettings):
    frontend_url: str = "http://localhost:3000"
    background_jobs_enabled: bool = True

    @field_validator("frontend_url")
    @classmethod
    def validate_frontend_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("frontend_url должен быть адресом http:// или https://")
        return value.rstrip("/")


class ApiSettings(NestedSettings):
    title: str = "UI Forge API"
    version: str = "0.1.0"
    prefix: str = "/api/v1"
    mcp_path: str = "/mcp"
    docs_enabled: bool = True
    max_body_bytes: int = Field(default=2 * 1024 * 1024, ge=4096)
    multipart_max_body_bytes: int = Field(default=64 * 1024 * 1024, ge=4096)

    @field_validator("prefix")
    @classmethod
    def validate_prefix(cls, value: str) -> str:
        cleaned = value.rstrip("/")
        if not cleaned.startswith("/") or len(cleaned) < 2:
            raise ValueError("API prefix должен начинаться с '/' и не быть пустым")
        return cleaned

    @field_validator("mcp_path")
    @classmethod
    def validate_mcp_path(cls, value: str) -> str:
        cleaned = value.rstrip("/")
        if not cleaned.startswith("/") or len(cleaned) < 2:
            raise ValueError("mcp_path должен начинаться с '/' и не быть пустым")
        return cleaned


class RateLimitSettings(NestedSettings):
    enabled: bool = True
    api_per_minute: int = Field(default=600, ge=1)
    auth_attempts_per_minute: int = Field(default=10, ge=1)
    window_seconds: int = Field(default=60, ge=1, le=3600)


class StorageSettings(NestedSettings):
    root: str = "var/storage"

    @field_validator("root")
    @classmethod
    def validate_root(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "\x00" in cleaned:
            raise ValueError("storage.root должен быть непустым путём")
        return cleaned


class PipelineSettings(NestedSettings):
    max_references: int = Field(default=50, ge=1, le=50)
    max_reference_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=10 * 1024 * 1024)
    max_prompt_chars: int = Field(default=4000, ge=1, le=20000)
    generations_per_minute: int = Field(default=20, ge=1)
    worker_interval_seconds: float = Field(default=1.0, ge=0.05, le=60.0)
    worker_batch_size: int = Field(default=2, ge=1, le=20)
    code_agent: Literal["deterministic", "llm"] = "deterministic"
    checklist_max_iterations: int = Field(default=2, ge=0, le=5)


class MediaAssetsSettings(NestedSettings):
    mcp_url: str = ""
    mcp_token: SecretStr | None = None
    timeout_s: float = Field(default=20.0, ge=0.5, le=60.0)
    enabled: bool = True
    max_requests_per_kit: int = Field(default=40, ge=0, le=1000)
    trusted_hosts: list[str] = Field(default_factory=list)

    @field_validator("mcp_url")
    @classmethod
    def validate_mcp_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            return ""
        parsed = urlparse(cleaned)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("MCP media assets mcp_url должен быть адресом http:// или https://")
        return cleaned

    @field_validator("mcp_token", mode="before")
    @classmethod
    def empty_mcp_token_to_none(cls, value: Any) -> Any:
        if value == "":
            return None
        return value

    @field_validator("trusted_hosts")
    @classmethod
    def normalize_trusted_hosts(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in values:
            host = _normalize_trusted_host(value)
            if host not in normalized:
                normalized.append(host)
        return normalized


class SecuritySettings(NestedSettings):
    secret_key: SecretStr = SecretStr(DEFAULT_DEV_SECRET_KEY)
    jwt_issuer: str = "uiforge"
    jwt_audience: str = "uiforge-api"
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=86400)
    refresh_token_ttl_seconds: int = Field(default=2592000, ge=300, le=31536000)
    cookie_secure: bool = True
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None
    session_cookie_name: str = "uiforge_refresh"
    csrf_cookie_name: str = "uiforge_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    invitation_ttl_hours: int = Field(default=168, ge=1, le=720)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    hsts_enabled: bool = True
    rate_limit: RateLimitSettings = Field(default_factory=RateLimitSettings)

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("secret_key должен быть не короче 32 символов")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: list[str]) -> list[str]:
        origins: list[str] = []
        for origin in value:
            if "*" in origin or origin == "null":
                raise ValueError("CORS не допускает '*' и 'null' в качестве origin")
            parsed = urlparse(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.path not in {"", "/"}
            ):
                raise ValueError(f"CORS origin должен быть вида scheme://host[:port]: {origin!r}")
            if parsed.query or parsed.fragment or parsed.username or parsed.password:
                raise ValueError(
                    f"CORS origin не должен содержать параметры и учётные данные: {origin!r}"
                )
            normalized = f"{parsed.scheme}://{parsed.netloc}"
            if normalized not in origins:
                origins.append(normalized)
        return origins

    @model_validator(mode="after")
    def validate_cookie_flags(self) -> "SecuritySettings":
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("cookie_samesite=none требует cookie_secure=true")
        return self


class DatabaseSettings(NestedSettings):
    url: str = "postgresql+asyncpg://uiforge:uiforge@localhost:5432/uiforge"
    echo: bool = False
    pool_size: int = Field(default=5, ge=1)
    max_overflow: int = Field(default=10, ge=0)
    pool_timeout_seconds: float = Field(default=30.0, gt=0)
    pool_recycle_seconds: int = Field(default=1800, ge=60)

    @field_validator("url")
    @classmethod
    def validate_async_driver(cls, value: str) -> str:
        if not value.startswith(("postgresql+asyncpg://", "sqlite+aiosqlite://")):
            raise ValueError(
                "database.url должен использовать postgresql+asyncpg:// или sqlite+aiosqlite://"
            )
        return value


class PlategaSettings(NestedSettings):
    merchant_id: str | None = None
    secret: SecretStr | None = None
    base_url: str = "https://api.platega.io"
    webhook_secret: SecretStr | None = None
    return_url: str | None = None
    failed_url: str | None = None
    allowed_return_hosts: list[str] = Field(default_factory=list)
    timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)

    @field_validator("merchant_id", mode="before")
    @classmethod
    def empty_merchant_to_none(cls, value: Any) -> Any:
        if value == "":
            return None
        return value

    @field_validator("secret", "webhook_secret", mode="before")
    @classmethod
    def empty_secret_to_none(cls, value: Any) -> Any:
        if value == "":
            return None
        return value

    @field_validator("return_url", "failed_url", mode="before")
    @classmethod
    def empty_url_to_none(cls, value: Any) -> Any:
        if value == "":
            return None
        return value

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Platega base_url должен быть адресом http:// или https://")
        return value.rstrip("/")

    @field_validator("return_url", "failed_url")
    @classmethod
    def validate_return_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlparse(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError("Адрес возврата Platega должен быть http(s) без учётных данных")
        return value

    @field_validator("allowed_return_hosts")
    @classmethod
    def validate_allowed_hosts(cls, value: list[str]) -> list[str]:
        hosts: list[str] = []
        for host in value:
            cleaned = host.strip().lower()
            if not cleaned or cleaned == "*" or "/" in cleaned or ":" in cleaned or " " in cleaned:
                raise ValueError(f"Некорректный хост возврата: {host!r}")
            if cleaned not in hosts:
                hosts.append(cleaned)
        return hosts

    @model_validator(mode="after")
    def validate_credentials(self) -> "PlategaSettings":
        if self.merchant_id is not None and (self.secret is None or self.webhook_secret is None):
            raise ValueError("Для Platega задайте merchant_id, secret и webhook_secret вместе")
        return self


class BillingSettings(NestedSettings):
    webhook_attempts_per_minute: int = Field(default=120, ge=1)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="UIFORGE_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        case_sensitive=False,
    )

    environment: Literal["development", "test", "production"] = "development"
    enabled_modules: list[str] = Field(
        default_factory=lambda: [
            "identity",
            "workspaces",
            "audit",
            "pipeline",
            "presets",
            "export",
            "billing",
        ]
    )
    llm: LlmSettings = Field(default_factory=LlmSettings)
    services: ServicesSettings = Field(default_factory=ServicesSettings)
    api: ApiSettings = Field(default_factory=ApiSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    platega: PlategaSettings = Field(default_factory=PlategaSettings)
    billing: BillingSettings = Field(default_factory=BillingSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    pipeline: PipelineSettings = Field(default_factory=PipelineSettings)
    media_assets: MediaAssetsSettings = Field(default_factory=MediaAssetsSettings)

    @field_validator("enabled_modules")
    @classmethod
    def validate_enabled_modules(cls, value: list[str]) -> list[str]:
        modules: list[str] = []
        for module in value:
            candidate = module.strip()
            if (
                not candidate
                or not candidate.replace("_", "").isalnum()
                or not candidate[0].islower()
            ):
                raise ValueError(f"Некорректное имя модуля: {module!r}")
            if candidate not in modules:
                modules.append(candidate)
        return modules

    @model_validator(mode="after")
    def validate_production_environment(self) -> "Settings":
        if self.environment == "production":
            if self.security.secret_key.get_secret_value() == DEFAULT_DEV_SECRET_KEY:
                raise ValueError("В production задайте собственный UIFORGE_SECURITY__SECRET_KEY")
            if not self.security.cookie_secure:
                raise ValueError("В production cookie_secure должен быть true")
        return self

    def safe_dump(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


@lru_cache
def get_settings() -> Settings:
    return Settings()
