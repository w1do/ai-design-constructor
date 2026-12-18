# Окружение

Все настройки читает `Settings` (`services/api/app/core/settings.py`) из переменных с префиксом `UIFORGE_`, вложенные поля — через `__`. Неизвестные поля и лишние аргументы запрещены (`extra="forbid"`), значения проверяются при старте. `os.getenv` в коде нет. Секреты объявлены `SecretStr`, в `repr` и `safe_dump()` маскируются (`**********`), в логи не попадают.

Пример — в `.env.example`. Файл `.env` в git не хранится.

## Основные

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_ENVIRONMENT` | `development` | `development`, `test`, `production`; в production запрещены dev-секрет и `cookie_secure=false` |
| `UIFORGE_ENABLED_MODULES` | `["identity","workspaces","audit","pipeline","presets","export","billing"]` | JSON-список включаемых модулей |

## База данных

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_DATABASE__URL` | `postgresql+asyncpg://uiforge:uiforge@localhost:5432/uiforge` | только `postgresql+asyncpg://` или `sqlite+aiosqlite://` |
| `UIFORGE_DATABASE__ECHO` | `false` | логи SQL |
| `UIFORGE_DATABASE__POOL_SIZE` | `5` | размер пула PostgreSQL |
| `UIFORGE_DATABASE__MAX_OVERFLOW` | `10` | переполнение пула |
| `UIFORGE_DATABASE__POOL_TIMEOUT_SECONDS` | `30` | ожидание соединения |
| `UIFORGE_DATABASE__POOL_RECYCLE_SECONDS` | `1800` | пересоздание соединения |

В `docker-compose.yml` API ходит на `postgres:5432`; для запуска с хоста PostgreSQL проброшен на `127.0.0.1:55440` (переопределяется `UIFORGE_POSTGRES_PORT`), API — на `127.0.0.1:8000` (`UIFORGE_API_PORT`).

## API

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_API__TITLE` | `UI Forge API` | заголовок OpenAPI |
| `UIFORGE_API__VERSION` | `0.1.0` | версия OpenAPI |
| `UIFORGE_API__PREFIX` | `/api/v1` | префикс REST |
| `UIFORGE_API__MCP_PATH` | `/mcp` | путь Streamable HTTP |
| `UIFORGE_API__DOCS_ENABLED` | `true` | Swagger UI на `<prefix>/docs`; OpenAPI доступен всегда |
| `UIFORGE_API__MAX_BODY_BYTES` | `2097152` | лимит тела запроса, не меньше 4096 |
| `UIFORGE_API__MULTIPART_MAX_BODY_BYTES` | `67108864` | лимит multipart-запроса загрузки референсов |
| `UIFORGE_BILLING__WEBHOOK_ATTEMPTS_PER_MINUTE` | `120` | лимит вебхуков Platega на IP в минуту |

## Безопасность

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_SECURITY__SECRET_KEY` | dev-заглушка (запрещена в production) | подпись access JWT, не короче 32 символов |
| `UIFORGE_SECURITY__JWT_ISSUER` | `uiforge` | `iss` access-токена |
| `UIFORGE_SECURITY__JWT_AUDIENCE` | `uiforge-api` | `aud` access-токена |
| `UIFORGE_SECURITY__ACCESS_TOKEN_TTL_SECONDS` | `900` | срок access JWT, 60–86400 |
| `UIFORGE_SECURITY__REFRESH_TOKEN_TTL_SECONDS` | `2592000` | срок refresh-сессии, 300–31536000 |
| `UIFORGE_SECURITY__COOKIE_SECURE` | `true` | флаг Secure у cookie |
| `UIFORGE_SECURITY__COOKIE_SAMESITE` | `lax` | `lax`, `strict`, `none`; `none` требует Secure |
| `UIFORGE_SECURITY__COOKIE_DOMAIN` | не задан | домен cookie |
| `UIFORGE_SECURITY__SESSION_COOKIE_NAME` | `uiforge_refresh` | имя refresh-cookie |
| `UIFORGE_SECURITY__CSRF_COOKIE_NAME` | `uiforge_csrf` | имя CSRF-cookie |
| `UIFORGE_SECURITY__CSRF_HEADER_NAME` | `X-CSRF-Token` | заголовок CSRF |
| `UIFORGE_SECURITY__INVITATION_TTL_HOURS` | `168` | срок приглашения, 1–720 |
| `UIFORGE_SECURITY__CORS_ORIGINS` | `["http://localhost:3000"]` | JSON-список origin; `*` и `null` запрещены |
| `UIFORGE_SECURITY__HSTS_ENABLED` | `true` | заголовок Strict-Transport-Security |
| `UIFORGE_SECURITY__RATE_LIMIT__ENABLED` | `true` | включить лимиты |
| `UIFORGE_SECURITY__RATE_LIMIT__API_PER_MINUTE` | `600` | лимит запросов к `/api/v1/*` на IP |
| `UIFORGE_SECURITY__RATE_LIMIT__AUTH_ATTEMPTS_PER_MINUTE` | `10` | лимит попыток register/login/refresh на IP |
| `UIFORGE_SECURITY__RATE_LIMIT__WINDOW_SECONDS` | `60` | окно лимитов |

### Фронтенд на другом origin

Next dev на `http://localhost:3000` и API на `http://localhost:8000` — разные origin, поэтому браузер шлёт preflight и требует CORS с credentials. Адреса фронтенда перечисляются только в `UIFORGE_SECURITY__CORS_ORIGINS` (JSON-список точных origin, `*` и `null` запрещены валидатором). `CORSMiddleware` отвечает `Access-Control-Allow-Origin` выбранным origin и `Access-Control-Allow-Credentials: true`, разрешает методы `GET`, `POST`, `PATCH`, `PUT`, `DELETE`, `OPTIONS`, заголовки `Authorization`, `Content-Type`, `X-CSRF-Token`, `X-Workspace-Id`, `Idempotency-Key` и отдаёт `X-Trace-Id`. Preflight на эти заголовки проходит с 200; чужой origin заголовков CORS не получает.

Фронтенд делает запросы с `credentials: "include"`, на `/auth/refresh` и `/auth/logout` дополнительно передаёт заголовок `X-CSRF-Token` со значением cookie `uiforge_csrf`; без него — 403 `csrf_failed` даже с валидной refresh-cookie. Флаги cookie задаются в `UIFORGE_SECURITY`: `COOKIE_SECURE`, `COOKIE_SAMESITE` (`lax`, `strict`, `none`), `COOKIE_DOMAIN`. Для локальной пары `localhost:3000` → `localhost:8000` порты не меняют сайт, поэтому подходит `lax`; `none` требует `secure=true` и HTTPS. Для фронтенда на другом сайте нужны `COOKIE_SAMESITE=none` и `COOKIE_SECURE=true`, иначе браузер не отправит cookie на API.

```dotenv
UIFORGE_SECURITY__CORS_ORIGINS=["http://localhost:3000"]
UIFORGE_SECURITY__COOKIE_SECURE=false
UIFORGE_SECURITY__COOKIE_SAMESITE=lax
```

Тест сценария — `test_frontend_origin_preflight_csrf_and_cookie_flags`.

## Сервисы

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_SERVICES__FRONTEND_URL` | `http://localhost:3000` | база ссылок приглашений |
| `UIFORGE_SERVICES__BACKGROUND_JOBS_ENABLED` | `true` | запускать фоновые задачи модулей в lifespan |

## LLM

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_LLM__BASE_URL` | `https://opencode.ai/zen/go/v1` | OpenAI-совместимый endpoint OpenCode Go |
| `UIFORGE_LLM__API_KEY` | не задан | ключ LLM, `SecretStr` |
| `UIFORGE_LLM__MODEL` | `deepseek-v4.1-flash` | модель по умолчанию |
| `UIFORGE_LLM__SESSION_ID` | `uiforge-<uuid4>` | значение заголовка `x-opencode-session`; по умолчанию одно на процесс |
| `UIFORGE_LLM__MAX_OUTPUT_TOKENS` | `40000` | `max_tokens` генерации спеки и компонентов, не меньше 256 |
| `UIFORGE_LLM__REASONING_EFFORT` | `low` | `reasoning_effort` для reasoning-модели OpenCode Go: `low`, `medium`, `high` или пусто |
| `UIFORGE_LLM__TRUSTED_HOSTS` | `[]` | JSON-список хостов, для которых пропускается проверка публичности IP (например, `["opencode.ai"]` при fake-IP локального прокси); схемы http/https, запрет учётных данных и loopback/link-local/metadata проверяются всё равно |
| `UIFORGE_LLM__TIMEOUT_SECONDS` | `600` | общий дедлайн запроса к LLM, 1–600; connect/write/pool — 10 с, read — ожидание очередного chunk |
| `UIFORGE_LLM__MAX_ATTEMPTS` | `3` | попыток запроса к LLM, 1–10 |
| `UIFORGE_LLM__BACKOFF_SECONDS` | `1` | базовая пауза между повторами, 0–30 |

Ключ хранится только в `SecretStr`, не логируется и не возвращается API. Проверка соединения — `POST /api/v1/llm/check` и MCP `llm_check` с `max_tokens=256`; генерация использует `max_output_tokens` (40000, чтобы reasoning и полный JSON-спека помещались в один ответ) и `reasoning_effort` (по умолчанию `low`). Запросы идут с `stream=true`: контент собирается из SSE-чанков, `reasoning_content` игнорируется и не логируется. Ответ с `finish_reason=length` считается `partial_response` (накопленный текст передаётся в цикл исправления), пустой `content` — ошибкой `llm_empty_response`. Вызовы идут через `safe_http`-проверку `base_url`; ретраи — только для HTTP 5xx/429 и сетевых ошибок (`max_attempts`, `backoff_seconds`), таймаут не повторяется и даёт `llm_timeout`, ошибки 4xx — `llm_http_error` без ретрая, сетевые после попыток — `llm_connection_error`. Причина отказа пишется в structlog с типом исключения, HTTP-статусом и длительностью, без тела запроса и секретов. `UIFORGE_LLM__TRUSTED_HOSTS` снимает только проверку публичности IP для точно совпадающего хоста `base_url`; редиректы на другие хосты проверяются как обычно.

## MCP media assets

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_MEDIA_ASSETS__MCP_URL` | пусто | Streamable HTTP адрес MCP-сервера media assets (`http://` или `https://`); пусто — MCP выключен, генерация использует фолбэки |
| `UIFORGE_MEDIA_ASSETS__MCP_TOKEN` | не задан | Bearer-токен MCP-сервера, `SecretStr`; в логах и `safe_dump()` маскируется |
| `UIFORGE_MEDIA_ASSETS__TIMEOUT_S` | `5` | таймаут одного запроса к MCP и проверки URL ассета, 0.5–60 |
| `UIFORGE_MEDIA_ASSETS__ENABLED` | `true` | разрешить запросы к MCP; недоступность и ошибки не блокируют генерацию |
| `UIFORGE_MEDIA_ASSETS__MAX_REQUESTS_PER_KIT` | `24` | квота фактических запросов `assets_search` на один UI-кит; попадания в кэш не считаются |
| `UIFORGE_MEDIA_ASSETS__TRUSTED_HOSTS` | `[]` | JSON-список хостов ассетов, для которых пропускается проверка публичности IP (loopback, link-local и metadata запрещены всегда); например `["n8n.w1do.ru"]`, если домен резолвится в fake-IP локального прокси |

Клиент `services/api/app/modules/pipeline/assets/client.py` ходит в инструмент `assets_search` по Streamable HTTP (`mcp` SDK), ведёт сессию с `mcp-session-id` из `initialize` (при ошибке `Session not found` один раз переинициализирует сессию), понимает ответ SSE с JSON-текстом в виде массива групп `[{count, results}]` и прежние формы, кэширует подборки в памяти по ключу `(query, kind)` и считает квоту на кит. URL каждого ассета перед использованием проверяется через `safe_http` (`validate_public_url`, fetch с таймаутом), формат — по `Content-Type` или расширению (`svg`, `png`, `webp`, `jpeg`, `avif`, `gif`). Недоступность MCP, пустая выдача, ошибка URL или формата дают фолбэк на CSS-градиент из токенов `#713CFF`/`#A855F7` или встроенную SVG-иконку и запись в `AssetsReport.degraded`.

## Хранилище

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_STORAGE__ROOT` | `var/storage` | корень файлового хранилища `StoragePort`; внутри пути `workspaces/<workspace_id>/...` |

## Пайплайн

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_PIPELINE__MAX_REFERENCES` | `50` | максимум референсов в проекте и на генерацию, 1–50 |
| `UIFORGE_PIPELINE__MAX_REFERENCE_BYTES` | `10485760` | максимум байт на референс |
| `UIFORGE_PIPELINE__MAX_PROMPT_CHARS` | `4000` | максимум символов промта |
| `UIFORGE_PIPELINE__GENERATIONS_PER_MINUTE` | `20` | лимит запусков генерации на workspace в минуту |
| `UIFORGE_PIPELINE__WORKER_INTERVAL_SECONDS` | `1` | интервал фонового воркера генераций |
| `UIFORGE_PIPELINE__WORKER_BATCH_SIZE` | `2` | сколько queued-прогонов забирать за тик |
| `UIFORGE_PIPELINE__CODE_AGENT` | `deterministic` | `deterministic` — шаблоны `build_export_package`, `llm` — `LlmCodeAgent` |

## Platega

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `UIFORGE_PLATEGA__MERCHANT_ID` | не задан | идентификатор продавца |
| `UIFORGE_PLATEGA__SECRET` | не задан | секрет API, `SecretStr` |
| `UIFORGE_PLATEGA__BASE_URL` | `https://api.platega.io` | адрес API |
| `UIFORGE_PLATEGA__WEBHOOK_SECRET` | не задан | секрет проверки вебхуков, `SecretStr` |
| `UIFORGE_PLATEGA__RETURN_URL` | не задан | адрес возврата после оплаты; без него `<FRONTEND_URL>/billing/success` |
| `UIFORGE_PLATEGA__FAILED_URL` | не задан | адрес после неуспешной оплаты; без него `<FRONTEND_URL>/billing/failed` |
| `UIFORGE_PLATEGA__ALLOWED_RETURN_HOSTS` | `[]` | дополнительные хосты для `return_url`/`failed_url` (без схемы и порта) |
| `UIFORGE_PLATEGA__TIMEOUT_SECONDS` | `10` | таймаут запросов к Platega, 1–60 |

Если задан `MERCHANT_ID`, обязательны и `SECRET`, и `WEBHOOK_SECRET`; пустые строки из `.env` трактуются как «не задано». `RETURN_URL`/`FAILED_URL` — только http(s) без учётных данных; разрешённые хосты возврата — хост `FRONTEND_URL`, хосты настроенных адресов возврата и `ALLOWED_RETURN_HOSTS`. Без настроек Platega в production модуль `billing` не стартует; в development/test используется `MockPaymentProvider`. Интеграция и допущения по API — в [billing.md](billing.md).

## Подстановка без `.env`

```bash
UIFORGE_SECURITY__SECRET_KEY="$(openssl rand -hex 32)" \
UIFORGE_DATABASE__URL=postgresql+asyncpg://uiforge:uiforge@127.0.0.1:55440/uiforge \
uv run alembic -c services/api/alembic.ini upgrade head
```
