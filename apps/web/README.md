# UI Forge — веб-интерфейс студии AI-дизайна

Фронтенд SaaS «UI Forge»: промт и референсы превращаются в дизайн-систему, живое превью, визуальный редактор токенов и экспорт для React и Astro. Интерфейс повторяет референс тёмной студии и работает с реальным API `services/api`; встроенные моки остаются переключаемым режимом для e2e и демо.

## Стек

Next.js 16 (App Router), React 19, TypeScript strict, Tailwind CSS 4, компоненты в подходе shadcn/ui на Radix UI, TanStack Query 5, zustand 5, zod 4, lucide-react. Тесты: Vitest + Testing Library, Playwright. Пакетный менеджер: pnpm с зафиксированным `pnpm-lock.yaml`.

## Быстрый старт

```bash
corepack enable
pnpm install --frozen-lockfile
cp .env.example .env.local
pnpm dev
```

Откройте <http://localhost:3000>. По умолчанию dev-режим ходит в реальный API по `NEXT_PUBLIC_API_URL` (`http://localhost:8000/api/v1`). Поднимите бэкенд по инструкции из корневого `README.md` (`make up` или `cd services/api && uv run uvicorn app.main:app`). Страницы `/login` и `/register` работают с настоящим бэкендом: после входа приложение выбирает рабочее пространство, а если его нет — создаёт «Личное пространство». Незалогиненного пользователя защищённые маршруты перенаправляют на `/login`.

Для демо и e2e без бэкенда задайте `NEXT_PUBLIC_API_MOCKING=true`:

```bash
NEXT_PUBLIC_API_MOCKING=true pnpm dev
```

Демо-аккаунт моков: `denis@uiforge.ru` / `correct-horse-battery`.

## Переменные окружения

| Переменная                | По умолчанию                   | Назначение                                                                                 |
| ------------------------- | ------------------------------ | ------------------------------------------------------------------------------------------ |
| `NEXT_PUBLIC_API_URL`     | `http://localhost:8000/api/v1` | Базовый URL API `services/api`. Встраивается в клиентскую сборку.                          |
| `NEXT_PUBLIC_APP_URL`     | `http://localhost:3000`        | Публичный адрес приложения для `metadataBase`.                                             |
| `NEXT_PUBLIC_API_MOCKING` | `false`                        | `true` включает встроенный мок-адаптер для демо/e2e. Любое другое значение — реальный API. |

Переменные проверяются zod при старте (`src/shared/config/env.ts`). В `NEXT_PUBLIC_*` нет секретов: ключ LLM хранится на сервере, refresh-токен — в httpOnly-cookie, access-токен живёт только в памяти вкладки и обновляется через `/auth/refresh`.

## Команды

| Команда                             | Что делает                                                                                          |
| ----------------------------------- | --------------------------------------------------------------------------------------------------- |
| `pnpm dev`                          | Dev-сервер Next.js с реальным API по умолчанию.                                                     |
| `pnpm build`                        | Production-сборка (standalone) с реальным API.                                                      |
| `pnpm build:mock`                   | Production-сборка с моками (`NEXT_PUBLIC_API_MOCKING=true`) для демо/e2e.                           |
| `pnpm start`                        | Запуск собранного приложения.                                                                       |
| `pnpm lint`                         | ESLint: Next + strict TypeScript, `no-console`, запрет `any`.                                       |
| `pnpm typecheck`                    | `tsc --noEmit`.                                                                                     |
| `pnpm test`                         | Vitest: схема и контраст, редактор, пресеты, клиент API (реальный и мок-режимы), workspace, оплата. |
| `pnpm test:e2e`                     | Собирает мок-сборку и запускает Playwright: маршруты, авторизация, генерация, студия, скриншоты.    |
| `pnpm format` / `pnpm format:write` | Проверка и запись форматирования Prettier.                                                          |
| `pnpm gen:api`                      | Генерация типов из OpenAPI через `openapi-typescript` по URL из `NEXT_PUBLIC_API_URL`.              |

E2E запускает `next start` на порту 3100 и использует Chromium. Перед первым запуском браузера: `pnpm exec playwright install chromium`.

## API и типы

- `src/shared/api/generated.ts` генерируется из OpenAPI (`pnpm gen:api`) и закоммичен. Ручные типы в `types.ts` заменены алиасами на `components["schemas"]`.
- `src/shared/api/client.ts` — реальный клиент: отправляет `Authorization: Bearer`, `X-Workspace-Id`, CSRF-заголовок `X-CSRF-Token` из cookie `uiforge_csrf`, поддерживает `multipart/form-data`, обновляет access-токен по 401 через `POST /auth/refresh` с double-submit CSRF и разбирает конверт ошибки `{"error":{"code","message","details","trace_id"}}`.
- `src/shared/api/endpoints.ts` покрывает auth (register/login/refresh/logout/me), workspace/участников/приглашения/брендирование/логотип, проекты, референсы (multipart), генерации (опрос статуса и retry), спеку GET/PATCH с optimistic version и JSON Patch, пресеты (поиск по имени и тегу), экспорт (сборка и скачивание zip), проверку LLM и биллинг (тарифы, подписка, checkout с редиректом на `payment_url`, платежи).
- Ошибки 402 `limit_exceeded` и `plan_required` показываются предложением перейти на тариф выше. Ошибка оплаты не меняет отображаемый тариф: checkout передаёт `plan_code`, при `payment.status = failed` интерфейс остаётся на текущем плане.
- При `NEXT_PUBLIC_API_MOCKING=true` запросы уходят в мок-адаптер `src/shared/api/mocks/server.ts` с теми же путями, конвертами и кодами ошибок.

## Схема дизайн-системы и пресеты

`src/shared/spec/schema.ts` и `colors.ts` зеркалят валидацию пакета `packages/design-system`: `meta`, `tokens.colors.light/dark`, `typography` (families/sizes/line_heights/weights), `spacing`, `radii`, `shadows` в формате `ShadowSpec`, `motion`, `breakpoints`, `components` с фиксированными `variants`, `states`, `a11y`, `responsive` и `tokens`, `page_composition`, `accessibility`, `references_summary`. Поддерживаются HEX и `oklch`, контраст WCAG считается по обеим темам, нормализация и ограничения совпадают с серверными. Редактор компонентов предлагает только допустимые схемой варианты, а редактор токенов отклоняет значения, не проходящие схему или контраст.

В `src/shared/spec/presets/` лежат 9 реальных пресетов из `PresetCatalog` (`SaaS Modern`, `SaaS Light`, `E-commerce Editorial`, `Portfolio Studio`, `Agency Bold`, `Real Estate Premium`, `Landing Launch`, `Blog Readable`, `Dashboard Dense`); моки отдают их с идентификаторами `builtin:<slug>`.

## Lighthouse

Замер production-сборки (Lighthouse 13.9.0, мобильная эмуляция, локальный сервер, моки):

| Страница   | Performance | Accessibility | Best Practices | SEO |
| ---------- | ----------- | ------------- | -------------- | --- |
| `/login`   | 100         | 100           | 96             | 100 |
| `/pricing` | 99          | 100           | 96             | 100 |

Best Practices 96 — предупреждение Chrome DevTools о CSP: Next.js требует `'unsafe-inline'` для встроенного bootstrap-скрипта. Публичные страницы вынесены из тяжёлой оболочки приложения: `/login` и `/register` используют только тему, Query-провайдер и форму, `/pricing` — лёгкий публичный заголовок и Query-провайдер без рейла, командной палитры и диалогов студии.

## Структура

```text
src/
  app/                 маршруты App Router, layout, провайдеры, globals.css
  features/            продуктовые фичи: studio, prompt-composer, preview, spec-editor,
                       preset-gallery, export-panel, workspace, pricing, billing, auth и другие
  shared/              ui, api (generated/types/client/mocks), spec, lib, config, store
docs/                  архитектура, токены, моки и скриншоты
e2e/                   Playwright-сценарии
```

Подробности: [docs/architecture.md](docs/architecture.md), [docs/design-tokens.md](docs/design-tokens.md), [docs/mocks.md](docs/mocks.md).

## Скриншоты

- [Главная 1672×941](docs/screenshots/home-1672x941.png) — сверка с референсом.
- [Главная 360×800](docs/screenshots/home-360x800.png) и [полная мобильная](docs/screenshots/home-360-full.png).
- [Тарифы 1440×900](docs/screenshots/pricing-1440x900.png) и [тарифы 360×800](docs/screenshots/pricing-360x800.png).
- [Вход 1440×900](docs/screenshots/login-1440x900.png).

## Docker

```bash
docker build -t ui-forge-web .
docker run --rm -p 3000:3000 ui-forge-web
```

Сборка многостадийная, использует `output: "standalone"` и запускается от непривилегированного пользователя. По умолчанию образ собирается под реальный API. Для демо с моками:

```bash
docker build --build-arg NEXT_PUBLIC_API_MOCKING=true \
  --build-arg NEXT_PUBLIC_API_URL=https://api.example.ru/api/v1 -t ui-forge-web .
```

## Безопасность

- Превью UI Kit рендерится в `iframe` с `srcDoc` и `sandbox="allow-same-origin"` без `allow-scripts`. Пользовательский HTML не вставляется через `dangerouslySetInnerHTML`.
- CSS превью собирается только из токенов, прошедших zod-валидацию: HEX/oklch-цвета, шрифты, тени, длины и кривые анимации проверяются по правилам пакета схемы.
- CSP, `frame-ancestors 'none'`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` и `X-Frame-Options` заданы в `next.config.ts`; `connect-src` включает origin API.
- Access-токен хранится только в памяти вкладки и не пишется в localStorage; refresh-токен и CSRF-cookie выставляет бэкенд. API-клиент шлёт `credentials: "include"`, `Authorization`, `X-CSRF-Token`, `X-Workspace-Id` и разбирает единый формат ошибки.
- Логотип и иконки-бренды показываются через `<img>`; скачивание логотипа и экспорта идёт через авторизованный blob-запрос, а не по голому URL.
