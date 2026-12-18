# Архитектура

## Сервисы

Монорепа uv workspace. Корневой `pyproject.toml` объединяет `services/*` и `packages/*`.

- `services/api` — единственный сервис этого этапа: FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic, PostgreSQL (`asyncpg`, в тестах `aiosqlite`), MCP SDK.
- `packages/` — общие пакеты; `packages/design-system` и веб-приложение `apps/web` ведутся отдельными этапами.

Точка входа: `services/api/app/main.py` (`app = create_app()`). Фабрика приложения — `app/application.py`.

## Слои и реестр модулей

Запрос проходит через тонкий роутер модуля (`routes.py`) к сервису, сервис держит доменную логику и работает с репозиторием и моделями. MCP-инструменты (`tools.py`) вызывают те же сервисы, что и REST. Модуль не импортирует соседние модули: общение идёт через порты из `app/core/contracts.py`, которые модуль отдаёт в `ports()` и получает из `Container`.

- `AppModule` (`app/core/registry.py`) объявляет `routers()`, `mcp_tools()`, `ports()`, `background_jobs()` и `requires`.
- `Settings.enabled_modules` перечисляет модули; `load_modules` импортирует `app.modules.<name>.module` и вызывает `create_module(context)`.
- `collect_ports` собирает реализации портов, `validate_requirements` проверяет зависимости модулей. Порты по умолчанию: `FreeEntitlements` (White Label выключен), `NullAudit`, `NoUsers`, `NoMemberships`, `NoApiKeys` — чтобы отключение модуля не ломало ядро.
- `Container` (`app/core/container.py`) хранит настройки, сервис токенов, лимитер, порты и `IdempotencyService`; доступен из зависимостей FastAPI как `ContainerDep`.
- Фоновые задачи: протокол `BackgroundJob` (`app/core/background.py`), супервизор запускает задачи модулей в lifespan при `UIFORGE_SERVICES__BACKGROUND_JOBS_ENABLED=true`. Модуль `pipeline` регистрирует `GenerationWorker`: он забирает queued-прогоны по одному системному запросу и обрабатывает каждый через тенантные репозитории.
- Порты пайплайна в `app/core/contracts.py`: `StoragePort` (по умолчанию `LocalFileStorage`), `LlmPort` (клиент OpenAI-совместимого `/chat/completions`), `CodeAgentPort` (детерминированная генерация через `build_export_package` или опциональный `LlmCodeAgent`), `DesignSystemsPort` (чтение последней спеки и версионирование для `presets`/`export`), `ProjectFilesPort` (ключи файлов экспортов проекта для очистки при удалении, реализация в `export`, по умолчанию `NoProjectFiles`).

Модули:

| Модуль | Что содержит | Порты |
| --- | --- | --- |
| `identity` | пользователи, регистрация/вход, refresh-сессии, ключи агента | `UsersPort`, `ApiKeyAuthPort` |
| `workspaces` | workspace, membership, приглашения, брендирование | `MembershipsPort` |
| `audit` | запись `audit_log` | `AuditPort` |
| `pipeline` | проекты, референсы, генерации, спеки, артефакты, LLM-проверка, фоновый воркер | `DesignSystemsPort`, `CodeAgentPort`, `LlmPort` |
| `presets` | встроенные и пользовательские пресеты, поиск, применение к проекту | — |
| `export` | сборка zip-пакета, манифест полноты, скачивание | — |
| `billing` | тарифы, лимиты и счётчики, подписка, платежи и вебхук Platega | `EntitlementsPort`, `PaymentProviderPort` |

## Аутентификация и доступ

1. `POST /api/v1/auth/register` создаёт пользователя с паролем argon2id; ответ одинаков для нового и занятого email, пароль хешируется в обоих случаях.
2. `POST /api/v1/auth/login` выдаёт короткий access JWT (HS256, 15 минут) и opaque refresh-токен в httpOnly-cookie; в БД лежит только SHA-256 хеш refresh-токена.
3. `POST /api/v1/auth/refresh` требует double-submit CSRF (cookie `uiforge_csrf` равен заголовку `X-CSRF-Token`), ротирует refresh-токен; повтор отозванного токена отзывает все сессии пользователя.
4. Access JWT передаётся в `Authorization: Bearer`. `get_current_user` проверяет подпись, срок, тип, issuer, audience и активность пользователя.
5. Тенантный контекст: заголовок `X-Workspace-Id`, `get_workspace_access` загружает membership через `MembershipsPort`; отсутствие членства даёт 404. `require_role(...)` вызывается на каждом защищённом эндпоинте.
6. MCP: ключ агента `uifk_...` хранится хешем, привязан к workspace, несёт scope-ы. `McpAuthMiddleware` аутентифицирует запрос к `/mcp` и кладёт принципала в contextvar.

Подробности и матрица прав — в [docs/security.md](docs/security.md) и [docs/tenancy.md](docs/tenancy.md).

## Данные

Модель описана в SQLAlchemy 2.0 (`Mapped`/`mapped_column`), типы и ограничения переносимы между PostgreSQL и SQLite. Все даты — `UTCDateTime` (timestamptz в PostgreSQL, UTC в SQLite). Таблицы:

- `user`, `refresh_token`, `api_key` (identity);
- `workspace`, `membership`, `invitation`, `branding` (workspaces);
- `audit_log` (audit);
- `project`, `design_system_spec`, `generation_run`, `reference_asset`, `generation_artifact` (pipeline);
- `preset` (presets), `subscription`, `billing_plan`, `payment`, `usage_counter` (billing), `export_package` (export);
- `idempotency_key` (ядро).

`workspace_id` есть во всех тенантных таблицах; репозитории тенантных сущностей создаются с `workspace_id` и фильтруют по нему в каждом запросе. `audit_log.workspace_id` допускает NULL для платформенных событий (регистрация и вход). Подробнее — [docs/tenancy.md](docs/tenancy.md).

Миграции: `services/api/migrations/env.py` (async, `compare_type=True`, naming convention из `Base.metadata`), `versions/0001_initial.py`, `versions/0002_pipeline.py` (поля генераций, `generation_artifact`, `export_package`) и `versions/0003_billing.py` (`billing_plan`, `payment`, `usage_counter`). `app/models.py` импортирует все модели для Alembic и тестов.

## Пайплайн, пресеты и экспорт

Поток: `POST /api/v1/projects/{id}/generations` (multipart: промт, до 50 референсов) → `generation_run` queued → фоновый `GenerationWorker` → `analyze_request` (анализ референсов пакетом `uiforge-design-system`) → `build_design_system` (LLM через `LlmPort`, OpenSpec и JSON-спека, приоритет референса по визуалу) → `generate_components` (`CodeAgentPort`, артефакты) → сохранение версии `design_system_spec`. Статусы: `queued/running/succeeded/partial/failed`; ошибка LLM, `partial_response`/`missing_sections` и ошибка сборки спеку не сохраняют. Правка спеки — `PATCH /api/v1/projects/{id}/spec` с `apply_patch`, версией и optimistic concurrency. Пресеты — встроенные из `PresetCatalog` и пользовательские из `preset` с поиском по имени/тегам. Экспорт — zip с `design-system.json`, React/Astro, README и `manifest.json` (`incomplete`, `missing_components`), пути в архиве проверяются на traversal. Подробности — [docs/pipeline.md](docs/pipeline.md).

## Тарифы и оплата

Каталог тарифов `free`/`pro`/`studio` лежит в `modules/billing/catalog.py`, при первом обращении досоздаётся в `billing_plan`; цены и лимиты читаются из БД. `BillingEntitlements` реализует `EntitlementsPort`: `can_use_white_label` открывает White Label только на активном `studio`, `check_limit` блокирует проекты/пресеты/участников по подсчёту строк и генерации по атомарному месячному счётчику `usage_counter`, возвращая 402 `limit_exceeded` с `suggested_plan`. Оплата — `POST /api/v1/billing/checkout` через `PaymentProviderPort`: `PlategaPaymentProvider` (httpx, `X-MerchantId`/`X-Secret`, сверка статуса повторным запросом) или `MockPaymentProvider` в dev/test; выбор по `UIFORGE_PLATEGA__*`. Вебхук `POST /api/v1/billing/webhooks/platega` проверяет секрет constant-time, идемпотентен по платежу, сумму и тариф берёт из БД и меняет подписку только после подтверждённого статуса; ошибка или отмена оставляют тариф прежним. Подробности и допущения по API Platega — [docs/billing.md](docs/billing.md).

## Ошибки, логи, наблюдаемость

- Конверт ошибки: `{"error": {"code", "message", "details", "trace_id"}}`; обработчики — в `app/application.py`, исключения — `AppError` и коды из `app/core/errors.py`.
- `trace_id` генерируется на запрос, кладётся в contextvar и `request.state`, возвращается в заголовке `X-Trace-Id` и в ошибках.
- Логи — structlog JSON в stdout (`app/core/logging.py`), access-лог пишет метод, путь, статус, длительность, клиента и `trace_id`; тела, заголовки и секреты не логируются.
- `/health` — liveness без БД, `/ready` — проверка `SELECT 1`.

## Safety-модули ядра

- `app/core/safe_http.py` — SSRF-защита для исходящих запросов: только http/https, без учётных данных в URL, блокировка localhost, приватных, loopback, link-local, multicast и reserved адресов, ручные редиректы с повторной проверкой, лимит размера ответа. Использовать для любых исходящих URL (загрузка референсов, вебхуки, внешние картинки); клиент LLM проверяет `base_url` через `validate_public_url` и `resolve_public_host` перед каждым запросом.
- `app/core/rate_limit.py` — фиксированное окно; backend за протоколом `RateLimitBackend` (сейчас in-memory). Глобальный лимит API — `ApiRateLimitMiddleware`, лимит аутентификации — зависимость `auth_rate_limit`.
- `app/core/rbac.py` — матрица `ROLE_PERMISSIONS` для ролей admin/editor/viewer, включая project/preset/export/billing.
- `app/core/middleware.py` — trace/access-лог, security-заголовки (CSP, HSTS, nosniff, X-Frame-Options, Referrer-Policy), лимит тела запроса, лимит API, авторизация MCP.

## MCP

FastMCP (`mcp` 1.x, Streamable HTTP, stateless, JSON-ответы) смонтирован на `/mcp` через `UiForgeMcpServer` (`app/core/mcp/server.py`). `list_tools` фильтрует инструменты по scope-ам ключа, `call_tool` проверяет scope, валидирует аргументы Pydantic-схемой, открывает транзакцию БД на вызов и превращает `AppError` в результат с `isError` и телом `{"error": ...}`. Инструменты модулей собирает `McpToolset`; `capabilities` — в ядре.

## Переменные окружения и деплой

Настройки — единая модель `Settings` (`app/core/settings.py`), префикс `UIFORGE_`, вложенность через `__`, `extra="forbid"`, `SecretStr` для секретов. Полный перечень — [docs/env.md](docs/env.md). Docker, compose, миграции и CI — [docs/deploy.md](docs/deploy.md).
