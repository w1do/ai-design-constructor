# Спецификация дизайн-системы и валидация

## Верхний уровень

`DesignSystemSpec` — Pydantic v2-модель со строгим набором полей: неизвестные ключи запрещены на всех уровнях (`extra="forbid"`). Поля:

- `meta`: `name`, `project_type`, `description`, `version` (`x.y.z`), `schema_version` (`"1.0"`), `default_theme` (`"light" | "dark"`), `tags`.
- `tokens`: `colors`, `typography`, `spacing`, `radii`, `shadows`, `motion`, `breakpoints`.
- `components`: не меньше 12 компонентов.
- `page_composition`: `sections` и `rules`.
- `accessibility`: минимальный контраст, фокус, reduced motion, размеры области нажатия.
- `references_summary`: количество референсов, агрегированный анализ и конфликты.

Допустимые `project_type`: `saas`, `ecommerce`, `portfolio`, `agency`, `landing`, `real_estate`, `blog`, `dashboard`, `services`, `other`.

## Токены

`tokens.colors.light` и `tokens.colors.dark` содержат одинаковые поля: `background`, `surface`, `surface_elevated`, `text_primary`, `text_secondary`, `text_muted`, `primary`, `primary_hover`, `primary_foreground`, `secondary`, `secondary_foreground`, `border`, `success`, `warning`, `danger`, `focus_ring`, `overlay`.

Цвета задаются как `#RGB`, `#RRGGBB` или `oklch(L C H)`; светлота oklch — 0..1 или процент, насыщенность 0..0.4, оттенок -360..360. Контраст считается по WCAG после перевода oklch в sRGB.

Контраст проверяется в обеих темах для пар: `text_primary` к `background` и `surface`, `text_secondary` к `background` и `surface`, `text_muted` к `background`, `primary_foreground` к `primary`, `danger`, `success` и `warning` к `surface`. Порог — `accessibility.min_contrast`.

`tokens.typography`:

- `families.heading`, `families.body`, `families.mono` — только латиница, цифры, пробелы, запятые и дефис, до 120 символов.
- `sizes` — все ключи `xs`, `sm`, `base`, `lg`, `xl`, `2xl`, `3xl`, `4xl`; единицы `px`/`rem`, значения 8..128px, строго возрастают.
- `line_heights` — все ключи `tight`, `snug`, `normal`, `relaxed`; значения 1.0..3.0.
- `weights` — все ключи `regular`, `medium`, `semibold`, `bold`; значения 100..900 кратно 100.

`tokens.spacing`: `none`, `xs`, `sm`, `md`, `lg`, `xl`, `xxl`, `xxxl`; `px`/`rem`/`em`, не больше 256px.

`tokens.radii`: `none` (обязан быть нулевым), `sm`, `md`, `lg`, `xl` (0..64px), `full` (64..10000px); единицы `px`/`rem`.

`tokens.shadows`: `sm`, `md`, `lg`, `xl` и необязательный `glow`. Каждая тень — `offset_x`, `offset_y`, `blur`, `spread` (`px`/`rem`, 0..200px), `color`, `opacity` (0..1).

`tokens.motion`: `durations` (`fast`, `normal`, `slow`, 1..5000ms, единицы `ms`/`s`), `easings` (`standard`, `emphasized`: ключевые слова CSS или `cubic-bezier(x1, y1, x2, y2)` с x в 0..1), `animations` — непустой список без повторов из `fade-in`, `slide-up`, `scale-in`, `pulse`, `shimmer`, `spin`.

`tokens.breakpoints`: `mobile`, `tablet`, `desktop`, `wide`; целые 320..3840, строго возрастают.

## Компоненты

Имя компонента — одно из: `Button`, `Input`, `Select`, `Switch`, `Card`, `Badge`, `Navbar`, `Hero`, `FeatureGrid`, `PricingCards`, `Accordion`, `Modal`, `Tabs`, `Table`, `Toast`, `Footer`.

Допустимые варианты:

- `Button`: primary, secondary, ghost, danger, outline
- `Input`: default, filled, invalid
- `Select`: default, filled, invalid
- `Switch`: default, compact
- `Card`: default, elevated, outlined, interactive
- `Badge`: default, primary, success, warning, danger, outline
- `Navbar`: default, centered, transparent
- `Hero`: split, centered, minimal
- `FeatureGrid`: cards, list, icons
- `PricingCards`: three-tier, two-tier, compact
- `Accordion`: default, contained, separated
- `Modal`: dialog, drawer, confirm
- `Tabs`: underline, pills, contained
- `Table`: default, striped, compact
- `Toast`: info, success, warning, danger
- `Footer`: simple, columns, compact

Поля компонента: `name`, `description`, `variants` (непустой поднабор допустимых, без повторов), `states` (ровно `hover`, `focus`, `disabled`, `loading`, `error`), `a11y` (`role`, `aria` из атрибутов `aria-*`, `keyboard`, `min_contrast` не ниже `accessibility.min_contrast`), `responsive` (`mobile`, `tablet`, `desktop`, `wide`), `tokens` (пути существующих токенов вида `colors.dark.primary`, `radii.lg`). Имена компонентов не повторяются; компонентов не меньше 12.

## Композиция страницы

`page_composition.sections` — секции демо-страницы: `id` (слаг), `title`, `component`, `variant`, `order`, `purpose`. `id` и `order` уникальны, `component` описан в `components`, `variant` входит в его `variants`. Секции должны покрывать не меньше 10 разных компонентов. `rules` — непустой список правил композиции.

## Доступность

`accessibility.min_contrast` — 4.5..21. `focus_visible` и `reduced_motion` обязаны быть `true`. `focus_ring_width` и `focus_ring_offset` — `px`/`rem` до 16px. `touch_target_min` — 32..96px. `skip_link` по умолчанию `true`.

## Референсы

`references_summary.count` — 0..50. Если `count > 0`, поле `analysis` обязательно; если `count = 0`, `analysis` должно быть `null`. `conflicts` — до 30 заметок `{field, reference_value, prompt_value, resolution, note}`, где `resolution` равно `reference_wins` или `prompt_wins`.

## Валидация

`validate_spec(payload) -> ValidationResult` принимает словарь или `DesignSystemSpec`. Возвращает `spec` только когда ошибок нет; при любой ошибке `spec=None`, а `errors` содержит записи `SpecIssue(path, code, message)`. Никакая частично валидная спека не возвращается.

Основные коды ошибок:

- `unknown_key` — лишнее поле; `missing` — пропущено обязательное поле; `invalid_value` — неверное значение или вариант; `invalid_format`, `out_of_range`, `too_short`, `too_long`, `invalid_type` — ограничения типов.
- `contrast` — нарушен контраст токенов или требования компонента.
- `too_few_components`, `duplicate_component`, `unknown_token`.
- `unknown_component`, `unknown_variant`, `duplicate_section_id`, `duplicate_section_order`, `too_few_demo_components`.
- `missing_reference_analysis`, `unexpected_reference_analysis`.
- `invalid_payload` — на вход передан не объект.

`apply_patch(spec, patch) -> PatchResult` применяет JSON Patch (список операций или `jsonpatch.JsonPatch`) к `model_dump(mode="json")`, затем прогоняет результат через `validate_spec`. При ошибке патча, валидации или схемы возвращается исходная спека, `applied=False` и ошибки; при успехе — новая спека и `applied=True`.

## JSON Schema

`schema/design-system.schema.json` — draft 2020-12, генерируется из Pydantic:

```bash
cd packages/design-system
uv run uiforge-schema
# или
uv run python -m uiforge_design_system.schema_export --output schema/design-system.schema.json
```

Схема фиксирует структуру, типы, обязательные поля, `additionalProperties: false`, перечисления и часть ограничений. Семантические проверки (контраст, ссылки на токены, уникальность, число компонентов и семантика демо-страницы) выполняет только `validate_spec`; для приёма данных используйте его. Тест `tests/test_schema.py` проверяет актуальность файла и валидирует пресеты через `jsonschema.Draft202012Validator`.
