# Экспорт-пакет для кодового агента

Экспорт-пакет — готовый набор файлов дизайн-системы проекта: JSON-спека, компоненты React и Astro на Tailwind, демо-страницы, манифест и README с инструкцией. Кодовый агент собирает страницы по этому пакету без доступа к исходникам UI Forge.

## Как получить пакет

Через REST (роль editor или admin):

```bash
POST /api/v1/projects/{project_id}/exports
GET  /api/v1/projects/{project_id}/exports/{export_id}/download
```

`POST` возвращает `id`, `spec_version`, `incomplete`, `missing_components`, `issues`, `manifest`, `size_bytes`, `sha256` и `download_url`. Скачивание требует `Authorization: Bearer <access>` и `X-Workspace-Id`. Ответ — `application/zip` с именем `export-<id>.zip`.

Через MCP (scope `exports.build`, ключ агента):

1. `export_build` с `project_id` и `idempotency_key` — собирает пакет; повтор с тем же ключом возвращает тот же экспорт.
2. `export_download_info` с `project_id` и `export_id` — манифест, неполнота и `download_url`.

Нет сохранённой спеки у проекта — 404; проверка сборки не прошла — 422 `build_failed`.

## Что внутри архива

```
design-system.json
manifest.json
README.md
react/
  tokens.css
  styles.css
  tailwind.config.ts
  index.ts
  components/*.tsx
  demo/DemoPage.tsx
astro/
  tokens.css
  styles.css
  tailwind.config.mjs
  components/*.astro
  demo/DemoPage.astro
```

- `design-system.json` — единственный источник правды: токены, компоненты, варианты, состояния, доступность и `page_composition`.
- `manifest.json` — цели экспорта, список компонентов, `incomplete`, `missing_components`, `issues`.
- `README.md` — инструкция по подключению React и Astro, контракт спеки, сборка страниц, доступность и запреты.

## Порядок работы кодового агента

1. Распаковать архив и первым прочитать `manifest.json`. Если `incomplete: true`, пакет не готов: догенерировать отсутствующие компоненты из `components` в `design-system.json` и пересобрать экспорт; `issues` перечисляет ошибки сборки.
2. Прочитать `README.md` из пакета и `design-system.json`: имена компонентов, допустимые `variants`, состояния, `a11y`, `page_composition.sections` и `page_composition.rules`.
3. Подключить нужный стек по инструкции из `README.md`: скопировать каталог `react/` или `astro/`, подключить `tailwind.config.*`, `tokens.css` и `styles.css` в глобальную точку входа. Тема переключается атрибутом `data-theme="light"` или `data-theme="dark"`; цвета и размеры берутся из CSS-переменных, сырые hex-значения в разметку не пишутся.
4. Собрать страницы в порядке `page_composition.sections`: `Navbar` до `<main>`, `Footer` после, остальные секции внутри `<main id="main">`. Вариант компонента берётся только из `components[].variants`, новые компоненты и варианты не придумываются.
5. Проверить результат по `README.md`: все компоненты из `components` на месте, мобильный приоритет без горизонтального скролла, видимый `focus-visible`, `prefers-reduced-motion`, минимальная область нажатия, контраст не ниже `accessibility.min_contrast`.

Проверка сборки в сервисе эвристическая: она контролирует наличие файлов, баланс скобок и разметки и экспорты React. Финальную сборку и типы проекта-получателя проверяет кодовый агент в целевом репозитории.

## Документация пакета

- [packages/design-system/docs/export.md](../packages/design-system/docs/export.md) — состав пакета, проверка сборки, безопасность путей.
- [docs/pipeline.md](pipeline.md) — пайплайн генерации, порты и экспорт.
- [docs/api.md](api.md) — REST-контракт экспорта.
- [MCP.md](../MCP.md) — `export_build` и `export_download_info`.
