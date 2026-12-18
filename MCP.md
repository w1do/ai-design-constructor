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
| `projects_list` | `projects.view` | Проекты workspace с курсорной пагинацией | — | `test_pipeline_mcp_tools_end_to_end` |
| `projects_show` | `projects.view` | Карточка проекта | чужой проект — `not_found` | `test_pipeline_mcp_tools_end_to_end` |
| `projects_create` | `projects.manage` | Создаёт проект | `idempotency_key` обязателен; аудит `project.created` | `test_pipeline_mcp_tools_end_to_end` |
| `projects_update` | `projects.manage` | Меняет название или описание | аудит `project.updated` | `test_pipeline_mcp_tools_end_to_end` |
| `projects_delete` | `projects.manage` | Удаляет проект и файлы его референсов, артефактов и экспортов | `confirm=true`, иначе `confirmation_required`; аудит `project.deleted` | `test_pipeline_mcp_tools_end_to_end`, `test_delete_project_removes_reference_artifact_and_export_files` |
| `projects_reference_upload` | `projects.manage` | До 50 референсов PNG/JPEG/WebP в base64 | magic bytes, лимиты; `idempotency_key`; аудит `reference.uploaded` | `test_pipeline_mcp_tools_end_to_end` |
| `projects_references_list` | `projects.view` | Референсы проекта | курсорная пагинация | `test_pipeline_mcp_tools_end_to_end` |
| `generation_start` | `generation.run` | Запускает генерацию по промту и `reference_ids` | `idempotency_key`; rate limit; лимит `generations`; аудит `generation.started` | `test_pipeline_mcp_tools_end_to_end` |
| `generation_status` | `projects.view` | Статус, этап, ошибка, версия спеки | статусы `queued/running/succeeded/partial/failed` | `test_pipeline_mcp_tools_end_to_end` |
| `generation_retry` | `generation.run` | Повторяет генерацию новым прогоном | `attempt + 1`, `parent_run_id`; аудит `generation.retried` | `test_pipeline_mcp_tools_end_to_end` |
| `generations_list` | `projects.view` | История генераций проекта | курсорная пагинация | `test_pipeline_mcp_tools_end_to_end` |
| `specs_show` | `projects.view` | Текущая или указанная версия JSON-спеки | `version` необязателен | `test_pipeline_mcp_tools_end_to_end` |
| `specs_patch` | `specs.manage` | JSON Patch с проверкой версии и схемы | устаревшая версия `conflict`, ошибки `details.errors`; аудит `spec.patched` | `test_pipeline_mcp_tools_end_to_end` |
| `llm_check` | `llm.check` | Проверка соединения с LLM | без ключа `llm_not_configured`, сбой `llm_unavailable` | `test_pipeline_mcp_tools_end_to_end` |
| `presets_list` | `presets.view` | Встроенные и пользовательские пресеты | поиск по имени/тегам, `match=any/all`, курсор | `test_pipeline_mcp_tools_end_to_end` |
| `presets_show` | `presets.view` | Пресет с JSON-спекой | встроенный `builtin:<slug>` или UUID workspace | `test_pipeline_mcp_tools_end_to_end` |
| `presets_create` | `presets.manage` | Пользовательский пресет workspace | валидация спеки, теги; `idempotency_key`; аудит `preset.created` | `test_pipeline_mcp_tools_end_to_end` |
| `presets_apply` | `presets.manage` | Применяет пресет к проекту | новая версия спеки; аудит `preset.applied` | `test_pipeline_mcp_tools_end_to_end` |
| `presets_revisions_list` | `presets.view` | История ревизий встроенного или пользовательского пресета | курсорная пагинация; встроенные ревизии из файлов, пользовательские из `preset_revisions` | `test_preset_revision_mcp_tools_and_scopes` |
| `presets_rollback` | `presets.manage` | Откат пресета к указанной ревизии | новая активная ревизия-копия, история сохраняется; спеки проектов не меняются; аудит `preset.rolled_back` | `test_preset_revision_mcp_tools_and_scopes` |
| `export_build` | `exports.build` | Собирает zip-пакет React/Astro/README | `idempotency_key`; `incomplete` и `missing_components`; аудит `export.built` | `test_pipeline_mcp_tools_end_to_end` |
| `export_download_info` | `projects.view` | Манифест пакета и `download_url` | чужой экспорт — `not_found` | `test_pipeline_mcp_tools_end_to_end` |
| `billing_plans_list` | `billing.view` | Тарифы Free/Pro/Studio с ценами и лимитами | порядок по цене | `test_mcp_billing_tools` |
| `billing_subscription_show` | `billing.view` | Тариф workspace, лимиты и расход ресурсов | — | `test_mcp_billing_tools` |
| `billing_checkout_create` | `billing.manage` | Создаёт платёж на Pro или Studio | `confirm=true` обязателен, иначе `confirmation_required`; `idempotency_key` обязателен; аудит `billing.checkout_created` | `test_mcp_billing_tools` |
| `billing_payments_list` | `billing.view` | Платежи workspace с суммами и статусами | курсорная пагинация; только свой workspace | `test_mcp_billing_tools` |
| `api_keys_list` | `workspaces.manage` | Ключи workspace: префикс, scope-ы, `last_used_at` | секрет ключа не отдаётся; курсорная пагинация | `test_api_keys_list_via_mcp` |

## Контракт

- Аргументы описаны Pydantic-схемами с русскими `description`; неизвестные поля и неверные типы дают `{"error": {"code": "validation_failed", "message", "details": {"errors": [...]}, "trace_id"}}` с `isError: true`.
- Успешный ответ — JSON в `content[0].text`: `{"data": ...}` или `{"data": [...], "next_cursor": "..."}`.
- Коды ошибок: `validation_failed`, `not_found`, `confirmation_required`, `forbidden`, `idempotency_conflict`, `last_admin`, `already_member`, `invitation_expired`, `invitation_invalid`, `plan_required`, `limit_exceeded`, `payment_failed`, `llm_not_configured`, `llm_unavailable`, `build_failed`, `internal_error`.
- Создающие инструменты требуют `idempotency_key` (8–128 символов). Повтор с теми же аргументами возвращает сохранённый ответ; тот же ключ с другими аргументами — `idempotency_conflict`. У `members_invite` повтор не содержит токен: он показывается только в первом ответе.
- Каждое изменение пишет `audit_log` с `actor=agent`, `user_id` владельца ключа и `workspace_id` ключа.

Детали протокола, scopes и подключения — [docs/mcp.md](docs/mcp.md). Тесты — `services/api/tests/test_mcp.py`.
