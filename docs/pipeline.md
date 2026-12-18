# Пайплайн дизайн-систем

Пайплайн проходит путь «промт и референсы → OpenSpec → JSON-спека → компоненты React/Astro → экспорт». Модули `pipeline`, `presets` и `export` используют пакет `packages/design-system` как библиотеку.

## Поток генерации

1. `POST /api/v1/projects/{project_id}/generations` принимает `multipart/form-data`: поле `prompt`, повторяемые `files` (PNG, JPEG, WebP) и повторяемые `reference_ids` ранее загруженных референсов проекта. До 50 референсов на запуск, до 10 МБ на файл, тип определяется по magic bytes. Референсы сохраняются в тенантное хранилище, в `storage_key` всегда входит `workspace_id`; путь строится из UUID и `project_id`, имя файла пользователя в путь не попадает.
2. Создаётся `generation_run` в статусе `queued`; запуск пишется в `audit_log` (`generation.started`), лимит проверяется через `EntitlementsPort.check_limit(workspace_id, "generations")`, частота — через `RateLimiter` по workspace (`pipeline.generations_per_minute`).
3. Фоновый `GenerationWorker` (`app/core/background.py`, задача модуля `pipeline`) забирает queued-прогоны и ведёт их по этапам:
   - `analyze_request` — `validate_reference_batch`, `analyze_reference_image`, `aggregate_reference_analyses` из пакета; агрегированный анализ сохраняется в `generation_run.references_analysis`;
   - `build_design_system` — `render_openspec_prompt` (визуал из референса, тип проекта и состав компонентов из промта), потоковый вызов LLM через OpenAI-совместимый `/chat/completions` (`stream=true`, SSE), разбор `parse_openspec_response`; последняя спека проекта передаётся как базовый пресет. Если ответ LLM не разбирается или не проходит валидацию, выполняется до 2 повторов с исходными сообщениями, предыдущим ответом и списком ошибок валидации; после исчерпания попыток сырые ошибки (`path`, `code`, `message`) сохраняются в `generation_run.error_message`;
   - `fetch_assets` — `fetch_assets_for_components` запрашивает по компонентам спеки иконки, иллюстрации, фоны и градиенты через MCP media assets (`Settings.media_assets`; при выключенном или недоступном MCP — фолбэк на встроенные SVG-иконки и CSS-градиенты) и подставляет результат в `spec.components[*].assets` и пустые `visual.icon`/`visual.background`; отчёт о запросах и деградациях сохраняется в `generation_run.assets_report`;
   - `checklist` — `run_checklist` проверяет каждый компонент (иконка, фон или градиент, тень, минимум два варианта, состояния hover/active/focus/disabled, анимация). При дефектах выполняется до `Settings.pipeline.checklist_max_iterations` (по умолчанию 2) повторных генераций спеки через LLM с `defect_prompt_block` в промте; выбирается лучший вариант по скорингу, компоненты, не прошедшие проверку после лимита, помечаются `needs_manual_work`. Ошибка или неполный ответ на повторной генерации не роняют прогон; отчёт со скорингом, дефектами и пометками сохраняется в `generation_run.checklist_report`;
   - `generate_components` — `CodeAgentPort` получает OpenSpec и JSON-спеку и возвращает файлы экспорт-пакета; файлы сохраняются артефактами прогона (`generation_artifact`) в хранилище.
4. Спека сохраняется только после успешной валидации и генерации компонентов: `design_system_spec` получает следующую версию, `openspec` и `content`, а `generation_run.spec_version` ссылается на неё.

Статусы прогона: `queued`, `running`, `succeeded`, `partial`, `failed`. Ошибка LLM, таймаут, `partial_response`, `missing_sections` или ошибка сборки не сохраняют спеку: прогон получает `failed` (или `partial` для неполного/частичного ответа), `error_code` и `error_message` с кодом причины: `llm_timeout`, `llm_http_error` (со статусом HTTP), `llm_connection_error`, `llm_empty_response`, `llm_invalid_response`, `partial_response`, `missing_sections` или ошибка валидации. `POST /api/v1/projects/{project_id}/generations/{run_id}/retry` создаёт новый прогон с тем же промтом и референсами, `attempt + 1`, `parent_run_id`.

## Правила премиального визуала и few-shot

Системный промт `render_openspec_prompt` включает шаблон `templates/openspec/premium_rules.md.j2`: обязательные правила иконок, фоновых слоёв и градиентов, блюров (не больше 2 слоёв на экран), многослойных теней и свечений `#713CFF`/`#A855F7`, анимированных ховеров и conic/gradient border sweep, попапов с закрытием по Escape и клику вне, 3D-кнопок, вариативной типографики и reduced-motion (`motion-reduce:`, только transform/opacity). Визуальный язык по умолчанию — фон `#0B0D17`, поверхности `#121525`/`#171B2D`, акценты `#713CFF`/`#A855F7`, радиусы 10–16px, Inter; при расхождении визуал берётся из референса, тип проекта и состав компонентов — из промта, расхождение фиксируется в `conflicts` (`reference_wins` для визуала, `prompt_wins` для `project_type`, `components`, `page_composition`). Правила композиции ограничивают перегруженность: в плотных категориях Tables, Inputs, Forms — не больше одного «вау»-приёма, без блюров, 3D-press, conic sweep и градиентного текста.

Шаблон подключает few-shot эталоны `templates/openspec/fewshot/*.md.j2` для всех 12 категорий (Buttons, Inputs, Forms, Cards, Badges, Navigation, Modals, Dropdowns, Tabs, Tables, Tooltips, Avatars). Каждый эталон — валидный JSON-фрагмент компонента с полями `assets` (`id`, `url`, `source`, `type`, `alt`), `visual` (`icon`, `background`, `shadow`, `blur`, `animation`, `typography_accent`), минимум двумя вариантами, состояниями hover/active/focus/disabled и пометкой уместных и неуместных приёмов. Тесты `packages/design-system/tests/test_openspec.py` проверяют разделы правил, приоритет референса, наличие всех 12 категорий и валидность few-shot JSON.

## LLM

`LlmClient` (`app/modules/pipeline/llm.py`) ходит на `{UIFORGE_LLM__BASE_URL}/chat/completions` (по умолчанию `https://opencode.ai/zen/go/v1`) через `httpx` с моделью из `Settings.llm.model` и заголовком `x-opencode-session` из `Settings.llm.session_id`. Генерация передаёт `max_tokens` из `Settings.llm.max_output_tokens` (40000, чтобы reasoning и полный JSON-спека помещались в один ответ) и `reasoning_effort` из `Settings.llm.reasoning_effort` (`low` снижает расход reasoning-токенов), проверка соединения — `256`. Запросы идут с `stream=true`: клиент накапливает `delta.content` из SSE-чанков до `[DONE]`, `reasoning_content` игнорируется и не логируется; ответ без SSE-заголовка разбирается как обычный JSON. `finish_reason=length` даёт `partial_response` с накопленным текстом для цикла исправления, пустой `content` — `llm_empty_response`. Ключ хранится только в `SecretStr` и не попадает в ответы и логи. Перед каждым запросом `base_url` проверяется `validate_public_url` и `resolve_public_host` из `core/safe_http.py`; редиректы не выполняются.

Таймауты httpx раздельные: connect/write/pool — 10 с, read — ожидание очередного chunk; общий дедлайн запроса равен `Settings.llm.timeout_seconds` (по умолчанию 600 с). Ретраи (`max_attempts`, `backoff_seconds`) выполняются только для HTTP 5xx/429 и сетевых ошибок `httpx.TransportError`; таймаут и ответы 4xx не повторяются. Причина отказа логируется в structlog (`error_type`, `status_code`, `duration_ms`, `attempt`, без тела запроса и секретов).

- `POST /api/v1/llm/check` и MCP `llm_check` отправляют минимальный запрос и возвращают модель, `base_url`, таймаут. Без ключа — 503 `llm_not_configured`, при сбое — 502 `llm_unavailable`.
- Ошибки клиента классифицируются: `llm_not_configured`, `llm_timeout`, `llm_http_error`, `llm_connection_error`, `llm_invalid_response`, `llm_empty_response`, `partial_response`; разбор ответа добавляет `missing_sections` и ошибки валидации.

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

Миграция `0002_pipeline`: таблицы `generation_artifact`, `export_package`, поля `design_system_spec.openspec`, `generation_run.{stage,reference_ids,references_count,references_analysis,assets_report,checklist_report,spec_version,attempt,parent_run_id,created_by_user_id,started_at}`. Миграция `0004_pipeline_reports` добавляет nullable-поля `generation_run.{assets_report,checklist_report}`: старые прогоны читаются с `null`, новые получают JSON-отчёты ассетов и авточек-листа. Все тенантные репозитории фильтруют по `workspace_id`; фоновый забор очереди — отдельный системный запрос по `status='queued'`, обработка идёт через тенантные репозитории.

## Проверки

`services/api/tests/test_pipeline.py` — LLM-проверка, потоковая сборка SSE, ретраи 5xx/сетевых ошибок, отсутствие ретрая для 4xx и таймаута, различимые коды ошибок, цикл исправления спеки и сырые ошибки, успешный сквозной сценарий, патч и конфликт версий, неполный ответ, повтор, 50 и 51 референс, конфликт референса и промта, лимиты, rate limit, изоляция workspace и роли. `test_presets.py` — встроенные и пользовательские пресеты, поиск, теги, применение. `test_export.py` — zip, манифест, неполная сборка, ошибка сборки, path traversal. `test_pipeline_mcp.py` — MCP-инструменты, scope-ы, идемпотентность, аудит агента. `test_pipeline_premium.py` — полный прогон с ассетами, фолбэк и деградация при недоступном MCP, повторная генерация по дефект-листу, лимит итераций с `needs_manual_work`, порядок этапов `fetch_assets` до `generate_components`. LLM в тестах подменяется `httpx.MockTransport`, MCP media assets — портом `AssetsSearchClient`.
