# Мультиарендность

## Workspace и участие

Workspace — корень тенанта (`workspace.id`). Пользователь может участвовать в нескольких workspace через `membership` с ролью `admin`, `editor` или `viewer`; создатель workspace получает `admin`. Запросы к текущему workspace передают заголовок `X-Workspace-Id`; `get_workspace_access` ищет membership по паре (workspace_id, user_id) и при отсутствии отвечает 404. Пользователь не может читать или менять сущности чужого workspace.

Роли:

- `admin` — всё, включая участников, приглашения, брендирование, API-ключи и настройки workspace;
- `editor` — чтение workspace, участников и брендирования; в будущих модулях создание и правка проектов, пресетов и экспорт;
- `viewer` — только чтение.

Полная матрица — в [docs/security.md](docs/security.md). На каждом защищённом эндпоинте стоит `require_role(...)`; для будущих ручек проектов/пресетов/экспорта зарезервированы `project.read/write`, `preset.read/write`, `export.create`.

## Изоляция данных

- `workspace_id` есть во всех тенантных таблицах: `membership`, `invitation`, `branding`, `api_key`, `project`, `design_system_spec`, `generation_run`, `reference_asset`, `generation_artifact`, `preset`, `preset_revisions`, `export_package`, `subscription`, `idempotency_key`, `audit_log`.
- Репозитории тенантных сущностей создаются как `Repository(session, workspace_id)` и во всех запросах фильтруют по `workspace_id`; получить сущность по `id` без workspace нельзя. Исключения — служебные lookup-и по секрету/хешу: refresh-токен, ключ агента по хешу, приглашение по хешу токена.
- Для чужого или несуществующего workspace ответ 404: факт существования не раскрывается.
- Тест изоляции: `test_workspace_isolation_between_users` — 11 типов запросов от пользователя A к workspace B дают 404, включая смену роли и удаление участника. Для пайплайна `test_tenant_isolation_and_roles` проверяет проекты, референсы, генерации, спеки, экспорты и пользовательские пресеты; фоновый воркер забирает queued-прогоны системным запросом, но обработка идёт тенантными репозиториями с `workspace_id`.
- Лимиты тарифов вызываются через `EntitlementsPort.check_limit(workspace_id, resource)`: `projects`, `generations`, `presets`, `members`. При включённом модуле `billing` `generations` атомарно расходует месячный счётчик, остальные ресурсы считают строки workspace; превышение — 402 `limit_exceeded` с `suggested_plan`. Без модуля действует заглушка `FreeEntitlements`, которая не ограничивает.

## Приглашения

1. Admin создаёт приглашение `POST /api/v1/workspaces/current/invitations` с email и ролью.
2. Сервер генерирует `secrets.token_urlsafe(32)`, в `invitation` пишет только SHA-256, срок `expires_at` (`INVITATION_TTL_HOURS`, по умолчанию 7 суток), автора и `workspace_id`. Токен и `accept_url` возвращаются один раз в ответе.
3. Повторное создание приглашения на тот же email отзывает предыдущие ожидающие (`revoked_at`). Приглашение на уже состоящего участника — 409 `already_member`.
4. Приглашённый пользователь (зарегистрированный с тем же email) вызывает `POST /api/v1/invitations/accept` с токеном. Проверки: токен найден, не использован и не отозван, не истёк, email совпадает, членства ещё нет. Создаётся membership с ролью приглашения, приглашение помечается `accepted_at`/`accepted_by_user_id`.
5. Повторное принятие — 400 `invitation_invalid`, истёкшее — 410 `invitation_expired`, чужой email — 403 `forbidden`.

Тесты: `test_invitation_flow_stores_hash_and_grants_role`, `test_invitation_for_another_email_is_forbidden`, `test_expired_invitation_is_rejected`, `test_reinvite_revokes_previous_token`.

## Последний администратор

Смена роли или удаление участника, который остаётся единственным `admin`, запрещены — 409 `last_admin`. Если администраторов двое, один может снять роль с другого или выйти сам; после этого оставшийся администратор защищён. Тесты: `test_last_admin_is_protected`, MCP-тесты на смену роли и удаление.

## Брендирование и White Label

Брендирование workspace — одна запись `branding` (PK `workspace_id`): `display_name`, `theme` (JSON-словарь цветовых токенов), логотип (тип, байты, размер, SHA-256, время обновления).

- Записывается всегда, независимо от тарифа: `PATCH /api/v1/workspaces/current/branding`, `PUT .../branding/logo` (admin), MCP `branding_update` (scope `branding.manage`).
- Тема валидируется: ключи `^[a-z][a-z0-9_-]{0,39}$`, значения `#RGB`/`#RRGGBB`, до 64 токенов.
- Доступность White Label проверяет `EntitlementsPort.can_use_white_label(workspace_id)` из ядра. Модуль `billing` открывает её на активной подписке тарифа `studio`; на остальных тарифах (и без модуля, где работает `FreeEntitlements`) `GET /api/v1/workspaces/current/white-label` отвечает 402 `plan_required` (`required_plan: studio`), а `white_label_available` в ответах брендирования равен `false`. Брендирование при этом сохраняется всегда.

Тесты: `test_update_branding_and_validation`, `test_branding_requires_white_label_plan_but_always_saves`, `test_upload_and_fetch_logo`, `test_svg_logo_is_sanitized`.

## API-ключи и границы агента

Ключ выпускает admin workspace (`POST /api/v1/api-keys`); ключ привязан к одному workspace и набору scope-ов. Агент видит только workspace ключа: `workspaces_list` возвращает один workspace, `workspaces_create` создаёт новый workspace с владельцем ключа в роли admin, но этот ключ остаётся привязан к исходному workspace — для нового workspace нужен новый ключ. Каждое изменение агента пишется в `audit_log` с `actor=agent` и `user_id` владельца ключа.

## Аудит

`audit_log`: `workspace_id` (NULL только у платформенных событий `auth.register` и `auth.login`), `actor` (`admin` — человек через REST, `agent` — MCP-ключ, `system` — фон), `user_id`, `action`, `entity`, `entity_id`, `details` (JSON без секретов), `created_at`. Изменения пишут: `workspace.created/updated`, `invitation.created/accepted`, `membership.role_changed/removed`, `branding.updated/logo_updated`, `api_key.created/revoked`; агентские вызовы — те же действия с `actor=agent`. Секреты (ключи, токены приглашений, пароли) в `details` не попадают.
