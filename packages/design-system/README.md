# uiforge-design-system

Независимый Python-пакет для пайплайна дизайн-систем UI Forge: JSON-спека как источник правды, валидация, OpenSpec-слой, анализ референсов, библиотека пресетов и генерация экспорт-пакета для React и Astro на Tailwind.

Пакет не содержит FastAPI, БД и сетевых вызовов. Бэкенд и MCP подключают его как библиотеку.

## Состав

- `models.py` — Pydantic v2-модели `DesignSystemSpec` и вложенных структур, `extra="forbid"`.
- `colors.py` — разбор `#RGB`, `#RRGGBB` и `oklch()`, расчёт контраста WCAG.
- `validation.py` — `validate_spec`, `apply_patch` для визуального редактора, структурированные ошибки.
- `references.py` — анализ изображений-референсов (PNG/JPEG/WebP), пакетная валидация и агрегация.
- `openspec.py` — промпт для LLM, разбор OpenSpec, извлечение JSON-спеки, политика приоритета и слияние.
- `presets.py` — `PresetCatalog` и девять встроенных пресетов.
- `export/` — генерация экспорт-пакета, проверка полноты, запись на диск и zip.
- `schema_export.py` — JSON Schema draft 2020-12 и CLI `uiforge-schema`.
- `templates/` — Jinja2-шаблоны OpenSpec-промпта, компонентов, демо-страниц и README экспорт-пакета.

## Проверки

В монорепозитории пакет входит в uv workspace, версии зависимостей фиксирует корневой `uv.lock`.

```bash
cd packages/design-system
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy --strict src && uv run pytest -q
```

Обновление JSON Schema:

```bash
cd packages/design-system
uv run uiforge-schema
```

Файл `schema/design-system.schema.json` сравнивается с генератором в тесте, поэтому при изменении моделей его нужно перегенерировать. Тест на актуальность — `tests/test_schema.py`.

## Быстрый старт

```python
from pathlib import Path

from uiforge_design_system import (
    PresetCatalog,
    archive_export_package,
    build_export_package,
    validate_spec,
    write_export_package,
)

catalog = PresetCatalog.load_default()
spec = catalog.find_by_name("SaaS Modern")
assert spec is not None

result = validate_spec(spec)
assert result.ok and result.spec is not None

package = build_export_package(result.spec, targets=("react", "astro"))
write_export_package(package, Path("out/export"))
archive_export_package(package, Path("out/export.zip"))
```

Визуальный редактор применяет JSON Patch и получает исходную спеку при любой ошибке:

```python
from uiforge_design_system import apply_patch

patched = apply_patch(spec, [{"op": "replace", "path": "/tokens/radii/lg", "value": "15px"}])
assert patched.applied
```

Пайплайн генерации:

```python
from uiforge_design_system import (
    analyze_reference_image,
    render_openspec_prompt,
    validate_reference_batch,
)

files = validate_reference_batch(raw_reference_files)
analyses = [analyze_reference_image(data) for data in files]
messages = render_openspec_prompt(
    user_prompt="Сделай тёмный SaaS с фиолетовыми акцентами",
    references_analysis=analyses,
    project_type_hint="saas",
    preset=spec,
)
```

`messages` — список `PromptMessage` с ролями `system` и `user`; вызов LLM остаётся за бэкендом. Ответ LLM передаётся в `parse_openspec_response`; при успехе возвращаются `openspec` и провалидированная `spec`, при ошибке — ничего, только структурированные `errors`. `extract_json_spec` повторно извлекает и валидирует спеку из документа.

## Публичное API

- Валидация: `validate_spec`, `apply_patch`, `ValidationResult`, `PatchResult`, `SpecIssue`, `SpecValidationError`, `validation_issues`.
- Цвета: `contrast_ratio`, `parse_color`.
- Модели: `DesignSystemSpec`, `ComponentSpec`, `Meta`, `ReferenceAnalysis`, `COMPONENT_VARIANTS`, `ALL_STATES`, `PROJECT_TYPES`, `MIN_COMPONENTS`.
- Референсы: `analyze_reference_image`, `validate_reference_batch`, `aggregate_reference_analyses`, `ReferenceValidationError`, `MAX_REFERENCE_BYTES`, `MAX_REFERENCE_PIXELS`.
- OpenSpec: `render_openspec_prompt`, `parse_openspec_response`, `extract_json_spec`, `merge_design_systems`, `build_conflict_note`, `conflict_owner`, `OpenSpecDocument`, `OpenSpecParseResult`, `PromptMessage`, `REFERENCE_WINS_FIELDS`, `PROMPT_WINS_FIELDS`.
- Пресеты: `PresetCatalog`, `PresetCatalogError`.
- Экспорт: `build_export_package`, `check_export`, `write_export_package`, `archive_export_package`, `ExportPackage`, `ExportManifest`, `ExportReport`, `ExportPathError`.
- Схема: `render_schema`, `schema_json`, `write_schema`, CLI `uiforge-schema`.

## Документация

- [docs/schema.md](docs/schema.md) — модель, ограничения, коды ошибок, JSON Schema.
- [docs/openspec.md](docs/openspec.md) — промпт, разбор ответа, приоритеты, анализ референсов.
- [docs/export.md](docs/export.md) — экспорт-пакет, проверка сборки, безопасность путей.
- [docs/presets.md](docs/presets.md) — библиотека пресетов и поиск.
