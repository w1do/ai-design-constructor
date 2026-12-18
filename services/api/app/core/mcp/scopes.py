from collections.abc import Mapping
from enum import StrEnum


class ApiKeyScope(StrEnum):
    WORKSPACES_VIEW = "workspaces.view"
    WORKSPACES_MANAGE = "workspaces.manage"
    MEMBERS_MANAGE = "members.manage"
    BRANDING_MANAGE = "branding.manage"
    PROJECTS_VIEW = "projects.view"
    PROJECTS_MANAGE = "projects.manage"
    PRESETS_VIEW = "presets.view"
    PRESETS_MANAGE = "presets.manage"
    GENERATION_RUN = "generation.run"
    SPECS_MANAGE = "specs.manage"
    EXPORTS_BUILD = "exports.build"
    LLM_CHECK = "llm.check"
    BILLING_VIEW = "billing.view"
    BILLING_MANAGE = "billing.manage"


ALL_SCOPES: tuple[ApiKeyScope, ...] = tuple(ApiKeyScope)

SCOPE_DESCRIPTIONS: Mapping[ApiKeyScope, str] = {
    ApiKeyScope.WORKSPACES_VIEW: "Чтение workspace, участников, брендирования и ключей",
    ApiKeyScope.WORKSPACES_MANAGE: "Создание и изменение workspace, просмотр ключей",
    ApiKeyScope.MEMBERS_MANAGE: "Приглашения, смена ролей и удаление участников",
    ApiKeyScope.BRANDING_MANAGE: "Изменение названия, темы и логотипа workspace",
    ApiKeyScope.PROJECTS_VIEW: "Чтение проектов, генераций, спек и информации об экспорте",
    ApiKeyScope.PROJECTS_MANAGE: "Создание и изменение проектов, загрузка референсов",
    ApiKeyScope.PRESETS_VIEW: "Чтение пресетов workspace и встроенной библиотеки",
    ApiKeyScope.PRESETS_MANAGE: "Создание пресетов и применение пресета к проекту",
    ApiKeyScope.GENERATION_RUN: "Запуск и повтор генерации дизайн-системы",
    ApiKeyScope.SPECS_MANAGE: "Правка JSON-спеки через JSON Patch",
    ApiKeyScope.EXPORTS_BUILD: "Сборка экспорт-пакета проекта",
    ApiKeyScope.LLM_CHECK: "Проверка соединения с LLM",
    ApiKeyScope.BILLING_VIEW: "Чтение тарифов, подписки, лимитов и платежей",
    ApiKeyScope.BILLING_MANAGE: "Создание платежа и смена тарифа workspace",
}
