# REST API

Базовый путь — `/api/v1`. OpenAPI: `GET /api/v1/openapi.json`; Swagger UI: `GET /api/v1/docs` при `UIFORGE_API__DOCS_ENABLED=true`. Служебные `GET /health` и `GET /ready` — вне префикса.

## Общие правила

- Формат: JSON UTF-8. Успех — `{"data": ...}`; список — `{"data": [...], "next_cursor": "..." | null}`.
- Ошибка — всегда `{"error": {"code": "...", "message": "...", "details": {...}, "trace_id": "..."}}`. Заголовок `X-Trace-Id` совпадает с `trace_id`. Трейсбек и внутренние сообщения наружу не попадают.
- Авторизация: `Authorization: Bearer <access_token>`.
- Тенантный контекст: `X-Workspace-Id: <uuid>` на всех эндпоинтах `/workspaces/current/**` и `/api-keys`. Без заголовка — 400 `workspace_required`; невалидный UUID — 422 `validation_failed`; чужой или несуществующий workspace — 404 `not_found`.
- Cookie-эндпоинты (`/auth/refresh`, `/auth/logout`) требуют double-submit CSRF: значение cookie `uiforge_csrf` (читаемая, `Path=/`) должно совпадать с заголовком `X-CSRF-Token`. Иначе 403 `csrf_failed`.
- Refresh-cookie: имя `uiforge_refresh`, `HttpOnly`, `Secure` (по `UIFORGE_SECURITY__COOKIE_SECURE`), `SameSite=lax`, `Path=/api/v1/auth`. Имена и путь настраиваются в `UIFORGE_SECURITY__*`.
- Пагинация: `limit` (1–100, по умолчанию 30 для списков) и `cursor` — непрозрачная base64url-строка. Невалидный курсор — 422 `validation_failed`. В ответе `next_cursor` — `null` на последней странице.
- Валидация: 422 `validation_failed`, `details.errors` — список `{"field", "message", "type"}` без исходных значений.
- Идемпотентность: в REST пока не подключена; `idempotency_key` используется MCP-инструментами создания. Таблица `idempotency_key` и сервис готовы к подключению в REST.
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

Любая роль. Проверяет `EntitlementsPort.can_use_white_label(workspace_id)`. Пока заглушка Free, всегда 402 `plan_required` с `details.required_plan = "studio"`; после подключения биллинга отвечает брендированием с `white_label_available: true`.

## API-ключи агента

### `POST /api/v1/api-keys`

Только admin. Запрос: `{"name", "scopes": ["workspaces.view", ...]}`; scope-ы: `workspaces.view`, `workspaces.manage`, `members.manage`, `branding.manage`. Ответ 201: `{"id", "name", "prefix", "scopes", "created_at", "last_used_at": null, "revoked_at": null, "key"}`. Значение `key` (начинается с `uifk_`) показывается один раз; в БД хранятся SHA-256 и префикс.

### `GET /api/v1/api-keys`

Только admin. Ключи workspace с `prefix`, `scopes`, `last_used_at`, `revoked_at`, без секрета; курсорная пагинация.

### `DELETE /api/v1/api-keys/{api_key_id}`

Только admin. Отзывает ключ (повторный отзыв идемпотентен). Ответ 200: ключ с `revoked_at`. Неизвестный ключ — 404, невалидный UUID — 422.

## Служебные

- `GET /health` — 200 `{"status": "ok"}`.
- `GET /ready` — проверка БД, 200 `{"status": "ready"}` или 503 `{"status": "unavailable"}`.

## Чего пока нет

Эндпоинтов проектов, пресетов, дизайн-спек и экспорта в этом этапе нет: их добавят модули `pipeline`, `presets`, `export`. Права на них уже зафиксированы в матрице `ROLE_PERMISSIONS` (`project.read/write`, `preset.read/write`, `export.create`), новые роутеры используют `require_role(...)` из `app/core/dependencies.py`.
