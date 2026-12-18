# Структура

```
.
├── README.md                 что это, быстрый старт, команды
├── ARCHITECTURE.md           сервисы, потоки, модель, окружение, деплой
├── STRUCTURE.md              это дерево
├── MAP.md                    фича → модуль → файлы, ручки, инструменты
├── MCP.md                    каталог MCP-инструментов
├── Makefile                  команды разработки и проверок
├── pyproject.toml            uv workspace, ruff, mypy, pytest
├── uv.lock                   lock-файл зависимостей
├── .env.example              пример окружения
├── .gitignore
├── .python-version           Python 3.12
├── docker-compose.yml        PostgreSQL 16 и API
├── .dockerignore             что не попадает в контекст сборки образа
├── docs/
│   ├── api.md                REST-контракт и коды ошибок
│   ├── env.md                переменные окружения
│   ├── security.md           безопасность и RBAC
│   ├── tenancy.md            workspace, роли, приглашения, брендирование
│   ├── mcp.md                протокол и авторизация MCP
│   ├── pipeline.md           генерация, LLM, референсы, пресеты, экспорт
│   ├── billing.md            тарифы, лимиты, оплата Platega и White Label
│   ├── ci.yml.example        пример CI-конфигурации (вынесен из .github)
│   └── deploy.md             Docker, compose, миграции, CI
├── openspec/                 спецификация изменений
├── packages/                 общие пакеты uv workspace (design-system и др. этапы)
└── services/api/
    ├── pyproject.toml        зависимости и сборка пакета uiforge-api
    ├── alembic.ini           конфиг Alembic (script_location, prepend_sys_path)
    ├── Dockerfile            multi-stage образ API
    ├── app/
    │   ├── main.py           ASGI-приложение для uvicorn
    │   ├── application.py    create_app: модули, порты, middleware, MCP, обработчики ошибок
    │   ├── health.py         /health и /ready
    │   ├── models.py         импорт всех моделей для Alembic и тестов
    │   ├── core/
    │   │   ├── settings.py   Settings и вложенные модели
    │   │   ├── db.py         Base, naming convention, UTCDateTime, engine, session factory
    │   │   ├── contracts.py  роли, актор, порты, заглушки портов
    │   │   ├── container.py  Container с портами и сервисами ядра
    │   │   ├── registry.py   AppModule, загрузка модулей, сбор и проверка портов
    │   │   ├── dependencies.py  get_session, current user, workspace access, require_role, auth rate limit
    │   │   ├── errors.py     ErrorCode, AppError, конверт ошибки, детали валидации
    │   │   ├── middleware.py trace/логи, security-заголовки, лимит тела, лимит API, MCP auth
    │   │   ├── logging.py    structlog JSON
    │   │   ├── trace.py      trace_id в contextvar
    │   │   ├── tokens.py     JWT access, opaque-токены, хеширование
    │   │   ├── passwords.py  argon2id
    │   │   ├── csrf.py       double-submit CSRF
    │   │   ├── rate_limit.py фиксированное окно и backend
    │   │   ├── rbac.py       Permission и матрица ролей
    │   │   ├── pagination.py курсоры
    │   │   ├── idempotency.py модель idempotency_key и IdempotencyService
    │   │   ├── safe_http.py  SSRF-защита исходящих запросов
    │   │   ├── storage.py    LocalFileStorage за StoragePort
    │   │   ├── schemas.py    DataResponse, ListResponse
    │   │   └── mcp/
    │   │       ├── server.py       UiForgeMcpServer (list_tools/call_tool по scope)
    │   │       ├── tools.py        McpTool, build_tool, McpToolset
    │   │       ├── context.py      ToolContext и contextvar принципала
    │   │       ├── scopes.py       ApiKeyScope
    │   │       └── capabilities.py инструмент capabilities
    │   └── modules/
    │       ├── identity/
    │       │   ├── models.py       user, refresh_token, api_key
    │       │   ├── repository.py   репозитории и lookup ключа по хешу
    │       │   ├── service.py      AuthService, ApiKeyService
    │       │   ├── schemas.py      схемы запросов и ответов
    │       │   ├── routes.py       /auth и /api-keys
    │       │   ├── tools.py        MCP api_keys_list
    │       │   ├── ports.py        UsersPort, ApiKeyAuthPort
    │       │   └── module.py       регистрация модуля
    │       ├── workspaces/
    │       │   ├── models.py       workspace, membership, invitation, branding
    │       │   ├── repository.py   тенантные репозитории
    │       │   ├── workspace_service.py
    │       │   ├── membership_service.py
    │       │   ├── invitation_service.py
    │       │   ├── branding_service.py
    │       │   ├── logo.py         magic bytes, санитайзер SVG
    │       │   ├── schemas.py      схемы запросов и ответов, тема
    │       │   ├── serializers.py  сборка ответов
    │       │   ├── service_views.py MemberView
    │       │   ├── routes.py       /workspaces и /invitations
    │       │   ├── tools.py        MCP workspace/members/branding
    │       │   ├── ports.py        MembershipsPort
    │       │   └── module.py       регистрация модуля
    │       ├── audit/
    │       │   ├── models.py       audit_log
    │       │   ├── repository.py
    │       │   ├── service.py
    │       │   ├── ports.py        AuditPort
    │       │   └── module.py
    │       ├── pipeline/
    │       │   ├── models.py       project, design_system_spec, generation_run, reference_asset, generation_artifact
    │       │   ├── repository.py   тенантные репозитории и системная очередь
    │       │   ├── project_service.py, reference_service.py, spec_service.py
    │       │   ├── generation_service.py  запуск, повтор, история
    │       │   ├── generation_worker.py   фоновый воркер и этапы генерации
    │       │   ├── llm.py, llm_service.py клиент LLM и проверка соединения
    │       │   ├── code_agent.py   детерминированный и LLM кодовый агент
    │       │   ├── schemas.py, serializers.py
    │       │   ├── routes.py, tools.py, ports.py, module.py
    │       ├── presets/
    │       │   ├── models.py, repository.py, service.py
    │       │   ├── schemas.py, serializers.py, routes.py, tools.py, module.py
    │       ├── billing/
    │       │   ├── models.py       subscription, billing_plan, payment, usage_counter
    │       │   ├── catalog.py      seed тарифов и лимитов
    │       │   ├── limits.py       ресурсы, лимиты, подбор тарифа выше
    │       │   ├── repository.py   тарифы, подписка, платежи, счётчики, подсчёт ресурсов
    │       │   ├── entitlements.py BillingEntitlements за EntitlementsPort
    │       │   ├── platega.py      PlategaPaymentProvider (httpx)
    │       │   ├── mock_provider.py MockPaymentProvider для dev/test
    │       │   ├── providers.py    выбор провайдера по Settings
    │       │   ├── security.py     constant-time проверка секрета вебхука
    │       │   ├── service.py      checkout, вебхук, подписка и платежи
    │       │   ├── schemas.py, serializers.py
    │       │   ├── routes.py, tools.py, module.py
    │       └── export/
    │           ├── models.py       export_package
    │           ├── repository.py, service.py
    │           ├── schemas.py, serializers.py, routes.py, tools.py, module.py
    ├── migrations/
    │   ├── env.py                async-окружение Alembic
    │   ├── script.py.mako        шаблон ревизии
    │   └── versions/
    │       ├── 0001_initial.py    начальная схема
    │       ├── 0002_pipeline.py   генерации, артефакты, экспорт
    │       └── 0003_billing.py    тарифы, платежи, usage_counter
    └── tests/
        ├── conftest.py           app, client, account_factory
        ├── support.py            тестовые настройки, аккаунты, API-ключи, сессии
        ├── test_auth.py          регистрация, вход, refresh-ротация, CSRF, rate limit
        ├── test_workspaces.py    workspace, роли, изоляция, приглашения, last admin
        ├── test_branding.py      тема, логотипы, SVG, White Label
        ├── test_api_keys.py      выпуск, хеш, список, отзыв
        ├── test_mcp.py           все MCP-инструменты, scope, confirm, idempotency, аудит
        ├── test_injections.py    SQL-инъекции и некорректные идентификаторы
        ├── test_health_security.py  health, заголовки, CORS, лимиты, ошибки
        ├── test_settings.py      Settings, маскирование, логи, RBAC, реестр модулей
        ├── test_pipeline.py      генерация, LLM, референсы, спеки, лимиты, изоляция
        ├── test_pipeline_mcp.py  MCP пайплайна, scope-ы, аудит
        ├── test_presets.py       пресеты и применение
        ├── test_export.py        zip, манифест, неполная сборка
        ├── test_billing.py       тарифы, лимиты, checkout, вебхук, MCP биллинга
        ├── pipeline_support.py   фейковый LLM, приложение пайплайна
        └── test_safe_http.py     SSRF-валидация
```
