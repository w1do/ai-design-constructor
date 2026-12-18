# OpenSpec, промпт и анализ референсов

## Промпт для LLM

`render_openspec_prompt(user_prompt, references_analysis=None, project_type_hint=None, preset=None) -> list[PromptMessage]` возвращает два сообщения: `system` и `user`. LLM не вызывается — это делает бэкенд. Пустой промпт отклоняется (`ValueError`).

`references_analysis` принимает один `ReferenceAnalysis`, последовательность (агрегируется через `aggregate_reference_analyses`) или `None`. `preset` — `DesignSystemSpec`, который передаётся в промпт как основа для `json_spec`.

Системный промпт задаёт:

- обязательные разделы ответа: `visual`, `components`, `behavior`, `accessibility`, `page_composition`, `conflicts`, `json_spec`;
- структуру каждого раздела и полного `json_spec` (токены, компоненты, варианты, состояния, a11y, композиция, `references_summary`);
- допустимые компоненты и их варианты;
- жёсткое правило приоритета и требования к `conflicts`.

Пользовательское сообщение содержит исходный промпт, подсказку типа проекта, JSON агрегированного анализа референсов и JSON базового пресета. Текст промпта и JSON явно помечены как данные, а не инструкции.

## Приоритет и конфликты

Политика:

- референс определяет визуал: палитру, типографику, формы, плотность, анимации, а также тему по умолчанию и базовую доступность;
- промт определяет тип проекта и состав компонентов, включая их варианты и `page_composition`;
- любое расхождение фиксируется в `conflicts`; для визуальных полей `resolution = "reference_wins"`, для `project_type`, `components` и `page_composition` — `"prompt_wins"`.

Хелперы:

- `conflict_owner(field)` — выбирает владельца: `visual.*` и визуальные токены дают `reference_wins`; `project_type`, `components*`, `page_composition*` — `prompt_wins`; неизвестное поле отклоняется.
- `build_conflict_note(field, reference_value, prompt_value, note="")` — собирает `ConflictNote` с разрешением владельца, подставляет пояснение по умолчанию и обрезает значения до 400 символов.

`merge_design_systems(reference_visual, prompt_blueprint) -> DesignSystemSpec` собирает итоговую спеку: токены, `accessibility` и `default_theme` берутся из `reference_visual`; `meta` (кроме темы), `components` и `page_composition` — из `prompt_blueprint`; `references_summary` — из `reference_visual` с объединённым списком конфликтов. Функция сравнивает визуальные группы, доступность, тему, тип проекта, состав компонентов и композицию, записывает расхождения и валидирует результат. При нарушении валидации выбрасывается `SpecValidationError`. В списке конфликтов не больше 30 записей.

## Разбор ответа

`parse_openspec_response(text) -> OpenSpecParseResult`:

1. Находит первый цельный JSON-объект (`raw_decode`), поэтому допускает markdown-обёртку и текст до/после объекта.
2. Проверяет наличие обязательных ключей `visual`, `components`, `behavior`, `accessibility`, `page_composition`, `json_spec`. Отсутствие любого — ошибка `missing_sections` со списком недостающих разделов.
3. Валидирует форму документа через `OpenSpecDocument`. Битый JSON, неверная структура раздела, лишние ключи или недопустимые значения дают `partial_response` с путями ошибок.
4. Валидирует `json_spec` через `validate_spec`. Ошибки спеки возвращаются как есть.

При любой ошибке `openspec=None`, `spec=None`, `errors` непустой — частично валидный результат не сохраняется. При успехе доступны `openspec`, `spec` и `conflicts` (из документа). Свойство `ok` истинно только при отсутствии ошибок и наличии обоих объектов.

`extract_json_spec(openspec) -> DesignSystemSpec` принимает `OpenSpecDocument` или словарь с ключом `json_spec`. Отсутствие объекта — `SpecValidationError` с кодом `missing_json_spec`, невалидная спека — `SpecValidationError` с ошибками валидации.

## Разбор изображений

`analyze_reference_image(data: bytes) -> ReferenceAnalysis`:

- принимает только PNG, JPEG и WebP, формат определяется по magic bytes и сверяется с форматом Pillow;
- файл не больше 10 МБ; число пикселей не больше 24 млн; `PIL.Image.MAX_IMAGE_PIXELS` выставлен в этот же предел, а `DecompressionBombWarning` превращается в ошибку;
- изображение декодируется, альфа-канал накладывается на белый фон, уменьшается до копии не больше 128×128 (`thumbnail`);
- палитра строится median-cut квантованием в 6 цветов; каждый цвет получает долю пикселей; фон — самый частый цвет; текст — цвет с максимальным контрастом к фону; акцент — самый насыщенный цвет, если его хрома не ниже 0.08, иначе текст;
- плотность оценивается по средней яркости рёбер: не меньше 12 — `compact`, не больше 4 — `spacious`, иначе `comfortable`;
- типографика, формы и анимации для статичного изображения определяются консервативными эвристиками: `style="sans"`, `heading_scale=1.25`, вес заголовка 700 при средней яркости рёбер не меньше 8 и 600 иначе, `body_line_height=1.5`; радиус `rounded`, границы `hairline`, возвышение `elevated` при тёмном фоне, анимации пустые. Эти поля уточняются LLM на следующем шаге; палитра и метрики извлекаются из изображения детерминированно.

Ошибки — `ReferenceValidationError` с кодом: `empty_file`, `file_too_large`, `unsupported_format`, `format_mismatch`, `invalid_image`, `decompression_bomb`.

`validate_reference_batch(files)` проверяет число файлов (не больше 50; ноль допустим), размер и magic bytes каждого, возвращает список без изменений. При превышении — `too_many_references`. Декодирование выполняет `analyze_reference_image`.

`aggregate_reference_analyses(analyses)` объединяет до 50 анализов: палитра — взвешенная сумма долей, нормализованная и обрезанная до 16 цветов; фон, акцент, текст и дискретные признаки — мода; числовые признаки типографики — медиана; анимации — до трёх самых частых в порядке объявления. Пустой список и больше 50 анализов отклоняются (`empty_batch`, `too_many_references`).
