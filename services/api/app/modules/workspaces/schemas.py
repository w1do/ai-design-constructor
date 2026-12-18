from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.core.contracts import MembershipRole

WorkspaceName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
WorkspaceSlug = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        pattern=r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$",
    ),
]
InviteEmail = Annotated[
    EmailStr, StringConstraints(strip_whitespace=True, to_lower=True, max_length=320)
]
ThemeKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]
HexColor = Annotated[str, StringConstraints(pattern=r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")]
ThemeTokens = Annotated[
    dict[ThemeKey, HexColor],
    Field(max_length=64, description="Токены цветов темы: имя токена и hex-цвет"),
]
BrandDisplayName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class WorkspaceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: WorkspaceName = Field(description="Название workspace")
    slug: WorkspaceSlug | None = Field(
        default=None, description="Слаг workspace; не передан — строится из названия"
    )


class WorkspaceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: WorkspaceName = Field(description="Новое название workspace")


class WorkspaceResponse(BaseModel):
    id: UUID = Field(description="Идентификатор workspace")
    name: str = Field(description="Название workspace")
    slug: str = Field(description="Слаг workspace")
    role: MembershipRole | None = Field(description="Роль текущего пользователя в workspace")
    created_at: datetime = Field(description="Когда workspace создан")
    updated_at: datetime = Field(description="Когда workspace изменён")


class MemberResponse(BaseModel):
    user_id: UUID = Field(description="Идентификатор пользователя")
    email: str = Field(description="Email участника")
    display_name: str = Field(description="Имя участника")
    role: MembershipRole = Field(description="Роль в workspace")
    joined_at: datetime = Field(description="Когда участник добавлен")


class MemberRoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: MembershipRole = Field(description="Новая роль: admin, editor или viewer")


class InvitationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: InviteEmail = Field(description="Email приглашаемого")
    role: MembershipRole = Field(description="Роль приглашаемого: admin, editor или viewer")


class InvitationResponse(BaseModel):
    id: UUID = Field(description="Идентификатор приглашения")
    email: str = Field(description="Email приглашаемого")
    role: MembershipRole = Field(description="Роль приглашаемого")
    expires_at: datetime = Field(description="Срок действия приглашения")
    expired: bool = Field(description="Срок действия истёк")
    created_at: datetime = Field(description="Когда приглашение создано")


class InvitationCreatedResponse(InvitationResponse):
    token: str = Field(description="Одноразовый токен приглашения; показывается один раз")
    accept_url: str = Field(description="Ссылка для принятия приглашения")


class InvitationAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=512, description="Токен приглашения")


class InvitationAcceptResponse(BaseModel):
    workspace: WorkspaceResponse = Field(description="Workspace, куда приглашён пользователь")
    role: MembershipRole = Field(description="Выданная роль")


class BrandingUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: BrandDisplayName | None = Field(
        default=None, description="Отображаемое название; null очищает значение"
    )
    theme: ThemeTokens | None = Field(
        default=None, description="Токены цветов темы; null очищает тему"
    )


class BrandingResponse(BaseModel):
    workspace_id: UUID = Field(description="Идентификатор workspace")
    display_name: str | None = Field(description="Отображаемое название")
    theme: dict[str, str] = Field(description="Токены цветов темы")
    logo_url: str | None = Field(description="Путь к логотипу workspace")
    logo_content_type: str | None = Field(description="Тип логотипа")
    logo_size_bytes: int | None = Field(description="Размер логотипа в байтах")
    logo_updated_at: datetime | None = Field(description="Когда логотип обновлён")
    updated_at: datetime | None = Field(description="Когда брендирование обновлено")
    white_label_available: bool = Field(description="Доступен ли White Label на тарифе workspace")
