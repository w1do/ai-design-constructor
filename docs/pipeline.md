# Пайплайн дизайн-систем

Пайплайн проходит путь «промт и референсы → OpenSpec → JSON-спека → компоненты React/Astro → экспорт». Модули `pipeline`, `presets` и `export` используют пакет `packages/design-system` как библиотеку.

## Поток генерации

1. `POST /api/v1/projects/{project_id}/generations` принимает `multipart/form-data`: поле `prompt`, повторяемые `files` (PNG, JPEG, WebP) и повторяемые `reference_ids` ранее загруженных референсов проекта. До 50 референсов на запуск, до 10 МБ на файл, тип определяется по magic bytes. Референсы сохраняются в тенантное хранилище, в `storage_key` всегда входит `workspace_id`; путь строится из UUID и `project_id`, имя файла пользователя в путь не попадает.
2. Создаётся `generation_run` в статусе `queued`; запуск пишется в `audit_log` (`generation.started`), лимит проверяется через `EntitlementsPort.check_limit(workspace_id, "generations")`, частота — через `RateLimiter` по workspace (`pipeline.generations_per_minute`).
3. Фоновый `GenerationWorker` (`app/core/background.py`, задача модуля `pipeline`) забирает queued-прогоны и ведёт их по этапам:
   - `analyze_request` — `validate_reference_batch`, `analyze_reference_image`, `aggregate_reference_analyses` из пакета; агрегированный анализ сохраняется в `generation_run.references_analysis`;
   - `build_design_system` — `render_openspec_prompt` (визуал из референса, тип проекта и состав компонентов из промта), вызов LLM через OpenAI-совместимый `/chat/completions`, разбор `parse_openspec_response`; последняя спека проекта передаётся как базовый пресет;
   - `generate_components` — `CodeAgentPort` получает OpenSpec и JSON-спеку и возвращает файлы экспорт-пакета; файлы сохраняются артефактами прогона (`generation_artifact`) в хранилище.
4. Спека сохраняется только после успешной валидации и генерации компонентов: `design_system_spec` получает следующую версию, `openspec` и `content`, а `generation_run.spec_version` ссылается на неё.

Статусы прогона: `queued`, `running`, `succeeded`, `partial`, `failed`. Ошибка LLM, таймаут, `partial_response`, `missing_sections` или ошибка сборки не сохраняют спеку: прогон получает `failed` (или `partial` для неполного/частичного ответа), `error_code` и понятный `error_message`. `POST /api/v1/projects/{project_id}/generations/{run_id}/retry` создаёт новый прогон с тем же промтом и референсами, `attempt + 1`, `parent_run_id`.

## LLM

`LlmClient` (`app/modules/pipeline/llm.py`) ходит на `{UIFORGE_LLM__BASE_URL}/chat/completions` (по умолчанию `https://opencode.ai/zen/go/v1`) через `httpx` с моделью из `Settings.llm.model` и заголовком `x-opencode-session` из `Settings.llm.session_id`. Генерация передаёт `max_tokens` из `Settings.llm.max_output_tokens`, проверка соединения — `256`. `finish_reason=length` даёт `partial_response` без сохранения спеки, пустой `content` — `llm_empty_response`; `reasoning_content` не используется, не логируется и не сохраняется. Ключ хранится только в `SecretStr` и не попадает в ответы и логи. Перед каждым запросом `base_url` проверяется `validate_public_url` и `resolve_public_host` из `core/safe_http.py`; редиректы не выполняются. Ретраи — `tenacity` на 5xx/429/таймаут/сетевые ошибки (`max_attempts`, `backoff_seconds`), таймаут — `timeout_seconds`.

- `POST /api/v1/llm/check` и MCP `llm_check` отправляют минимальный запрос и возвращают модель, `base_url`, таймаут. Без ключа — 503 `llm_not_configured`, при сбое — 502 `llm_unavailable`.
- Ошибки классифицируются: `llm_not_configured`, `llm_unavailable`, `llm_invalid_response`, `llm_empty_response`, `partial_response`, `missing_sections`.

## Пресеты

Встроенные пресеты берутся из `PresetCatalog.load_default()` (9 систем) и доступны только на чтение с идентификатором `builtin:<slug>`. Пользовательские пресеты хранятся в таблице `preset` с `workspace_id`, проходят `validate_spec`, теги — `^[a-z][a-z0-9-]{0,30}$`, до 20 тегов. `GET /api/v1/presets` объединяет оба источника, фильтрует по `search` (имя и теги), `tags` с `match=any|all`, `project_type`, отдаёт курсор. `POST /api/v1/projects/{project_id}/preset` создаёт новую версию спеки проекта из пресета через порт `DesignSystemsPort`.

## Экспорт

`POST /api/v1/projects/{project_id}/exports` берёт последнюю спеку, вызывает `CodeAgentPort` (по умолчанию `DeterministicCodeAgent` на `build_export_package`) и складывает zip в тенантное хранилище. Манифест и поля `incomplete`, `missing_components`, `issues` возвращаются в ответе и лежат в `manifest.json` архива. `GET .../exports/{export_id}/download` отдаёт zip; `Content-Disposition` строится из UUID экспорта, пути в архиве проверяются на `..`, абсолютные пути и обратные слэши. Неполная сборка (нет компонента) сохраняется с `incomplete=true`; ошибка проверки сборки — 422 `build_failed`. Порт `CodeAgentPort` допускает замену на `LlmCodeAgent` (`UIFORGE_PIPELINE__CODE_AGENT=llm`).

## Правка спеки

`PATCH /api/v1/projects/{project_id}/spec` принимает `{"version": N, "patch": [...]}` — операции JSON Patch. Спека валидируется `apply_patch`; некорректное значение или операция дают 422 `validation_failed` с `details.errors` вида `{path, code, message}`, версия не меняется. При расхождении `version` с последней — 409 `conflict` и `details.current_version`. Успешный патч создаёт новую версию (`N + 1`) и пишет `spec.patched` в аудит.

## Порты и границы

- `StoragePort` (`app/core/contracts.py`, реализация `LocalFileStorage` в `app/core/storage.py`) — тенантное файловое хранилище; `save`/`load` проверяют `workspace_id` в ключе и запрещают выход из корня. При удалении проекта (`DELETE /api/v1/projects/{project_id}` и MCP `projects_delete`) удаляются файлы его референсов, артефактов генераций и экспортов; ключи экспортов отдаёт порт `ProjectFilesPort`, который реализует модуль `export`.
- `LlmPort` — клиент LLM; `CodeAgentPort` — генерация компонентов; `DesignSystemsPort` — чтение последней спеки и версионирование для соседних модулей.
- `EntitlementsPort.check_limit(workspace_id, resource)` — лимиты тарифов (`projects`, `generations`, `presets`); заглушка `FreeEntitlements` ничего не ограничивает, реальные лимиты подключает модуль `billing`.
- Модули не импортируют друг друга: `presets` и `export` работают через порты ядра.

## Данные и миграции

Миграция `0002_pipeline`: таблицы `generation_artifact`, `export_package`, поля `design_system_spec.openspec`, `generation_run.{stage,reference_ids,references_count,references_analysis,spec_version,attempt,parent_run_id,created_by_user_id,started_at}`. Все тенантные репозитории фильтруют по `workspace_id`; фоновый забор очереди — отдельный системный запрос по `status='queued'`, обработка идёт через тенантные репозитории.

## Проверки

`services/api/tests/test_pipeline.py` — LLM-проверка, успешный сквозной сценарий, патч и конфликт версий, 5xx/таймаут/неполный ответ, повтор, 50 и 51 референс, конфликт референса и промта, лимиты, rate limit, изоляция workspace и роли. `test_presets.py` — встроенные и пользовательские пресеты, поиск, теги, применение. `test_export.py` — zip, манифест, неполная сборка, ошибка сборки, path traversal. `test_pipeline_mcp.py` — MCP-инструменты, scope-ы, идемпотентность, аудит агента. LLM в тестах подменяется `httpx.MockTransport`.
