# Мок-адаптер API

Моки встроены в API-клиент и включаются только явно переменной `NEXT_PUBLIC_API_MOCKING=true`. В dev-режиме и обычной сборке по умолчанию используется реальный API по `NEXT_PUBLIC_API_URL`; моки нужны для демо и e2e (`pnpm build:mock`, `pnpm test:e2e`).

## Как устроено

- `src/shared/api/mocks/server.ts` — точка входа `handleMockRequest`, таблица маршрутов, задержка 20 мс, cookie `uiforge_csrf`, проверка сессии для непубличных маршрутов.
- `mocks/db.ts` — in-memory база на вкладку: пользователи, workspace, участники, приглашения, брендирование, логотипы, подписки, платежи, планы, пресеты, проекты, спеки, референсы, запуски, экспорты.
- `mocks/seed.ts` — стартовые данные: демо-пользователь `denis@uiforge.ru` / `correct-horse-battery`, два workspace, три участника, приглашение, проекты со спеками, подписка Pro и Free, платёж.
- `mocks/handlers/*` — обработчики по доменам: авторизация/пресеты/LLM, рабочее пространство и брендирование, биллинг, проекты/референсы/генерации/спека/экспорт.
- `mocks/runs.ts` — расчёт статусов генерации по времени, этапов и сохранения спеки только при успехе.
- `src/shared/spec/presets/` — 9 реальных пресетов из `PresetCatalog`; мок отдаёт их с `id` вида `builtin:<slug>`, как бэкенд.

Когда `NEXT_PUBLIC_API_MOCKING=true`, `apiRequest` не вызывает `fetch`, а импортирует мок-сервер динамически и передаёт ему метод, путь, тело (`FormData` тоже), query и `workspaceId` из стора. Формат ответов и ошибок совпадает с реальным API: `ApiError` с `code`, `message`, `details`, `traceId`, `status`; ошибки 402 содержат `resource`, `limit`, `used`, `suggested_plan`.

## Поддерживаемые маршруты

| Метод и путь                                                                                         | Назначение                                                                               |
| ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `GET /auth/me`                | Регистрация, вход/refresh/logout с cookies, профиль и проверка сессии.                   |
| `GET/POST /workspaces`, `GET/PATCH /workspaces/current`                                              | Список, создание и переименование рабочего пространства.                                 |
| `GET /workspaces/current/members`, `PATCH/DELETE .../members/{user_id}`                              | Участники и роли admin/editor/viewer, запрет снять последнего администратора.            |
| `GET/POST /workspaces/current/invitations`, `POST /invitations/accept`                               | Ожидающие приглашения, создание с токеном и принятие.                                    |
| `GET/PATCH /workspaces/current/branding`, `PUT/GET .../branding/logo`, `GET .../white-label`         | Название, тема, логотип и проверка White Label (`plan_required` на не-Studio).           |
| `GET /billing/plans`, `GET /billing/subscription`, `POST /billing/checkout`, `GET /billing/payments` | Тарифы, подписка, создание платежа с `payment_url` и история платежей.                   |
| `POST /llm/check`                                                                                    | Проверка соединения с LLM (успех, `llm_not_configured`, `llm_unavailable`).              |
| `GET /presets`, `GET /presets/{id}`, `POST /presets`                                                 | Каталог с поиском по имени/тегу, детали с `content`, создание пользовательского пресета. |
| `GET/POST /projects`, `GET/PATCH/DELETE /projects/{id}`                                              | Проекты workspace, лимит проектов.                                                       |
| `POST/GET /projects/{id}/references`                                                                 | Multipart-загрузка и список референсов (PNG/JPEG/WebP до 10 МБ, до 50).                  |
| `POST/GET /projects/{id}/generations`, `GET .../generations/{run_id}`, `POST .../retry`              | Запуск генерации, опрос статуса/этапов, повтор; спека сохраняется только при успехе.     |
| `GET/PATCH /projects/{id}/spec`                                                                      | Спека с версией, JSON Patch и 409 `conflict` при устаревшей версии.                      |
| `POST /projects/{id}/preset`                                                                         | Применение пресета к проекту новой версией спеки.                                        |
| `POST /projects/{id}/exports`, `GET .../{export_id}`, `GET .../download`                             | Сборка экспорта и скачивание blob.                                                       |

Все workspace-зависимые запросы требуют заголовок `X-Workspace-Id`; запрос к чужому workspace возвращает `404 not_found`, без заголовка — `400 workspace_required`, невалидный UUID — `422 validation_failed`. Неавторизованные запросы к защищённым маршрутам возвращают `401 unauthorized`.

## Сценарии для проверки

- **Пресеты.** `GET /presets` отдаёт 9 систем с тегами; поиск и выбор работают в студии и на странице «Шаблоны».
- **Генерация.** Новый запуск идёт 5,4 с: три этапа по 1,8 с. Этапы и статус вычисляются от времени старта, поэтому опрос каждые 900 мс показывает прогресс.
- **Ошибка и частичный результат.** Если в промте есть «ошибк»/«error»/«fail», запуск завершится `failed` с `error_code=llm_unavailable`; если «частичн»/«partial» — `partial`. Спека не сохраняется; кнопка «Повторить» создаёт новый запуск через `/retry`.
- **Лимиты.** На Free — 1 проект, 10 генераций, 3 пресета, 1 участник; при исчерпании возвращается 402 `limit_exceeded` с `suggested_plan`, интерфейс показывает предложение перейти на тариф выше.
- **Оплата.** При `setMockCheckoutFailure(true)` `POST /checkout` возвращает `failed` с `payment_url: null`, подписка и workspace остаются прежними. Успешный checkout создаёт `pending`-платёж с `payment_url`.
- **LLM.** `POST /llm/check` возвращает модель и base URL или ошибку `llm_not_configured` / `llm_unavailable`.
- **Брендирование.** Форма сохраняет название, тему и загружает логотип PNG/WebP/SVG до 1 МБ; на не-Studio показывается предложение перейти на Studio.
- **Роли.** Роль `viewer`/`editor` не может приглашать и менять роли; последнего администратора нельзя понизить (`409 last_admin`).

## Ограничения

- База живёт в памяти вкладки: перезагрузка страницы сбрасывает созданные проекты, приглашения, смену тарифа и выход из аккаунта.
- Сессия моков хранится в памяти, а access-токен в клиенте — только в памяти вкладки; после перезагрузки в мок-режиме снова активен демо-пользователь.
- Экспорт в моках возвращает метаданные и простой blob вместо zip-архива.
- Мок-сервер включается только при сборке с `NEXT_PUBLIC_API_MOCKING=true`; после смены флага нужна пересборка.

## Тесты

- `src/shared/api/client.test.ts` — реальный режим с подменённым `fetch` (Bearer, workspace, CSRF, multipart, refresh после 401, конверт 402) и мок-режим (профиль и защита после выхода).
- `src/shared/api/workspace.test.ts` — изоляция данных по workspace и ошибки заголовка.
- `src/shared/api/pricing.test.ts` — ошибка оплаты не меняет тариф; успешный checkout отдаёт `payment_url`.
- `src/features/pricing/PricingView.test.tsx` — тот же сценарий ошибки оплаты в интерфейсе.
- `src/features/spec-editor/specStore.test.ts` — схема, HEX/oklch, контраст WCAG, допустимые варианты компонентов, undo/redo и превью.
- `src/features/preset-gallery/presetFilter.test.ts` — 9 реальных пресетов и фильтры.
