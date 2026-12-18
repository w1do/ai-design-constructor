# Биллинг, тарифы и Platega

Модуль `billing` в `services/api/app/modules/billing` хранит тарифы, подписку workspace, платежи и счётчики генераций. Он же отдаёт реализацию `EntitlementsPort` — её вызывают `workspaces` (White Label) и `pipeline` (лимиты проектов и генераций).

## Тарифы

Каталог тарифов — `app/modules/billing/catalog.py` (`PLAN_SEEDS`). Цены и лимиты не зашиты в логике: при первом обращении к биллингу строки досоздаются в таблице `billing_plan`, дальше сервис читает их из БД. Деньги — целые минорные единицы (копейки).

| Тариф | Цена, коп. | Проекты | Генерации в месяц | Пресеты | Участники | White Label |
| --- | --- | --- | --- | --- | --- | --- |
| `free` | 0 | 1 | 10 | 3 | 1 | нет |
| `pro` | 199000 | 5 | 100 | 20 | 5 | нет |
| `studio` | 499000 | 50 | 1000 | 100 | 25 | да |

Значения — стартовые допущения продукта; правка каталога действует на новые строки. Уже заведённый тариф в БД можно изменить отдельно, запросы читают БД.

Подписка workspace — таблица `subscription` (одна на workspace). Если строки ещё нет, workspace считается на `free` с активной подпиской; строка создаётся при первом чтении подписки, оплате или проверке White Label.

## Лимиты и `EntitlementsPort`

Реализация — `BillingEntitlements` (`entitlements.py`), регистрируется в портах модуля вместо заглушки `FreeEntitlements`. Интерфейс из `app/core/contracts.py`:

- `can_use_white_label(workspace_id) -> bool` — `true`, только если подписка активна и её тариф открывает White Label (сейчас `studio`).
- `check_limit(workspace_id, resource) -> None` — проверка лимита; при исчерпании бросает `AppError` с кодом `limit_exceeded` (HTTP 402) и `details = {resource, limit, used, suggested_plan}`. `suggested_plan` — самый дешёвый тариф дороже текущего, чей лимит по этому ресурсу выше использованного; для верхнего тарифа — `null`.
- `resource` — одно из `projects`, `generations`, `presets`, `members`.

Поведение по ресурсам:

- `generations` — атомарный расход счётчика `usage_counter` за календарный месяц UTC: `UPDATE ... SET count = count + 1 WHERE count < limit RETURNING count`, при отсутствии строки — вставка `count = 1` с повтором обновления при гонке. Поэтому вызов `check_limit(..., "generations")` в момент запуска генерации одновременно проверяет и списывает одну генерацию; при откате транзакции запроса списание откатывается вместе с ней.
- `projects`, `presets`, `members` — подсчёт существующих строк таблиц `project`, `preset`, `membership` по `workspace_id`; `check_limit` ничего не инкрементирует, ресурс создаёт владелец таблицы.
- Если `session` запроса уже открыта (через contextvar `request_session` в `app/core/db.py`), проверка идёт в ней; вне запроса (фоновая задача, тест) адаптер открывает свою сессию и транзакцию.

После подтверждённого платежа `subscription.plan` меняется на оплаченный тариф, лимиты сразу читаются из нового тарифа.

## REST `/api/v1/billing`

Публичных и тенантных ручек нет в обход RBAC: `GET /plans` без авторизации, остальные — Bearer + `X-Workspace-Id`, роли указаны ниже.

### `GET /api/v1/billing/plans`

Без авторизации. Ответ 200: `{"data": [{"code", "name", "price_minor", "currency", "white_label", "limits": {"projects", "generations_per_month", "presets", "members"}}]}`. Порядок — по цене.

### `GET /api/v1/billing/subscription`

Любая роль workspace. Ответ 200: `{"data": {"workspace_id", "plan", "plan_name", "status", "current_period_end", "white_label_available", "limits": {...}, "usage": {"period_start", "projects", "generations", "presets", "members"}}}`.

### `POST /api/v1/billing/checkout`

Только admin. Запрос: `{"plan_code": "pro" | "studio", "return_url": "необязательно", "failed_url": "необязательно", "idempotency_key": "необязательно, 8–128 символов"}`; ключ можно передать заголовком `Idempotency-Key`. Сумма и тариф берутся из `billing_plan` в БД, поля `amount`/`plan` из запроса запрещены (`extra="forbid"`).

`return_url` и `failed_url` по умолчанию — `<UIFORGE_SERVICES__FRONTEND_URL>/billing/success` и `/billing/failed` (или значения `UIFORGE_PLATEGA__RETURN_URL` / `FAILED_URL`). Присланный адрес допускается только с хоста из разрешённых: хост `frontend_url`, хосты настроенных `return_url`/`failed_url` и список `UIFORGE_PLATEGA__ALLOWED_RETURN_HOSTS`. Иначе 422 `validation_failed` — защита от open redirect. Схемы только `http`/`https`, учётные данные в адресе запрещены.

Повтор с тем же `idempotency_key` и тем же тарифом возвращает существующий платёж (без второго платежа у провайдера); тот же ключ с другим тарифом — 409 `idempotency_conflict`.

Ответ 201: `{"data": {"id", "plan_code", "amount_minor", "currency", "status", "failure_reason", "message", "created_at", "paid_at", "payment_url"}}`. При ошибке провайдера на создании платёж сохраняется со статусом `failed` и понятной причиной в `message`/`failure_reason`, подписка не меняется.

### `GET /api/v1/billing/payments`

Только admin. Курсорная пагинация `cursor` и `limit` (1–100, по умолчанию 30), только платежи текущего workspace. Ответ 200: `{"data": [Payment], "next_cursor": ...}`; `Payment` — как в checkout, без `payment_url`.

### `POST /api/v1/billing/webhooks/platega`

Без Bearer-аутентификации, но с проверкой секрета и отдельным rate limit (`UIFORGE_BILLING__WEBHOOK_ATTEMPTS_PER_MINUTE` на IP, окно `RATE_LIMIT__WINDOW_SECONDS`).

1. Секрет в заголовке `X-Callback-Secret` сравнивается с `UIFORGE_PLATEGA__WEBHOOK_SECRET` через `hmac.compare_digest`; пустой/неверный/отсутствующий секрет — 403 `forbidden`, ничего не меняется. Если секрет не настроен, вебхуки отклоняются.
2. Платёж ищется по идентификатору провайдера из тела (`id` / `transactionId` / `paymentId`). Сумма, тариф и workspace берутся только из строки `payment` в БД; лишние поля тела игнорируются.
3. Статус до применения перепроверяется повторным запросом к провайдеру (`get_payment`). Только подтверждённый статус и совпавшая сумма переводят платёж в `succeeded`, а подписку — на оплаченный тариф (период 30 дней).
4. Отмена или ошибка провайдера, а также несовпадение суммы переводят платёж в `failed` с причиной; тариф, лимиты и подписка не меняются.
5. Повторный вебхук по уже завершённому платежу (`succeeded`/`failed`) возвращает текущее состояние без повторных изменений подписки и записей аудита.
6. Если провайдер недоступен при проверке статуса, возвращается 502 `payment_failed`, платёж остаётся `pending` до повтора вебхука.

Аудит: `billing.checkout_created` (admin или agent), `billing.payment_failed`, `billing.payment_succeeded`, `billing.subscription_changed` (system на вебхуке) с `payment_id`, тарифом и суммой; секреты и полные тела запросов в аудит не пишутся.

## MCP

Инструменты модуля (`tools.py`), scopes — `billing.view` / `billing.manage`:

- `billing_plans_list` (`billing.view`) — тарифы;
- `billing_subscription_show` (`billing.view`) — подписка и расход ресурсов;
- `billing_checkout_create` (`billing.manage`) — создание платежа; обязательны `idempotency_key` и `confirm: true`, без `confirm` — `confirmation_required`;
- `billing_payments_list` (`billing.view`) — платежи workspace с курсором.

## Platega: допущения адаптера

Точный API Platega на момент реализации не сверялся с боевой документацией; всё специфичное вынесено в `app/modules/billing/platega.py`, чтобы правка не задевала сервис. Приняты следующие допущения — **сверить с актуальной документацией Platega перед production**:

- Создание платежа: `POST {UIFORGE_PLATEGA__BASE_URL}/transaction/process`, заголовки `X-MerchantId` и `X-Secret`, JSON `{"paymentMethod": "SBP", "paymentDetails": {"amount": <minor>, "currency": "RUB"}, "description", "returnUrl", "failedUrl", "payload": "<payment_id>"}`.
- Ответ создания: `transactionId`/`id`/`paymentId` и `redirectUrl`/`url`/`paymentUrl`; поддерживается обёртка `data`. Если поле не найдено — ошибка провайдера.
- Статус: `GET {BASE_URL}/transaction/{provider_payment_id}` с теми же заголовками; статусы `CONFIRMED`, `CANCELED`/`CANCELLED`, `FAILED`/`ERROR`, остальные трактуются как `pending`; сумма — `amount` в минорных единицах (целое или строка цифр).
- Callback: заголовок `X-Callback-Secret` со значением `UIFORGE_PLATEGA__WEBHOOK_SECRET`; тело содержит `id`/`transactionId`/`paymentId` и `status`. Подпись тела HMAC не проверяется — если Platega подписывает callback иначе, заменить проверку в `verify_callback` и способ получения идентификатора.
- Деньги наружу передаются в минорных единицах. Если API Platega ожидает рубли десятичной строкой, адаптер нужно перевести на мажорные единицы и зафиксировать обратное преобразование.
- Таймаут запросов — `UIFORGE_PLATEGA__TIMEOUT_SECONDS`; тело ответа и заголовки с секретом не логируются, ошибки наружу содержат только HTTP-код/факт недоступности.

Выбор провайдера (`providers.py`): при заданных `merchant_id`, `secret` и `webhook_secret` используется `PlategaPaymentProvider`, иначе в development/test — `MockPaymentProvider` (создаёт платёж, статус по умолчанию `CONFIRMED`, управляется методами тестов). В production без настроек Platega модуль не стартует (`ModuleConfigurationError`).

## Настройки

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_PLATEGA__RETURN_URL` | не задан | адрес возврата по умолчанию; без него `<FRONTEND_URL>/billing/success` |
| `UIFORGE_PLATEGA__FAILED_URL` | не задан | адрес после неуспешной оплаты; без него `<FRONTEND_URL>/billing/failed` |
| `UIFORGE_PLATEGA__ALLOWED_RETURN_HOSTS` | `[]` | дополнительные хосты, разрешённые для `return_url`/`failed_url` |
| `UIFORGE_PLATEGA__TIMEOUT_SECONDS` | `10` | таймаут запросов к Platega |
| `UIFORGE_BILLING__WEBHOOK_ATTEMPTS_PER_MINUTE` | `120` | лимит вебхуков на IP в минуту |

Остальные переменные Platega — в [env.md](env.md). Модуль включается в `UIFORGE_ENABLED_MODULES` (`billing` есть в списке `.env.example`; без него работает заглушка `FreeEntitlements`).

## Таблицы

- `billing_plan` — тарифы (seed из `catalog.py`).
- `subscription` — подписка workspace (тариф, статус, провайдер, конец периода).
- `payment` — платежи: `workspace_id`, `plan_code`, `amount_minor`, `currency`, `status` (`pending`/`succeeded`/`failed`), `provider`, `provider_payment_id`, `checkout_url`, `failure_reason`, `idempotency_key`, `paid_at`.
- `usage_counter` — счётчики за период: `workspace_id`, `resource`, `period_start`, `count`; уникальность `(workspace_id, resource, period_start)`.

Миграция — `migrations/versions/0003_billing.py`, зависит от `0002_pipeline`.
