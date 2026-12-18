# REST API

Базовый путь — `/api/v1`. OpenAPI: `GET /api/v1/openapi.json`; Swagger UI: `GET /api/v1/docs` при `UIFORGE_API__DOCS_ENABLED=true`. Служебные `GET /health` и `GET /ready` — вне префикса.

## Общие правила

- Формат: JSON UTF-8. Успех — `{"data": ...}`; список — `{"data": [...], "next_cursor": "..." | null}`.
- Ошибка — всегда `{"error": {"code": "...", "message": "...", "details": {...}, "trace_id": "..."}}`. Заголовок `X-Trace-Id` совпадает с `trace_id`. Трейсбек и внутренние сообщения наружу не попадают.
- Авторизация: `Authorization: Bearer <access_token>`.
- Тенантный контекст: `X-Workspace-Id: <uuid>` на всех эндпоинтах `/workspaces/current/**`, `/api-keys`, `/billing/subscription`, `/billing/checkout` и `/billing/payments`. Без заголовка — 400 `workspace_required`; невалидный UUID — 422 `validation_failed`; чужой или несуществующий workspace — 404 `not_found`.
- Cookie-эндпоинты (`/auth/refresh`, `/auth/logout`) требуют double-submit CSRF: значение cookie `uiforge_csrf` (читаемая, `Path=/`) должно совпадать с заголовком `X-CSRF-Token`. Иначе 403 `csrf_failed`.
- Refresh-cookie: имя `uiforge_refresh`, `HttpOnly`, `Secure` (по `UIFORGE_SECURITY__COOKIE_SECURE`), `SameSite=lax`, `Path=/api/v1/auth`. Имена и путь настраиваются в `UIFORGE_SECURITY__*`.
- Пагинация: `limit` (1–100, по умолчанию 30 для списков) и `cursor` — непрозрачная base64url-строка. Невалидный курсор — 422 `validation_failed`. В ответе `next_cursor` — `null` на последней странице.
- Валидация: 422 `validation_failed`, `details.errors` — список `{"field", "message", "type"}` без исходных значений.
- Идемпотентность: в REST `Idempotency-Key` поддерживается у `POST /api/v1/billing/checkout` (или поле `idempotency_key` в теле); остальные MCP-инструменты создания используют `idempotency_key`.
- Rate limit: глобальный лимит на IP (`UIFORGE_SECURITY__RATE_LIMIT__API_PER_MINUTE`) для всех `/api/v1/*`; отдельный лимит на `/auth/register`, `/auth/login`, `/auth/refresh` (`AUTH_ATTEMPTS_PER_MINUTE`). При превышении — 429 `rate_limited` и `Retry-After`.

## Коды ошибок

| Код | HTTP | Когда |
| --- | --- | --- |
| `validation_failed` | 400, 422 | неверные поля, курсор, `X-Workspace-Id`, UUID в пути |
| `workspace_required` | 400 | нет заголовка `X-Workspace-Id` |
| `unauthorized` | 401 | нет или невалиден access-токен / ключ агента |
| `invalid_credentials` | 401 | неверный email или пароль (одинаковый ответ для обоих случаев) |
| `invalid_refresh_token` | 401 | нет, истёк, отозван или повторно использован refresh-токен |
| `csrf_failed` | 403 | отсутствует или не совпал CSRF-токен |
| `forbidden` | 403 | роль ниже требуемой, чужое приглашение, инструмент вне scope |
| `not_found` | 404 | сущности нет в текущем workspace |
| `conflict` | 409 | занятый слаг workspace |
| `already_member` | 409 | пользователь уже в workspace |
| `last_admin` | 409 | снятие роли или удаление последнего администратора |
| `idempotency_conflict` | 409 | ключ идемпотентности повторён с другими аргументами |
| `confirmation_required` | 409 | изменяющий MCP-инструмент вызван без `confirm=true` |
| `invitation_invalid` | 400 | приглашение не найдено, отозвано или уже использовано |
| `invitation_expired` | 410 | срок приглашения истёк |
| `plan_required` | 402 | White Label недоступен на текущем тарифе |
| `limit_exceeded` | 402 | исчерпан лимит тарифа (`details`: `resource`, `limit`, `used`, `suggested_plan`) |
| `payment_failed` | 502 | Platega недоступна при создании или проверке платежа |
| `llm_not_configured` | 503 | не задан ключ LLM или `base_url` отклонён SSRF-проверкой |
| `llm_unavailable` | 502 | LLM недоступна, 5xx/429/таймаут после ретраев |
| `build_failed` | 422 | сборка экспорт-пакета не прошла проверку или путь небезопасен |
| `rate_limited` | 429 | превышен лимит запросов |
| `payload_too_large` | 413 | тело запроса больше лимита или логотип больше 1 МБ |
| `method_not_allowed` | 405 | метод не поддерживается |
| `internal_error` | 500 | непредвиденная ошибка |

## Auth

### `POST /api/v1/auth/register`

Запрос: `{"email": "user@example.com", "password": "не короче 10 символов", "display_name": "необязательно"}`. Ответ 201: `{"data": {"status": "registered"}}`. Для занятого email возвращается тот же ответ, пароль всё равно хешируется; вход отдельным запросом.

### `POST /api/v1/auth/login`

Запрос: `{"email", "password"}`. Ответ 200: `{"data": {"access_token", "token_type": "bearer", "expires_in": 900, "expires_at", "csrf_token"}}`. Устанавливает cookie `uiforge_refresh` (HttpOnly) и `uiforge_csrf` (читаемая). Неверные данные — 401 `invalid_credentials`.

### `POST /api/v1/auth/refresh`

Без тела. Требует cookie `uiforge_refresh` и заголовок `X-CSRF-Token`, совпадающий с cookie `uiforge_csrf`. Ротирует refresh-токен и CSRF-токен, отвечает тем же `TokenResponse`. Повтор уже использованного refresh-токена — 401 `invalid_refresh_token`, при этом отзываются все активные refresh-сессии пользователя.

### `POST /api/v1/auth/logout`

Требует CSRF. Отзывает семейство refresh-токенов и очищает cookie. Ответ 200: `{"data": {"status": "logged_out"}}`.

### `GET /api/v1/auth/me`

Bearer. Ответ 200: `{"data": {"id", "email", "display_name"}}`.

## Workspaces

### `GET /api/v1/workspaces`

Bearer, без `X-Workspace-Id`. Список workspace пользователя с ролью: элементы `{"id", "name", "slug", "role", "created_at", "updated_at"}`, курсорная пагинация. Ответ 200: `{"data": [...], "next_cursor": ...}`.

### `POST /api/v1/workspaces`

Запрос: `{"name": "Название", "slug": "необязательно"}`. Слаг — `^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$`, уникальный; без слага строится из названия с случайным суффиксом. Создатель получает роль admin. Ответ 201: объект workspace с `role: "admin"`.

### `GET /api/v1/workspaces/current`

Любая роль. Объект workspace с ролью текущего пользователя.

### `PATCH /api/v1/workspaces/current`

Только admin. Запрос: `{"name"}`. Ответ 200: обновлённый workspace.

### `GET /api/v1/workspaces/current/members`

Любая роль. Элементы `{"user_id", "email", "display_name", "role", "joined_at"}`, курсорная пагинация.

### `PATCH /api/v1/workspaces/current/members/{user_id}`

Только admin. Запрос: `{"role": "admin" | "editor" | "viewer"}`. Ответ 200: участник. Последнего администратора нельзя понизить — 409 `last_admin`.

### `DELETE /api/v1/workspaces/current/members/{user_id}`

Только admin. Ответ 204. Последнего администратора удалить нельзя — 409 `last_admin`. Участник вне workspace получает 404 на последующих запросах.

### `POST /api/v1/workspaces/current/invitations`

Только admin. Запрос: `{"email", "role"}`. Ответ 201: `{"id", "email", "role", "expires_at", "expired": false, "created_at", "token", "accept_url"}`. Токен показывается один раз, в БД хранится только SHA-256. Повторное приглашение того же email отзывает предыдущее ожидающее. Если пользователь уже участник — 409 `already_member`.

### `GET /api/v1/workspaces/current/invitations`

Только admin. Ожидающие приглашения без токена: `{"id", "email", "role", "expires_at", "expired", "created_at"}`, курсорная пагинация.

### `POST /api/v1/invitations/accept`

Bearer, без `X-Workspace-Id`. Запрос: `{"token"}`. Email текущего пользователя должен совпадать с email приглашения, иначе 403 `forbidden`. Ответ 200: `{"workspace": {...}, "role": "..."}`. Повторное использование — 400 `invitation_invalid`, истёкшее — 410 `invitation_expired`.

## Брендирование

### `GET /api/v1/workspaces/current/branding`

Любая роль. Ответ 200: `{"workspace_id", "display_name", "theme", "logo_url", "logo_content_type", "logo_size_bytes", "logo_updated_at", "updated_at", "white_label_available"}`. `theme` — словарь hex-цветов; пустой — `{}`.

### `PATCH /api/v1/workspaces/current/branding`

Только admin. Запрос: `{"display_name": "..." | null, "theme": {"primary": "#B6F23A"} | null}`. Переданное поле заменяется, `null` очищает. Ключи темы — `^[a-z][a-z0-9_-]{0,39}$`, значения — `#RGB` или `#RRGGBB`, не более 64 токенов. Ответ 200: брендирование. Сохраняется независимо от тарифа.

### `PUT /api/v1/workspaces/current/branding/logo`

Только admin, `multipart/form-data`, поле `logo`. Форматы PNG, WebP, SVG; до 1 МБ; тип определяется по magic bytes, имя файла и заявленный Content-Type не доверяются. SVG разбирается безопасным парсером без DTD/сущностей и очищается от скриптов, обработчиков событий, внешних ссылок и опасных стилей. Ответ 200: брендирование. Ошибки: 422 `validation_failed`, 413 `payload_too_large`.

### `GET /api/v1/workspaces/current/branding/logo`

Любая роль. Возвращает байты логотипа с его Content-Type; заголовки `Content-Security-Policy: sandbox` и `Cache-Control: no-store`. Если логотипа нет — 404 `not_found`.

### `GET /api/v1/workspaces/current/white-label`

Любая роль. Проверяет `EntitlementsPort.can_use_white_label(workspace_id)` — при включённом модуле `billing` это доступно только на активном тарифе `studio`. На остальных тарифах — 402 `plan_required` с `details.required_plan = "studio"`; на `studio` отвечает брендированием с `white_label_available: true`.

## API-ключи агента

### `POST /api/v1/api-keys`

Только admin. Запрос: `{"name", "scopes": ["workspaces.view", ...]}`; scope-ы: `workspaces.view`, `workspaces.manage`, `members.manage`, `branding.manage`, `projects.view`, `projects.manage`, `presets.view`, `presets.manage`, `generation.run`, `specs.manage`, `exports.build`, `llm.check`, `billing.view`, `billing.manage`. Ответ 201: `{"id", "name", "prefix", "scopes", "created_at", "last_used_at": null, "revoked_at": null, "key"}`. Значение `key` (начинается с `uifk_`) показывается один раз; в БД хранятся SHA-256 и префикс.

### `GET /api/v1/api-keys`

Только admin. Ключи workspace с `prefix`, `scopes`, `last_used_at`, `revoked_at`, без секрета; курсорная пагинация.

### `DELETE /api/v1/api-keys/{api_key_id}`

Только admin. Отзывает ключ (повторный отзыв идемпотентен). Ответ 200: ключ с `revoked_at`. Неизвестный ключ — 404, невалидный UUID — 422.

## Проекты

Тенантный контекст: `X-Workspace-Id`. Чтение — любая роль, запись — admin/editor; viewer на запись получает 403. Чужой проект — 404.

- `GET /api/v1/projects` — список проектов, курсор `cursor`/`limit` (1–100). Ответ: `{"data": {"data": [...], "next_cursor": "..."}}`.
- `POST /api/v1/projects` — запрос `{"name": "...", "description": "..." | null}`. Проверяет `EntitlementsPort.check_limit(workspace_id, "projects")`; ответ 201, проект, аудит `project.created`.
- `GET /api/v1/projects/{project_id}` — проект.
- `PATCH /api/v1/projects/{project_id}` — `{"name"?, "description"?}`; аудит `project.updated`.
- `DELETE /api/v1/projects/{project_id}` — 204; удаляет файлы референсов, артефактов генераций и экспортов проекта из хранилища; аудит `project.deleted`.

### `POST /api/v1/projects/{project_id}/references`

Только editor/admin, `multipart/form-data`, повторяемое поле `files` до 50 файлов PNG/JPEG/WebP до 10 МБ, тип по magic bytes. Имя файла очищается и в путь хранения не входит. Ответ 201: `{"data": {"data": [{"id", "project_id", "filename", "content_type", "size_bytes", "sha256", "created_at"}], "next_cursor": null}}`. Ошибки: 422 `validation_failed` (формат, лимит), 413 `payload_too_large`. Аудит `reference.uploaded`.

### `GET /api/v1/projects/{project_id}/references`

Любая роль, курсорная пагинация, ответ с метаданными референсов.

## Генерация

### `POST /api/v1/projects/{project_id}/generations`

Только editor/admin, `multipart/form-data`: `prompt` (обязателен), повторяемые `files` (до 50 референсов всего с `reference_ids`), повторяемые `reference_ids` (UUID ранее загруженных референсов). Проверяет лимит `generations`, rate limit по workspace и сохраняет референсы. Ответ 202: прогон `{"id", "project_id", "status": "queued", "stage": null, ...}`; аудит `generation.started`. При превышении лимита — 402 `limit_exceeded`, частоты — 429 `rate_limited`.

### `GET /api/v1/projects/{project_id}/generations`

История прогонов, курсорная пагинация.

### `GET /api/v1/projects/{project_id}/generations/{run_id}`

Статус: `status` (`queued/running/succeeded/partial/failed`), `stage` (`analyze_request/build_design_system/fetch_assets/checklist/generate_components`), `spec_version`, `references_count`, `references_analysis`, `assets_report` (JSON: `requested`, `resolved`, `degraded[{component, kind, reason, fallback}]`, `mcp_available`; `null` у старых прогонов), `checklist_report` (JSON: `components[{component, score, passed, checks, defects[{component, check, message}], needs_manual_work}]`, `score`, `passed`, `pass_score`; `null` у старых прогонов), `error_code`, `error_message`, `attempt`, `parent_run_id`, времена.

### `POST /api/v1/projects/{project_id}/generations/{run_id}/retry`

Только editor/admin. Создаёт новый queued-прогон с тем же промтом и референсами, `attempt + 1`, `parent_run_id`; ответ 202. Пока прогон `queued/running` — 409 `conflict`. Аудит `generation.retried`.

### `POST /api/v1/llm/check`

Только editor/admin. Проверяет соединение с LLM минимальным `/chat/completions`; ответ 200: `{"ok": true, "model", "base_url", "timeout_seconds"}`. Ключ не возвращается. Ошибки: 503 `llm_not_configured`, 502 `llm_unavailable`.

## JSON-спека

### `GET /api/v1/projects/{project_id}/spec`

Любая роль. Последняя версия или `?version=N`. Ответ: `{"id", "workspace_id", "project_id", "version", "content", "openspec", "created_at", "updated_at"}`; если спеки нет — 404 `not_found`.

### `PATCH /api/v1/projects/{project_id}/spec`

Только editor/admin. Запрос: `{"version": N, "patch": [операции JSON Patch]}`. Патч применяется пакетом `apply_patch`; некорректные операция или значения — 422 `validation_failed`, `details.errors` — `[{"path", "code", "message"}]`; версия спеки не меняется. Если `version` не равна последней — 409 `conflict` с `details.current_version`. Успех: новая версия `N + 1`, ответ 200; аудит `spec.patched`.

## Пресеты

### `GET /api/v1/presets`

Любая роль. Встроенные (`id` вида `builtin:<slug>`) и пользовательские пресеты workspace. Параметры: `search` (имя и теги), `tags` (можно несколько), `match=any|all`, `project_type`, `cursor`, `limit`. Ответ: `{"data": {"data": [{"id", "source", "name", "description", "project_type", "tags", "created_at"}], "next_cursor": "..."}}`.

### `GET /api/v1/presets/{preset_id}`

Любая роль. Пресет целиком с `content`. Чужой пользовательский пресет — 404.

### `POST /api/v1/presets`

Только editor/admin. Запрос `{"name", "description"?, "tags": [...], "content": <JSON-спека>}`. Спека валидируется, `meta.name` приводится к `name`, теги — `^[a-z][a-z0-9-]{0,30}$`, до 20. Проверяет лимит `presets`; ответ 201, аудит `preset.created`.

### `POST /api/v1/projects/{project_id}/preset`

Только editor/admin. Запрос `{"preset_id": "builtin:saas-modern" | "<uuid>"}`. Создаёт новую версию спеки проекта из пресета; ответ 200 с полями спеки; аудит `preset.applied`. Неизвестный пресет или проект — 404.

### `GET /api/v1/presets/{preset_key}/revisions`

Любая роль. История ревизий встроенного или пользовательского пресета, новые первыми. `preset_key` — `builtin:<slug>` (также принимается `<slug>`) или UUID пользовательского пресета workspace. Параметры `cursor` и `limit` (1–100, по умолчанию 30). Ответ 200: `{"data": {"data": [{"preset_key", "revision", "content", "checklist_report", "created_at", "reason", "is_active"}], "next_cursor": "..."}}`. У встроенных пресетов ревизии читаются из файлов `presets/revisions/<slug>/rev-<N>.json`, у пользовательских — из таблицы `preset_revisions`. Чужой пользовательский пресет — 404.

### `POST /api/v1/presets/{preset_key}/rollback`

Только editor/admin. Запрос `{"revision": N}`. Восстанавливает содержимое указанной ревизии новой активной ревизией-копией: история не удаляется и не перезаписывается, предыдущие ревизии остаются неактивными. Файл встроенного пресета или содержимое пользовательского пресета заменяются восстановленной версией; сохранённые спеки проектов не меняются, потому что каждая версия проекта хранит собственную копию JSON-спеки. Ответ 200 — пресет с восстановленным `content`; аудит `preset.rolled_back` с `details.revision` и `details.new_revision`. Неизвестный пресет или ревизия — 404 `not_found`.

## Экспорт

### `POST /api/v1/projects/{project_id}/exports`

Только editor/admin. Собирает пакет из последней спеки через `CodeAgentPort` (React, Astro, README, `design-system.json`, `manifest.json`) и складывает zip в хранилище. Ответ 201: `{"id", "project_id", "spec_id", "spec_version", "incomplete", "missing_components", "issues", "manifest", "size_bytes", "sha256", "created_at", "download_url"}`. Неполная сборка сохраняется с `incomplete: true`; ошибка проверки сборки — 422 `build_failed`; нет спеки — 404. Аудит `export.built`.

### `GET /api/v1/projects/{project_id}/exports/{export_id}`

Любая роль. Метаданные экспорта и манифест.

### `GET /api/v1/projects/{project_id}/exports/{export_id}/download`

Любая роль. Возвращает `application/zip` с `Content-Disposition: attachment; filename="export-<id>.zip"` и `Content-Security-Policy: sandbox`. Пути в архиве проверяются на `..`, абсолютные пути и обратные слэши.

## Биллинг

Тарифы и лимиты — Free, Pro, Studio; деньги в минорных единицах (копейки). Подробно про лимиты, Platega, вебхук и допущения API — [billing.md](billing.md).

### `GET /api/v1/billing/plans`

Без авторизации. Список тарифов по цене: `{"data": [{"code", "name", "price_minor", "currency", "white_label", "limits": {"projects", "generations_per_month", "presets", "members"}}]}`.

### `GET /api/v1/billing/subscription`

Любая роль workspace. Ответ 200: `{"data": {"workspace_id", "plan", "plan_name", "status", "current_period_end", "white_label_available", "limits": {...}, "usage": {"period_start", "projects", "generations", "presets", "members"}}}`.

### `POST /api/v1/billing/checkout`

Только admin. Запрос: `{"plan_code": "pro" | "studio", "return_url"?, "failed_url"?, "idempotency_key"?}`; ключ также принимается заголовком `Idempotency-Key`. Сумма и тариф берутся из `billing_plan`, лишние поля запрещены. Адреса возврата допускаются только с разрешённых хостов (см. `UIFORGE_PLATEGA__ALLOWED_RETURN_HOSTS` и `docs/env.md`), иначе 422 `validation_failed`. Повтор с тем же ключом и тарифом возвращает существующий платёж, с другим тарифом — 409 `idempotency_conflict`. Ответ 201: `{"data": {"id", "plan_code", "amount_minor", "currency", "status", "failure_reason", "message", "created_at", "paid_at", "payment_url"}}`. Ошибка провайдера сохраняет платёж `failed` с понятной причиной, подписка не меняется.

### `GET /api/v1/billing/payments`

Только admin. Только платежи текущего workspace; курсор `cursor`/`limit`. Ответ 200: `{"data": [Payment], "next_cursor": "..."}`.

### `POST /api/v1/billing/webhooks/platega`

Без Bearer, с проверкой секрета `X-Callback-Secret` (constant-time) и rate limit на IP (`UIFORGE_BILLING__WEBHOOK_ATTEMPTS_PER_MINUTE`). Тело: идентификатор платежа провайдера (`id` / `transactionId` / `paymentId`) и статус. Сумма и тариф берутся из БД, статус подтверждается повторным запросом к провайдеру. Подтверждённый платёж переводит подписку на оплаченный тариф; отмена, ошибка или несовпадение суммы — `failed` с причиной без смены тарифа. Повторный вебхук идемпотентен. Неверный секрет — 403 `forbidden`, недоступность провайдера — 502 `payment_failed`.

## Служебные

- `GET /health` — 200 `{"status": "ok"}`.
- `GET /ready` — проверка БД, 200 `{"status": "ready"}` или 503 `{"status": "unavailable"}`.

## Чего пока нет

Эндпоинтов тарифов сверх перечисленного (продление, отмена подписки, возвраты) в этом этапе нет.
