# MCP

MCP-сервер UI Forge — часть основного FastAPI-приложения. Транспорт — Streamable HTTP по пути `/mcp` (`UIFORGE_API__MCP_PATH`), режим stateless, ответы JSON. Используется официальный SDK `mcp` 1.x (FastMCP) с переопределёнными `list_tools` и `call_tool`.

## Подключение

1. Администратор workspace выпускает ключ: `POST /api/v1/api-keys` с именем и scope-ами. Значение `uifk_...` показывается один раз.
2. Клиент шлёт заголовок `Authorization: Bearer <ключ>` на `/mcp`.
3. Первый инструмент, который стоит вызвать, — `capabilities`: он возвращает данные ключа, видимые инструменты, скрытые инструменты с причиной и каталог scope-ов.

Пример клиента:

```bash
curl -s http://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer uifk_..." \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"agent","version":"1"}}}'
```

Для Python SDK:

```python
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

async with httpx.AsyncClient(
    base_url="http://127.0.0.1:8000",
    headers={"Authorization": "Bearer uifk_..."},
) as http_client:
    async with streamable_http_client("http://127.0.0.1:8000/mcp", http_client=http_client) as (
        read,
        write,
        _,
    ):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("capabilities", {})
```

## Scope-ы

| Scope | Что открывает |
| --- | --- |
| `workspaces.view` | `workspaces_list`, `workspaces_show`, `members_list`, `branding_show` |
| `workspaces.manage` | `workspaces_create`, `workspaces_update`, `api_keys_list` |
| `members.manage` | `members_invite`, `members_change_role`, `members_remove` |
| `branding.manage` | `branding_update` |
| `projects.view` | `projects_list`, `projects_show`, `projects_references_list`, `generation_status`, `generations_list`, `specs_show`, `export_download_info` |
| `projects.manage` | `projects_create`, `projects_update`, `projects_delete`, `projects_reference_upload` |
| `presets.view` | `presets_list`, `presets_show`, `presets_revisions_list` |
| `presets.manage` | `presets_create`, `presets_apply`, `presets_rollback` |
| `generation.run` | `generation_start`, `generation_retry` |
| `specs.manage` | `specs_patch` |
| `exports.build` | `export_build` |
| `llm.check` | `llm_check` |
| `billing.view` | `billing_plans_list`, `billing_subscription_show`, `billing_payments_list` |
| `billing.manage` | `billing_checkout_create` |

`capabilities` доступен любому валидному ключу. Scope-ы не иерархичны: `workspaces.manage` без `workspaces.view` не открывает чтение. Ключ без нужного scope не видит инструмент в `tools/list`, а прямой вызов получает `forbidden` с `details.required_scope`. Ключ действует в своём workspace; чужие workspace недоступны.

## Контракт инструментов

- Аргументы — Pydantic-схемы с русскими `description`; лишние поля запрещены.
- Успех: `content[0].text` — JSON `{"data": ...}` или `{"data": [...], "next_cursor": "..."}`.
- Ошибка: `isError: true`, `content[0].text` — `{"error": {"code", "message", "details", "trace_id"}}`.
- Коды: `validation_failed`, `not_found`, `confirmation_required`, `forbidden`, `idempotency_conflict`, `last_admin`, `already_member`, `invitation_invalid`, `invitation_expired`, `plan_required`, `limit_exceeded`, `payment_failed`, `llm_not_configured`, `llm_unavailable`, `build_failed`, `internal_error`.
- Изменяющие инструменты пишут `audit_log` с `actor=agent`; владелец ключа попадает в `user_id`.
- Списочные инструменты принимают `cursor` и `limit` (1–100, по умолчанию 30) и возвращают `next_cursor`.

### Идемпотентность

`workspaces_create` и `members_invite` требуют `idempotency_key` (8–128 символов). Запись `idempotency_key` (workspace, action, key, хеш запроса, ответ, срок 24 часа) создаётся в той же транзакции, что и сущность.

- Повтор с теми же аргументами возвращает сохранённый ответ, дубль не создаётся.
- Тот же ключ с другими аргументами — `idempotency_conflict`.
- У `members_invite` в сохранённый ответ не входит токен приглашения: первый вызов возвращает `token` и `accept_url`, повтор — те же id с `token: null`, чтобы не хранить токен в открытом виде вне хеша.

### Подтверждение

`members_change_role`, `members_remove`, `projects_delete` и `billing_checkout_create` требуют `confirm: true`. Без него возвращается `confirmation_required`, состояние не меняется; для checkout без подтверждения платёж не создаётся. Последнего администратора нельзя понизить или удалить — `last_admin`.

### Пайплайн, пресеты и экспорт

Инструменты `projects_*`, `generation_*`, `generations_list`, `specs_*`, `presets_*`, `export_*`, `llm_check` — тонкие адаптеры над теми же сервисами, что и REST. `projects_create`, `projects_reference_upload`, `generation_start`, `presets_create`, `export_build` требуют `idempotency_key`; `projects_delete` — `confirm=true`. Генерация выполняется фоновым воркером: `generation_start` возвращает `queued`-прогон, дальнейшее состояние — `generation_status`. Лимиты тарифов идут через `EntitlementsPort.check_limit`. Референсы в MCP передаются base64 (`projects_reference_upload`), генерация принимает их идентификаторы. `presets_revisions_list` читает файловые ревизии встроенных пресетов и таблицу `preset_revisions` пользовательских, `presets_rollback` создаёт новую ревизию-копию и не меняет спеки проектов. Ошибки `llm_not_configured`, `llm_unavailable`, `build_failed`, `limit_exceeded` описаны в [docs/pipeline.md](pipeline.md).

## Брендирование

`branding_update` принимает `display_name`, `theme` и `logo_base64` (PNG/WebP/SVG до 1 МБ). `null` в `display_name` или `theme` очищает поле. Значения сохраняются всегда, даже если White Label недоступен на тарифе; доступность отражается флагом `white_label_available` в ответах `branding_show` и `branding_update`.

## Биллинг

`billing_plans_list`, `billing_subscription_show`, `billing_checkout_create` и `billing_payments_list` — тонкие адаптеры над `BillingService`. `billing_checkout_create` принимает `plan_code`, `idempotency_key` и `confirm`; без `confirm=true` — `confirmation_required`, повтор ключа с тем же тарифом возвращает тот же платёж, с другим — `idempotency_conflict`. Сумма и тариф берутся из БД, клиент их не передаёт. Подробности — [billing.md](billing.md).

## Реализация и тесты

- Ядро: `services/api/app/core/mcp/` (`server.py`, `tools.py`, `context.py`, `scopes.py`, `capabilities.py`).
- Инструменты модулей: `modules/identity/tools.py`, `modules/workspaces/tools.py`, `modules/pipeline/tools.py`, `modules/presets/tools.py`, `modules/export/tools.py`, `modules/billing/tools.py`.
- Авторизация: `McpAuthMiddleware` в `services/api/app/core/middleware.py`; принципал кладётся в contextvar, `list_tools` и `call_tool` читают его.
- Монтирование: `app/application.py` добавляет ASGI-обработчик Streamable HTTP на `mcp_path` (без редиректов), менеджер сессий запускается в lifespan.
- Тесты: `services/api/tests/test_mcp.py` — по вызову `tools/call` на каждый инструмент, а также проверки scope-фильтрации, confirm, идемпотентности, аудита `actor=agent`, ошибок валидации и 401 без ключа; `test_pipeline_mcp.py` — инструменты пайплайна, пресетов, экспорта и LLM, скрытие по scope-ам; `test_billing.py` — `billing_*`, confirm, идемпотентность и аудит.

Каталог инструментов — [MCP.md](../MCP.md).
