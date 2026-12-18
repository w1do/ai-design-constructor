# Безопасность

## Аутентификация

- Пароли: argon2id (`argon2-cffi`, time_cost=3, memory_cost=65536, parallelism=4), длина 10–128 символов. Для несуществующего email выполняется проверка по dummy-хешу, чтобы не различать время ответа.
- Access-токен: JWT HS256, `iss`/`aud`/`exp`/`iat`/`sub`/`type=access`/`jti`, срок 15 минут. Проверяются подпись, срок, issuer, audience, тип и активность пользователя.
- Refresh-токен: opaque `secrets.token_urlsafe(48)` в cookie `uiforge_refresh` (`HttpOnly`, `Secure`, `SameSite=lax`, `Path=/api/v1/auth`). В БД хранится SHA-256, семейство (`family_id`), срок, `revoked_at` и `replaced_by_id`.
- Ротация: refresh отзывает старый токен и выдаёт новый. Повторное использование уже отозванного токена отзывает все активные refresh-токены пользователя (транзакция фиксируется до ответа 401).
- CSRF: double submit — cookie `uiforge_csrf` (не HttpOnly, `Path=/`) сравнивается с заголовком `X-CSRF-Token` через `hmac.compare_digest`. Обязателен на `/auth/refresh` и `/auth/logout`.
- Регистрация и вход не раскрывают существование email: регистрация всегда отвечает одинаковым 201, вход — одинаковым 401 `invalid_credentials`.
- `GET /auth/me` и все защищённые ручки требуют Bearer; API-ключ агента (`uifk_...`) для REST не принимается.

## Авторизация и RBAC

Тенантный контекст задаёт `X-Workspace-Id`; `get_workspace_access` проверяет membership. Если пользователь не участник или workspace не существует, возвращается 404 — существование чужого workspace не раскрывается. `require_role(...)` вызывается в сигнатуре каждого защищённого эндпоинта; роль проверяется после membership.

Матрица прав (`app/core/rbac.py`):

| Permission | admin | editor | viewer |
| --- | --- | --- | --- |
| `workspace.read` | да | да | да |
| `workspace.manage` | да | — | — |
| `members.read` | да | да | да |
| `members.manage` | да | — | — |
| `branding.read` | да | да | да |
| `branding.manage` | да | — | — |
| `api_keys.manage` | да | — | — |
| `project.read` | да | да | да |
| `project.write` | да | да | — |
| `preset.read` | да | да | да |
| `preset.write` | да | да | — |
| `export.create` | да | да | — |
| `billing.read` | да | да | да |
| `billing.manage` | да | — | — |

Ручки есть для workspace, участников, приглашений, брендирования, ключей, проектов, генераций, спек, пресетов, экспорта и биллинга; `project.*`, `preset.*`, `export.create` используются модулями пайплайна, `billing.read`/`billing.manage` — модулем биллинга. Ответы: viewer не пишет ничего (403), editor не управляет участниками, брендированием, ключами, настройками workspace и биллингом (checkout/payments — только admin). Инварианты: нельзя снять роль или удалить последнего администратора (409 `last_admin`), нельзя пригласить уже состоявшего участника (409 `already_member`).

## Инъекции и валидация

- SQLAlchemy только с параметризованными запросами и bind-параметрами; конкатенации SQL нет.
- Вход валидируется Pydantic-схемами (`extra="forbid"`), списки и фильтры — только фиксированные поля; в REST нет произвольных сортировок. Курсоры и UUID проверяются до запроса.
- `X-Workspace-Id`, `user_id`, `api_key_id` — строгие UUID; невалидные дают 422 без обращения к БД.
- Ошибки валидации не содержат исходных значений (`input`) — только поле, сообщение и тип.
- Тесты на SQL-инъекции: `services/api/tests/test_injections.py`.

## Rate limiting

`RateLimiter` с фиксированным окном и backend за протоколом `RateLimitBackend` (in-memory; интерфейс позволяет заменить на Redis-совместимый). Ключ — IP клиента из ASGI scope, заголовки `X-Forwarded-For` не доверяются. Глобальный лимит на `/api/v1/*`, отдельный — на register/login/refresh. Превышение: 429 `rate_limited`, `details.retry_after_seconds`, заголовок `Retry-After`.

## Заголовки и CORS

`RequestContextMiddleware` добавляет на каждый ответ:

- `Content-Security-Policy`: для API `default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'`; для Swagger UI — отдельная политика с CDN; у SVG-логотипа свой `sandbox`;
- `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Permissions-Policy`, `Strict-Transport-Security` (при `HSTS_ENABLED`);
- `Cache-Control: no-store` для `/api/v1/*` и `X-Trace-Id`.

CORS строится только из `UIFORGE_SECURITY__CORS_ORIGINS`; `*` и `null` отклоняются валидатором, credentials разрешены, методы и заголовки перечислены явно (`Authorization`, `Content-Type`, `X-CSRF-Token`, `X-Workspace-Id`, `Idempotency-Key`).

## Ошибки и логи

- Наружу — только `{"error": {"code", "message", "details", "trace_id"}}`; необработанное исключение превращается в 500 `internal_error` без текста исключения и трейсбека.
- structlog пишет JSON в stdout; access-лог содержит метод, путь, статус, длительность, IP и `trace_id`. Тела, cookie, заголовки Authorization, пароли и токены не логируются; тест `test_request_logs_are_json_and_hide_secrets`.
- Лимит тела запроса (`MAX_BODY_BYTES`) проверяется по Content-Length и при чтении тела; превышение — 413 `payload_too_large`.

## Файлы и SSRF

- Референсы: только PNG, JPEG, WebP; до 50 на проект/генерацию, до 10 МБ на файл; тип по magic bytes; лимит multipart-тела (`MULTIPART_MAX_BODY_BYTES`), имя файла очищается и не попадает в путь. Файлы хранятся через `StoragePort` в `workspaces/<workspace_id>/...`, ключ строится из UUID, выход из корня и чтение чужого workspace запрещены.
- Экспорт: zip собирается из проверенных путей пакета; `..`, абсолютные пути, обратные слэши и NUL отклоняются, имя скачивания строится из UUID экспорта.
- LLM: ключ только `SecretStr`, не логируется; `base_url` перед каждым запросом проверяется `validate_public_url` и `resolve_public_host`; для хоста из `UIFORGE_LLM__TRUSTED_HOSTS` (точно совпадающего с хостом `base_url`, нормализованного) пропускается только проверка публичности IP — схема http/https, запрет учётных данных и loopback/link-local/metadata остаются; редиректы не выполняются; ошибки наружу не раскрывают тело ответа провайдера; ретраи ограничены `max_attempts`, таймаут — `timeout_seconds`.
- Биллинг и Platega: `merchant_id`/`secret`/`webhook_secret` — `SecretStr`, в логи и аудит не попадают; вебхук проверяет `X-Callback-Secret` через `hmac.compare_digest` до любых изменений, отклоняет пустой/неверный секрет 403 и ограничен rate limit по IP; сумма и тариф всегда берутся из БД, статус подтверждается повторным запросом к провайдеру; `return_url`/`failed_url` допускаются только с разрешённых хостов; `payment` и `subscription` фильтруются по `workspace_id`, чужие платежи недоступны. Тесты — `test_billing.py`.
- Логотип: только PNG, WebP, SVG; размер до 1 МБ; тип определяется по magic bytes. SVG парсится `defusedxml` (запрет DTD и сущностей), удаляются `script`, `style`, `foreignObject`, `iframe`, `object`, `embed`, анимации, обработчики `on*`, внешние `href`/`src`, опасные `javascript:`/`data:text/html`, `style` с внешним `url(` или `expression`. Отдаётся с `Content-Security-Policy: sandbox`.
- `app/core/safe_http.py`: `validate_public_url` пропускает только http/https без учётных данных, блокирует localhost, `*.localhost`, `*.local`, `*.internal`, `metadata.google.internal`, loopback, private, link-local, multicast, reserved и IPv4-mapped private адреса. `validate_public_url`, `resolve_public_host` и `safe_http_request` принимают `trusted_hosts`: для точного совпадения хоста проверка публичности IP пропускается, но loopback, link-local (включая metadata `169.254.0.0/16`), multicast и unspecified остаются запрещены; редирект на другой хост проверяется как обычно. `resolve_public_host` проверяет все адреса из `getaddrinfo` (включая числовые формы вроде `2130706433`), `safe_http_request` проверяет каждый редирект, ограничивает число редиректов и размер ответа. Остаточный риск DNS rebinding между проверкой и соединением закрывается сетевым egress-фильтром на площадке.

## MCP

- Ключ агента: `uifk_` + 32 случайных байта, в БД — SHA-256 и префикс; значение показывается один раз. Ключ привязан к workspace и несёт scope-ы.
- `McpAuthMiddleware` проверяет Bearer на каждом запросе к `/mcp`, обновляет `last_used_at`; без ключа или с отозванным ключом — 401.
- `tools/list` отдаёт только инструменты, разрешённые scope-ами; прямой вызов скрытого инструмента — `forbidden` с указанием требуемого scope.
- Разрушительные действия требуют `confirm=true`, создание — `idempotency_key`; валидация аргументов — Pydantic, ошибки — `code` + `message` + `details` + `trace_id`.
- Каждое изменение пишет `audit_log` с `actor=agent` и владельцем ключа.
- Инструмент `api_keys_list` требует `workspaces.manage` и не отдаёт секреты.

Подробнее — [docs/mcp.md](docs/mcp.md), [docs/tenancy.md](docs/tenancy.md).
