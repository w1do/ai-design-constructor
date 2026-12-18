# Деплой и окружение

## Docker

`services/api/Dockerfile` — multi-stage: стадия builder на `ghcr.io/astral-sh/uv` ставит зависимости `uv sync --frozen --no-dev --package uiforge-api`, runtime — `python:3.12-slim`, непривилегированный пользователь `app`, `WORKDIR /srv/services/api`, запуск `uvicorn app.main:app --host 0.0.0.0 --port 8000`. Конфигурация только из переменных окружения, файлов с секретами в образе нет.

Сборка из корня монорепы (контекст должен включать `uv.lock`, `services/api`, `packages`):

```bash
docker build -f services/api/Dockerfile -t uiforge-api .
```

## Compose для разработки

`docker-compose.yml`:

- `postgres` — `postgres:16-alpine`, БД `uiforge`, пользователь `uiforge`, том `postgres_data`, healthcheck `pg_isready`, порт `127.0.0.1:55440:5432` для доступа с хоста (`UIFORGE_POSTGRES_PORT`).
- `api` — сборка из корня, зависит от здорового `postgres`, порт наружу только `127.0.0.1:8000:8000` (`UIFORGE_API_PORT`) и `expose: 8000`, healthcheck на `/health`. Команда: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000`.

```bash
docker compose up -d --build
docker compose logs -f api
docker compose down
```

В production PostgreSQL — отдельный управляемый сервис; API слушает внутреннюю сеть, наружу выходит через reverse proxy (TLS), `UIFORGE_ENVIRONMENT=production`, собственный `SECRET_KEY`, `COOKIE_SECURE=true`, `CORS_ORIGINS` только доверенные origin. Проверка живости — `/health`, готовности (с БД) — `/ready`.

## Миграции

Alembic: `services/api/alembic.ini` (`script_location` и `prepend_sys_path` относительно файла), async `migrations/env.py` берёт URL из `Settings` (`UIFORGE_DATABASE__URL`), `compare_type=True`. Начальная ревизия — `migrations/versions/0001_initial.py`.

```bash
cd services/api && uv run alembic upgrade head
UIFORGE_DATABASE__URL=sqlite+aiosqlite:///./uiforge.db uv run alembic -c services/api/alembic.ini upgrade head
uv run alembic -c services/api/alembic.ini check
```

Миграция проверена на SQLite и PostgreSQL 16: `alembic check` не находит расхождений с моделями. В production миграции выполняются отдельным шагом до старта нового контейнера или командой контейнера; при откате используется `alembic downgrade`.

## CI

Пример CI-конфигурации — [docs/ci.yml.example](ci.yml.example), job `api`, timeout 10 минут, PostgreSQL 16 как service:

1. `uv sync --frozen`;
2. `uv run ruff check .`;
3. `uv run ruff format --check .`;
4. `uv run mypy --strict services`;
5. `uv run pytest -q`;
6. `alembic upgrade head` на SQLite;
7. `alembic upgrade head` на Postgres из сервисного контейнера.

## Локальные проверки

```bash
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict services
uv run pytest -q
```

Тесты поднимают приложение в памяти на SQLite (`sqlite+aiosqlite:///:memory:`), MCP проходят через реальный Streamable HTTP-обработчик и `tools/call`. Внешние сети тесты не требуют.

## Переменные production

Минимально: `UIFORGE_ENVIRONMENT=production`, `UIFORGE_SECURITY__SECRET_KEY`, `UIFORGE_DATABASE__URL`, `UIFORGE_SECURITY__CORS_ORIGINS`, `UIFORGE_SERVICES__FRONTEND_URL`, `UIFORGE_SECURITY__COOKIE_SECURE=true`. Полный перечень — [docs/env.md](docs/env.md).
