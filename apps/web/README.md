# UI Forge — веб-интерфейс студии AI-дизайна

Фронтенд SaaS «UI Forge»: промт и референсы превращаются в дизайн-систему, живое превью, визуальный редактор токенов и экспорт для React, Astro и Tailwind CSS. Интерфейс повторяет референс тёмной студии и работает без бэкенда на встроенных моках.

## Стек

Next.js 16 (App Router), React 19, TypeScript strict, Tailwind CSS 4, компоненты в подходе shadcn/ui на Radix UI, TanStack Query 5, zustand 5, zod 4, lucide-react. Тесты: Vitest + Testing Library, Playwright. Пакетный менеджер: pnpm с зафиксированным `pnpm-lock.yaml`.

## Быстрый старт

```bash
corepack enable
pnpm install --frozen-lockfile
cp .env.example .env.local
pnpm dev
```

Откройте <http://localhost:3000>. В dev-режиме API-моки включены по умолчанию (`NEXT_PUBLIC_API_MOCKING=true`), поэтому бэкенд не нужен. Демо-сборка (`pnpm build`) также использует моки: в `apps/web/.env.production` стоит `NEXT_PUBLIC_API_MOCKING=true`. Для работы с реальным FastAPI задайте `NEXT_PUBLIC_API_MOCKING=false` и адрес `NEXT_PUBLIC_API_URL`.

## Переменные окружения

| Переменная                | По умолчанию                       | Назначение                                                                |
| ------------------------- | ---------------------------------- | ------------------------------------------------------------------------- |
| `NEXT_PUBLIC_API_URL`     | `http://localhost:8000/api/v1`     | Базовый URL API `services/api`. Встраивается в клиентскую сборку.         |
| `NEXT_PUBLIC_APP_URL`     | `http://localhost:3000`            | Публичный адрес приложения для `metadataBase`.                            |
| `NEXT_PUBLIC_API_MOCKING` | `true` в dev, `true` в демо-сборке | Включает встроенный мок-адаптер. `false` — запросы уходят в реальный API. |

Переменные проверяются zod при старте (`src/shared/config/env.ts`). В `NEXT_PUBLIC_*` нет секретов: ключ LLM хранится на сервере, токены доступа выставляет бэкенд в httpOnly-cookie.

## Команды

| Команда                             | Что делает                                                                                                      |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `pnpm dev`                          | Dev-сервер Next.js с моками по умолчанию.                                                                       |
| `pnpm build`                        | Production-сборка (standalone).                                                                                 |
| `pnpm start`                        | Запуск собранного приложения.                                                                                   |
| `pnpm lint`                         | ESLint: Next + strict TypeScript, `no-console`, запрет `any`.                                                   |
| `pnpm typecheck`                    | `tsc --noEmit`.                                                                                                 |
| `pnpm test`                         | Vitest: валидация референсов, токенов и контраста, undo/redo, фильтр пресетов, workspace, оплата.               |
| `pnpm test:e2e`                     | Playwright: smoke главной на 360/1440, маршруты, сценарии студии. Требует `pnpm build`.                         |
| `pnpm format` / `pnpm format:write` | Проверка и запись форматирования Prettier.                                                                      |
| `pnpm gen:api`                      | Генерация типов из OpenAPI через `openapi-typescript` по URL из `NEXT_PUBLIC_API_URL`. Не требуется для сборки. |

E2E запускает `next start` на порту 3100 и использует Chromium. Перед первым запуском браузера: `pnpm exec playwright install chromium`.

## Lighthouse

Замер production-сборки (Lighthouse 13.9.0, мобильная эмуляция, локальный сервер, моки):

| Страница | Performance | Accessibility | Best Practices | SEO |
+| --- | --- | --- | --- | --- |
| `/login` | 100 | 100 | 96 | 100 |
| `/pricing` | 99 | 100 | 96 | 100 |

Best Practices 96 — предупреждение Chrome DevTools о CSP: Next.js требует `'unsafe-inline'` для встроенного bootstrap-скрипта. Публичные страницы вынесены из тяжёлой оболочки приложения: `/login` и `/register` используют только тему и форму, `/pricing` — лёгкий публичный заголовок и Query-провайдер без рейла, командной палитры и диалогов студии.

## Структура

```text
src/
  app/                 маршруты App Router, layout, провайдеры, globals.css
  features/            продуктовые фичи: studio, prompt-composer, preview, spec-editor,
                       preset-gallery, export-panel, workspace, pricing, auth и другие
  shared/              ui, api, spec, lib, config, store — переиспользуемая основа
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

Сборка многостадийная, использует `output: "standalone"` и запускается от непривилегированного пользователя. По умолчанию в образ собираются моки. Для реального API:

```bash
docker build --build-arg NEXT_PUBLIC_API_MOCKING=false \
  --build-arg NEXT_PUBLIC_API_URL=https://api.example.ru/api/v1 -t ui-forge-web .
```

## Безопасность

- Превью UI Kit рендерится в `iframe` с `srcDoc` и `sandbox="allow-same-origin"` без `allow-scripts`. Пользовательский HTML не вставляется через `dangerouslySetInnerHTML`.
- CSS превью собирается только из токенов, прошедших zod-валидацию: HEX-цвета, шрифты, тени и кривые анимации проверяются whitelist-регулярками.
- CSP, `frame-ancestors 'none'`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` и `X-Frame-Options` заданы в `next.config.ts`.
- API-клиент шлёт `credentials: "include"`, CSRF-заголовок из cookie `csrf_token`, `X-Workspace-Id` и разбирает единый формат ошибки `{"error":{"code","message","details","trace_id"}}`.
- Логотип и иконки-бренды показываются через `<img>`, токены доступа не хранятся в localStorage.

## API

Контракт REST описан вручную в `src/shared/api/types.ts` и `src/shared/api/endpoints.ts`. Когда бэкенд опубликует OpenAPI, выполните `pnpm gen:api` и замените ручные типы сгенерированными из `src/shared/api/generated.ts`; моки при этом отключаются одной переменной окружения.
