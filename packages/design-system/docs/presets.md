# Библиотека пресетов

Пресет — полный JSON-документ `DesignSystemSpec` (валидный по схеме), который лежит в `src/uiforge_design_system/presets/`. Метаданные каталога берутся из `meta`: `name`, `project_type`, `tags`, `description`, `default_theme`.

## Встроенные пресеты

| Файл | Имя | project_type | Тема | Теги |
| --- | --- | --- | --- | --- |
| `saas-modern.json` | SaaS Modern | saas | dark | saas, dark, minimal, modern, purple |
| `saas-light.json` | SaaS Light | saas | light | saas, light, minimal, modern |
| `e-commerce-editorial.json` | E-commerce Editorial | ecommerce | light | ecommerce, shop, light, warm, editorial |
| `portfolio-studio.json` | Portfolio Studio | portfolio | dark | portfolio, dark, creative, bold |
| `agency-bold.json` | Agency Bold | agency | light | agency, services, light, bold |
| `real-estate-premium.json` | Real Estate Premium | real_estate | light | real-estate, premium, light, calm |
| `landing-launch.json` | Landing Launch | landing | dark | landing, dark, conversion, modern |
| `blog-readable.json` | Blog Readable | blog | light | blog, light, readable, editorial |
| `dashboard-dense.json` | Dashboard Dense | dashboard | dark | dashboard, dark, data, dense |

Каждый пресет описывает все 16 компонентов с полным набором допустимых вариантов, состояниями `hover`, `focus`, `disabled`, `loading`, `error`, правилами адаптивности и токенами. Демо-страница каждого пресета содержит 16 секций. Минимальный контраст — 4.5, `focus_visible` и `reduced_motion` включены, область нажатия — 44px.

SaaS Modern повторяет референсный визуал: тёмный минимализм, фон `#0B0B12`, поверхности `#14141F`, основной текст `#F4F4F8`, акцент `#6D4DFF`, радиусы `md=12px` и `lg=16px`, тёмная тема по умолчанию.

## PresetCatalog

```python
from uiforge_design_system import PresetCatalog

catalog = PresetCatalog.load_default()
catalog.find_by_name("SaaS Modern")  # DesignSystemSpec | None, без учёта регистра
catalog.find_by_tag("saas")  # все пресеты с тегом
catalog.find_by_tags(["saas", "dark"], match="all")  # все теги сразу
catalog.list_by_project_type("saas")
catalog.filter(project_type="saas", tags=["light"], match="any")
```

Факты поведения:

- `find_by_name` сравнивает имя без учёта регистра и пробелов по краям; неизвестное имя возвращает `None`.
- `find_by_tag` и `find_by_tags(match="any")` возвращают пресеты, у которых есть хотя бы один из тегов; `match="all"` требует все теги.
- `list_by_project_type` фильтрует по `meta.project_type`.
- `filter` сочетает тип проекта и теги; пустой список тегов не сужает выборку.
- `PresetCatalog(presets)` отклоняет дубли имён; `from_directory(path)` читает все `*.json`, валидирует каждый через `validate_spec` и при ошибке выбрасывает `PresetCatalogError`; пустой каталог тоже ошибка.
- `load_default()` читает встроенный каталог; порядок пресетов стабильно отсортирован по имени.

Если поиск не дал результатов, решение «сгенерировать систему по промту и референсам» принимает вызывающий код: каталог возвращает пустой список.

## Добавление пресета

1. Создайте `DesignSystemSpec` (удобнее всего взять существующий пресет и заменить токены/метаданные).
2. Проверьте его через `validate_spec`; сохраните `model_dump(mode="json")` с отступами в `presets/<slug>.json`.
3. Запустите `uv run pytest -q tests/test_presets.py`: тест валидирует все пресеты, проверяет экспорт и ищет по тегам.

Тег — латиница в нижнем регистре, цифры и дефис; имя пресета уникально без учёта регистра. Встроенные пресеты экспортируются полностью: манифест без `incomplete`, все компоненты React и Astro на месте.
