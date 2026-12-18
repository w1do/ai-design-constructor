from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.mcp.scopes import ApiKeyScope

NormalizedEmail = Annotated[
    EmailStr,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=320),
]


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: NormalizedEmail = Field(description="Email пользователя")
    password: SecretStr = Field(min_length=10, max_length=128, description="Пароль, от 10 символов")
    display_name: str | None = Field(
        default=None, max_length=120, description="Отображаемое имя; по умолчанию часть email"
    )

    @field_validator("display_name", mode="before")
    @classmethod
    def strip_display_name(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: NormalizedEmail = Field(description="Email пользователя")
    password: SecretStr = Field(min_length=1, max_length=128, description="Пароль")


class RegisterResponse(BaseModel):
    status: Literal["registered"] = Field(default="registered", description="Результат регистрации")


class TokenResponse(BaseModel):
    access_token: str = Field(description="JWT для заголовка Authorization")
    token_type: Literal["bearer"] = Field(default="bearer", description="Тип токена")
    expires_in: int = Field(description="Срок жизни access-токена в секундах")
    expires_at: datetime = Field(description="Момент истечения access-токена")
    csrf_token: str = Field(description="Токен для заголовка CSRF на cookie-эндпоинтах")


class LogoutResponse(BaseModel):
    status: Literal["logged_out"] = Field(default="logged_out", description="Результат выхода")


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор пользователя")
    email: str = Field(description="Email пользователя")
    display_name: str = Field(description="Отображаемое имя")


class ApiKeyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)] = (
        Field(description="Название ключа")
    )
    scopes: list[ApiKeyScope] = Field(
        min_length=1,
        max_length=16,
        description=(
            "Scope-ы ключа: workspaces.view, workspaces.manage, members.manage, branding.manage"
        ),
    )

    @model_validator(mode="after")
    def deduplicate_scopes(self) -> "ApiKeyCreateRequest":
        self.scopes = list(dict.fromkeys(self.scopes))
        return self


class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор ключа")
    name: str = Field(description="Название ключа")
    prefix: str = Field(description="Префикс ключа для его узнавания")
    scopes: list[str] = Field(description="Scope-ы ключа")
    created_at: datetime = Field(description="Когда ключ выпущен")
    last_used_at: datetime | None = Field(description="Последнее использование ключа")
    revoked_at: datetime | None = Field(description="Когда ключ отозван")


class ApiKeyCreatedResponse(ApiKeyResponse):
    key: str = Field(description="Значение ключа; показывается один раз")
