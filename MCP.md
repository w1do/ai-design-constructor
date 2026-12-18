# MCP-инструменты

Транспорт — Streamable HTTP на `/mcp`, без сессий, JSON-ответы. Авторизация — `Authorization: Bearer uifk_...`, ключ выпускает администратор workspace через `POST /api/v1/api-keys`. Инструменты вне scope-ов ключа не попадают в `tools/list` и при прямом вызове отвечают `forbidden`.

## Каталог

| Инструмент | Scope | Что делает | Особенности | Тест |
| --- | --- | --- | --- | --- |
| `capabilities` | — | Видимые и скрытые инструменты ключа, причина скрытия, каталог scope-ов | доступен любому валидному ключу | `test_capabilities_lists_available_and_hidden_tools` |
| `workspaces_list` | `workspaces.view` | Workspace, к которому привязан ключ | курсор и limit в схеме, возвращает один workspace | `test_workspaces_list_and_show` |
| `workspaces_show` | `workspaces.view` | Карточка workspace ключа | — | `test_workspaces_list_and_show` |
| `workspaces_create` | `workspaces.manage` | Создаёт workspace, владелец ключа становится admin | `idempotency_key` обязателен, повтор не создаёт дубль; аудит `workspace.created` | `test_workspaces_create_is_idempotent_and_audited` |
| `workspaces_update` | `workspaces.manage` | Переименовывает workspace ключа | аудит `workspace.updated` | `test_workspaces_update_renames_current_workspace` |
| `members_list` | `workspaces.view` | Участники с email, именем и ролью | курсорная пагинация | `test_members_list_with_pagination` |
| `members_invite` | `members.manage` | Приглашение по email с ролью; токен в ответе один раз | `idempotency_key` обязателен, повтор возвращает тот же id без токена; аудит `invitation.created` | `test_members_invite_is_idempotent_and_token_shown_once` |
| `members_change_role` | `members.manage` | Меняет роль участника | нужен `confirm=true`, иначе `confirmation_required`; последнего admin снять нельзя (`last_admin`); аудит `membership.role_changed` | `test_members_change_role_requires_confirm_and_protects_last_admin` |
| `members_remove` | `members.manage` | Удаляет участника | нужен `confirm=true`; последнего admin удалить нельзя; аудит `membership.removed` | `test_members_remove_requires_confirm` |
| `branding_show` | `workspaces.view` | Название, тема, логотип, флаг `white_label_available` | — | `test_branding_show_and_update_with_logo` |
| `branding_update` | `branding.manage` | Обновляет название, тему и/или логотип base64 | запись всегда сохраняется; невалидные hex-цвета и файлы дают `validation_failed`; аудит `branding.updated` / `branding.logo_updated` | `test_branding_show_and_update_with_logo` |
| `api_keys_list` | `workspaces.manage` | Ключи workspace: префикс, scope-ы, `last_used_at` | секрет ключа не отдаётся; курсорная пагинация | `test_api_keys_list_via_mcp` |

## Контракт

- Аргументы описаны Pydantic-схемами с русскими `description`; неизвестные поля и неверные типы дают `{"error": {"code": "validation_failed", "message", "details": {"errors": [...]}, "trace_id"}}` с `isError: true`.
- Успешный ответ — JSON в `content[0].text`: `{"data": ...}` или `{"data": [...], "next_cursor": "..."}`.
- Коды ошибок: `validation_failed`, `not_found`, `confirmation_required`, `forbidden`, `idempotency_conflict`, `last_admin`, `already_member`, `invitation_expired`, `invitation_invalid`, `plan_required`, `internal_error`.
- Создающие инструменты требуют `idempotency_key` (8–128 символов). Повтор с теми же аргументами возвращает сохранённый ответ; тот же ключ с другими аргументами — `idempotency_conflict`. У `members_invite` повтор не содержит токен: он показывается только в первом ответе.
- Каждое изменение пишет `audit_log` с `actor=agent`, `user_id` владельца ключа и `workspace_id` ключа.

Детали протокола, scopes и подключения — [docs/mcp.md](docs/mcp.md). Тесты — `services/api/tests/test_mcp.py`.
