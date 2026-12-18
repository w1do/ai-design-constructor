# Экспорт-пакет

## API

- `build_export_package(spec, targets=("react", "astro")) -> ExportPackage` — собирает файлы в памяти. Спека повторно валидируется; при ошибке — `SpecValidationError`. Цели `react` и `astro` можно передать любые по отдельности или обе; дубли убираются, пустой список и неизвестная цель отклоняются.
- `check_export(package) -> ExportReport` — проверяет полноту и синтаксическую осмысленность, обновляет `manifest.json`.
- `write_export_package(package, destination) -> Path` — пишет файлы на диск.
- `archive_export_package(package, archive_path) -> Path` — собирает zip с фиксированными датами и сортировкой путей.

`ExportPackage` хранит `spec`, `files: dict[str, str]` и `targets`; `manifest()` читает `manifest.json`.

## Состав пакета

```
design-system.json
manifest.json
README.md
react/
  tokens.css
  styles.css
  tailwind.config.ts
  index.ts
  components/
    Button.tsx ... Footer.tsx
    index.ts
  demo/
    DemoPage.tsx
astro/
  tokens.css
  styles.css
  tailwind.config.mjs
  components/
    Button.astro ... Footer.astro
  demo/
    DemoPage.astro
```

`design-system.json` — `spec.model_dump(mode="json")`. `tokens.css` задаёт CSS-переменные для тем, шкал, теней, движения, фокуса и reduced motion; в React и Astro файл одинаковый. `tailwind.config` расширяет Tailwind цветами через переменные, шкалами `spacing`, `borderRadius`, `fontSize`, `fontWeight`, `boxShadow`, `transitionDuration`, `transitionTimingFunction`, `screens` из `breakpoints` и анимациями. `styles.css` содержит директивы `@tailwind`.

Компоненты React — функции с типизированными props, экспортами `{Name}`, `{Name}Props`, `{Name}Variant`, состояниями `loading`, `error`, `disabled`, `aria-*`, `focus-visible` и `motion-reduce`. Хуки используют директиву `"use client"`. Компоненты Astro повторяют ту же библиотеку; интерактивные части (`Modal`, `Tabs`, `Toast`, `Switch`) работают на нативных элементах и небольших изолированных скриптах.

Демо-страница собирается из `page_composition.sections` в порядке `order`: `Navbar` до `<main>`, `Footer` после, остальные — внутри. Это полная страница UI Kit выбранных компонентов и вариантов; на мобильных она не создаёт горизонтального скролла.

## README для кодового агента

Генерируемый `README.md` описывает состав пакета, контракт `design-system.json`, список компонентов и вариантов, подключение React и Astro (Tailwind, токены, тема через `data-theme`), порядок сборки страниц по `page_composition`, правила доступности, роль `manifest.json` и запреты. Инструкция самодостаточна: агенту не нужен доступ к исходникам пакета.

## Проверка сборки

`check_export`:

1. Проверяет наличие `manifest.json`, его читаемость и базовых файлов выбранных целей (`tokens.css`, `styles.css`, конфиг Tailwind, `index.ts` для React, демо-страница).
2. Для каждого компонента из `components` ищет `react/components/{Name}.tsx` и/или `astro/components/{Name}.astro`.
3. Для React-компонентов проверяет баланс скобок и строк (сканер учитывает строки, шаблонные литералы, комментарии) и наличие `export function`.
4. Для Astro-компонентов проверяет frontmatter между `---`, баланс скобок в нём и баланс HTML-тегов в разметке.
5. Обновляет `manifest.json`: `incomplete = true`, если не хватает хотя бы одного ожидаемого компонента, `missing_components` — список вида `react/Button`, `issues` — прочие замечания.

`ExportReport` содержит `ok`, `incomplete`, `missing_components`, `issues`. `ok` истинен только при отсутствии пропусков и замечаний. При `incomplete=true` пакет нельзя публиковать как готовый. Отсутствие компонента не прерывает генерацию: манифест фиксирует проблему, а агент может догенерировать недостающее.

Проверка синтаксиса — эвристическая (баланс и экспорты), а не полноценный компилятор. Для React-пакета в разработке дополнительно выполнялась проверка `tsc --noEmit` с `strict`.

## Безопасность

Генерация идёт через Jinja2 с `StrictUndefined` и включённым `keep_trailing_newline`. Для кода autoescape выключен, поэтому значения из спеки попадают в шаблоны только после валидации или кодирования:

- цвета, размеры, шрифты, кривые и имена вариантов проходят строгие Pydantic-валидаторы;
- имена компонентов и вариантов — перечисления и slug-паттерны;
- строки в коде React/Astro вставляются через `tojson` (экранирует `<`, `>`, `&`, кавычки) или передаются как props, которые фреймворк экранирует при выводе;
- тексты в генерируемом `README.md` проходят Jinja autoescape;
- `description`, правила и прочие описательные тексты не встраиваются в компоненты.

Спека повторно валидируется перед генерацией; враждебные цвета, варианты, шрифты, кривые и тени отклоняются. Тест `tests/test_export.py` проверяет значения с `</script>` и обработчиками событий: в коде и README нет исполняемого HTML.

Пути файлов проверяются перед записью и архивацией: запрещены абсолютные пути, буквы дисков, `..`, обратные слэши, пустые сегменты, нулевые байты и ненормализованные пути (`react//Button.tsx`, `react/./x`). При нарушении выбрасывается `ExportPathError`, и ни один файл не пишется; дополнительно проверяется, что итоговый путь остаётся внутри каталога назначения. Zip-архив содержит только нормализованные относительные имена.

Сеть пакет не использует, `eval`/`exec` не применяет, за пределы переданных путей не читает.
