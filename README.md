# UI Forge

Бэкенд SaaS-конструктора дизайн-систем UI Forge. Сервис ведёт пользователей, workspace, роли и приглашения, White Label-брендирование, API-ключи, MCP-сервер для агентов, пайплайн генерации OpenSpec и JSON-спеки, библиотеку пресетов и экспорт React/Astro на Tailwind.

## Быстрый старт

Требования: Python 3.12+, uv, Docker.

```bash
cp .env.example .env
make install
make up
```

`make up` поднимает PostgreSQL 16 и API: миграции выполняются при старте контейнера. API доступен на `http://127.0.0.1:8000`, OpenAPI — на `http://127.0.0.1:8000/api/v1/openapi.json`, MCP — на `http://127.0.0.1:8000/mcp`.

Локальный запуск без контейнера API:

```bash
make migrate
make run
```

## Команды

| Команда | Что делает |
| --- | --- |
| `make install` | `uv sync`, ставит зависимости и editable-пакет API |
| `make lint` | `ruff check .` и `ruff format --check .` |
| `make typecheck` | `mypy --strict services` |
| `make test` | `pytest -q` |
| `make check` | lint, типы, тесты |
| `make migrate` | Alembic `upgrade head` по `UIFORGE_DATABASE__URL` |
| `make migrate-sqlite` | миграции на файл SQLite для локальной проверки |
| `make run` | uvicorn на `0.0.0.0:8000` с autoreload |
| `make up` / `make down` | docker compose: PostgreSQL и API |

Проверки из CI:

```bash
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict services
uv run pytest -q
```

Пример CI-конфигурации — [docs/ci.yml.example](docs/ci.yml.example).

## REST и MCP

REST живёт под `/api/v1`, контракт описан в [docs/api.md](docs/api.md) и в OpenAPI (`/api/v1/openapi.json`), по нему фронтенд генерирует типы. Ошибки всегда приходят в конверте `{"error": {"code", "message", "details", "trace_id"}}`.

MCP работает по Streamable HTTP на `/mcp` с ключом агента в заголовке `Authorization: Bearer <ключ>`. Ключ выпускает администратор workspace через `POST /api/v1/api-keys`, им выдаются scope-ы. Полный перечень инструментов — в [MCP.md](MCP.md), протокол и подключение — в [docs/mcp.md](docs/mcp.md).

## Документация

- [ARCHITECTURE.md](ARCHITECTURE.md) — сервисы, потоки данных, модель, окружение, деплой.
- [STRUCTURE.md](STRUCTURE.md) — дерево папок и назначение файлов.
- [MAP.md](MAP.md) — фича → модуль → файлы, ручки и инструменты.
- [MCP.md](MCP.md) — каталог MCP-инструментов.
- [docs/api.md](docs/api.md) — REST-контракт, форматы, коды ошибок.
- [docs/env.md](docs/env.md) — все переменные окружения и валидация настроек.
- [docs/security.md](docs/security.md) — аутентификация, CSRF, RBAC, защита от атак.
- [docs/tenancy.md](docs/tenancy.md) — workspace, роли, приглашения, брендирование.
- [docs/mcp.md](docs/mcp.md) — MCP: транспорт, авторизация, scope-ы, ошибки.
- [docs/deploy.md](docs/deploy.md) — Docker, compose, миграции, CI.
- [docs/pipeline.md](docs/pipeline.md) — генерация, LLM, референсы, пресеты, экспорт и артефакты.
- [docs/export-package.md](docs/export-package.md) — инструкция для кодового агента: как получить экспорт-пакет и собрать по нему страницы.
- [docs/billing.md](docs/billing.md) — тарифы, лимиты, платежи, вебхук Platega и White Label.

## Границы этапа

Модули включаются через `UIFORGE_ENABLED_MODULES`; в `.env.example` перечислены `identity`, `workspaces`, `audit`, `pipeline`, `presets`, `export`, `billing`. Модули `pipeline`, `presets`, `export` работают через порты ядра и пакет `packages/design-system`: загрузка до 50 референсов, анализ, OpenSpec и JSON-спека по LLM, правка спеки JSON Patch с версиями, пресеты, сборка и скачивание экспорт-пакета. Модуль `billing` даёт тарифы Free/Pro/Studio с лимитами на проекты, генерации, пресеты и участников, оплату через Platega и вебхук подтверждения; при включённом модуле он реализует `EntitlementsPort` (`check_limit` и `can_use_white_label`), поэтому лимиты и White Label на тарифе Studio доступны пайплайну и workspace без отдельной настройки.

## Лицензия

Проект распространяется под проприетарной лицензией «Все права защищены» — полный текст в [LICENSE](LICENSE). Любое использование, копирование, изменение, распространение, запуск, обучение моделей на коде и создание производных работ запрещены без предварительного письменного разрешения правообладателя.
