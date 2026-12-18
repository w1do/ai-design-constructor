from collections.abc import Mapping
from enum import StrEnum


class ApiKeyScope(StrEnum):
    WORKSPACES_VIEW = "workspaces.view"
    WORKSPACES_MANAGE = "workspaces.manage"
    MEMBERS_MANAGE = "members.manage"
    BRANDING_MANAGE = "branding.manage"


ALL_SCOPES: tuple[ApiKeyScope, ...] = tuple(ApiKeyScope)

SCOPE_DESCRIPTIONS: Mapping[ApiKeyScope, str] = {
    ApiKeyScope.WORKSPACES_VIEW: "Чтение workspace, участников, брендирования и ключей",
    ApiKeyScope.WORKSPACES_MANAGE: "Создание и изменение workspace, просмотр ключей",
    ApiKeyScope.MEMBERS_MANAGE: "Приглашения, смена ролей и удаление участников",
    ApiKeyScope.BRANDING_MANAGE: "Изменение названия, темы и логотипа workspace",
}
