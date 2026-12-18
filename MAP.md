# Карта

## Точки входа

- ASGI-приложение: `services/api/app/main.py`, фабрика — `services/api/app/application.py`.
- Настройки: `services/api/app/core/settings.py`.
- Миграции: `services/api/alembic.ini`, `services/api/migrations/env.py`.
- Тесты: `services/api/tests`, общие фикстуры — `conftest.py` и `support.py`.

## Фичи

| Фича | Модуль | Файлы | REST | MCP |
| --- | --- | --- | --- | --- |
| Регистрация и вход | identity | `modules/identity/{routes,service,repository,schemas,models}.py` | `POST /api/v1/auth/register`, `POST /api/v1/auth/login` | — |
| Refresh-сессии и CSRF | identity | `modules/identity/service.py`, `core/csrf.py`, `core/tokens.py` | `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout` | — |
| Текущий пользователь | identity | `core/dependencies.py`, `modules/identity/routes.py` | `GET /api/v1/auth/me` | — |
| Ключи агента | identity | `modules/identity/{routes,service,repository,schemas,tools}.py` | `GET/POST /api/v1/api-keys`, `DELETE /api/v1/api-keys/{api_key_id}` | `api_keys_list` |
| MCP авторизация | identity + core | `modules/identity/ports.py`, `core/middleware.py` | — | все инструменты |
| Workspace | workspaces | `modules/workspaces/{routes,workspace_service,repository,schemas,serializers}.py` | `GET/POST /api/v1/workspaces`, `GET/PATCH /api/v1/workspaces/current` | `workspaces_list`, `workspaces_show`, `workspaces_create`, `workspaces_update` |
| Участники и роли | workspaces | `modules/workspaces/{membership_service,routes}.py`, `core/rbac.py` | `GET /api/v1/workspaces/current/members`, `PATCH/DELETE .../members/{user_id}` | `members_list`, `members_change_role`, `members_remove` |
| Приглашения | workspaces | `modules/workspaces/{invitation_service,routes}.py` | `POST/GET /api/v1/workspaces/current/invitations`, `POST /api/v1/invitations/accept` | `members_invite` |
| Брендирование | workspaces | `modules/workspaces/{branding_service,logo,routes}.py` | `GET/PATCH /api/v1/workspaces/current/branding`, `GET/PUT .../branding/logo`, `GET .../white-label` | `branding_show`, `branding_update` |
| Проекты и референсы | pipeline | `modules/pipeline/{project_service,reference_service,routes,tools,repository}.py`, `core/storage.py` | `GET/POST /api/v1/projects`, `GET/PATCH/DELETE /api/v1/projects/{project_id}`, `POST/GET .../references` | `projects_list`, `projects_show`, `projects_create`, `projects_update`, `projects_delete`, `projects_reference_upload`, `projects_references_list` |
| Генерация | pipeline | `modules/pipeline/{generation_service,generation_worker,llm,code_agent,routes,tools}.py` | `POST/GET /api/v1/projects/{project_id}/generations`, `GET .../generations/{run_id}`, `POST .../generations/{run_id}/retry`, `POST /api/v1/llm/check` | `generation_start`, `generation_status`, `generation_retry`, `generations_list`, `llm_check` |
| JSON-спека | pipeline | `modules/pipeline/{spec_service,ports,routes,tools}.py` | `GET/PATCH /api/v1/projects/{project_id}/spec` | `specs_show`, `specs_patch` |
| Пресеты | presets | `modules/presets/{service,repository,routes,tools,serializers}.py` | `GET/POST /api/v1/presets`, `GET /api/v1/presets/{preset_id}`, `POST /api/v1/projects/{project_id}/preset` | `presets_list`, `presets_show`, `presets_create`, `presets_apply` |
| Экспорт | export | `modules/export/{service,repository,routes,tools,models}.py` | `POST /api/v1/projects/{project_id}/exports`, `GET .../exports/{export_id}`, `GET .../exports/{export_id}/download` | `export_build`, `export_download_info` |
| Тарифы, лимиты и оплата | billing | `modules/billing/{catalog,limits,repository,entitlements,service,schemas,serializers,routes,tools}.py` | `GET /api/v1/billing/plans`, `GET /api/v1/billing/subscription`, `POST /api/v1/billing/checkout`, `GET /api/v1/billing/payments`, `POST /api/v1/billing/webhooks/platega` | `billing_plans_list`, `billing_subscription_show`, `billing_checkout_create`, `billing_payments_list` |
| Platega и мок-провайдер | billing | `modules/billing/{platega,mock_provider,providers,security}.py`, `core/contracts.py` (`PaymentProviderPort`) | вебхук Platega | `billing_checkout_create` |
| Аудит | audit | `modules/audit/{models,repository,service,ports,module}.py` | — | — |
| Capabilities | core | `core/mcp/{capabilities,server,tools}.py` | — | `capabilities` |
| Идемпотентность | core | `core/idempotency.py` | — | `workspaces_create`, `members_invite` |
| Ошибки и трассировка | core | `core/{errors,middleware,trace}.py` | все | все |
| Безопасность | core | `core/{middleware,rate_limit,rbac,csrf,tokens,passwords,safe_http}.py` | все | все |
| Модель и миграция | core + modules | `app/models.py`, `migrations/versions/{0001_initial,0002_pipeline,0003_billing}.py` | — | — |
| Пайплайн и порты | core + pipeline | `core/{contracts,storage,background,settings}.py`, `modules/pipeline/` | — | — |

## Слои

1. `routes.py` — валидация входа Pydantic-схемами, зависимость `require_role(...)`, вызов сервиса, сборка ответа. Бизнес-логики нет.
2. Сервисы (`*_service.py`, `service.py`) — правила, проверки, аудит, транзакция.
3. Репозитории — SQLAlchemy-запросы; тенантные принимают `workspace_id` в конструкторе.
4. Модели — `models.py` модуля; все импортируются в `app/models.py`.

## Ядро

- `core/registry.py` — контракт модуля и загрузка по `enabled_modules`.
- `core/contracts.py` — `MembershipRole`, `ActorKind`, `AuditPort`, `UsersPort`, `MembershipsPort`, `EntitlementsPort` (`can_use_white_label`, `check_limit`), `PaymentProviderPort` (`create_payment`, `get_payment`, `verify_callback`), `StoragePort`, `ProjectFilesPort`, `LlmPort`, `CodeAgentPort`, `DesignSystemsPort`, `ApiKeyAuthPort` и заглушки.
- `core/db.py` — `Base`, `UTCDateTime`, engine/session factory и contextvar `request_session`, чтобы порты без сессии работали в транзакции текущего запроса.
- `core/container.py` — собранные зависимости запроса.
- `core/dependencies.py` — `get_session`, `get_current_user`, `get_workspace_access`, `require_role`, `auth_rate_limit`.
- `core/middleware.py` — `RequestContextMiddleware`, `BodyLimitMiddleware`, `ApiRateLimitMiddleware`, `McpAuthMiddleware`.
- `core/mcp/server.py` — `UiForgeMcpServer`, маршрут `/mcp` регистрируется в `application.py`.
- `core/safe_http.py` — `validate_public_url`, `resolve_public_host`, `safe_http_request`; обязателен для любых исходящих URL, включая `base_url` LLM.
- `core/storage.py` — `LocalFileStorage` за `StoragePort`; тенантный путь `workspaces/<workspace_id>/...`.

## Куда смотреть дальше

- REST-контракт и коды ошибок — [docs/api.md](docs/api.md).
- Настройки — [docs/env.md](docs/env.md).
- Роли, приглашения, White Label — [docs/tenancy.md](docs/tenancy.md).
- Тарифы, лимиты, Platega и White Label — [docs/billing.md](docs/billing.md).
- Защита и матрица прав — [docs/security.md](docs/security.md).
- MCP и каталог инструментов — [docs/mcp.md](docs/mcp.md) и [MCP.md](MCP.md).
- Экспорт-пакет для кодового агента — [docs/export-package.md](docs/export-package.md).
- Docker, миграции, CI — [docs/deploy.md](docs/deploy.md).
