"""Детерминированная перегенерация встроенных пресетов по правилам премиального визуала."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .checklist import ChecklistReport, run_checklist
from .models import (
    COMPONENT_VARIANTS,
    REQUIRED_STATES,
    ComponentA11y,
    ComponentName,
    ComponentSpec,
    DesignSystemSpec,
    ResponsiveRules,
)
from .preset_revisions import list_revisions, save_revision, write_checklist_report
from .presets import DEFAULT_PRESETS_DIR
from .validation import validate_spec
from .visual_defaults import enrich_component

REGENERATED_PRESET_KEYS: tuple[str, ...] = (
    "saas-modern",
    "e-commerce-editorial",
    "real-estate-premium",
    "portfolio-studio",
    "agency-bold",
    "landing-launch",
)
DEFAULT_REASON = "Перегенерация по правилам премиального визуала"
REQUIRED_PRESET_COMPONENTS: tuple[ComponentName, ...] = (
    "Form",
    "Dropdown",
    "Tooltip",
    "Avatar",
)


@dataclass(frozen=True)
class ComponentBlueprint:
    description: str
    role: str
    aria: tuple[str, ...]
    keyboard: str
    responsive: tuple[str, str, str, str]
    tokens: tuple[str, ...]


COMPONENT_BLUEPRINTS: dict[ComponentName, ComponentBlueprint] = {
    "Form": ComponentBlueprint(
        description="Форма сбора заявки: заголовок, поля, подсказки и защищённая отправка.",
        role="form",
        aria=("aria-labelledby", "aria-describedby"),
        keyboard="Tab обходит поля по порядку; Enter отправляет форму с валидными данными.",
        responsive=(
            "Один столбец, поля на всю ширину, кнопка отправки внизу.",
            "Два столбца для коротких полей, кнопка прижата к правому краю.",
            "Сетка полей по ширине формы, подсказки под полями.",
            "Ширина формы ограничена, поля и кнопка выровнены по сетке.",
        ),
        tokens=(
            "colors.light.surface",
            "colors.dark.surface",
            "radii.lg",
            "spacing.md",
            "shadows.sm",
            "typography.sizes.sm",
        ),
    ),
    "Dropdown": ComponentBlueprint(
        description="Выпадающее меню действий с выбранным пунктом и закрытием по Escape.",
        role="menu",
        aria=("aria-haspopup", "aria-expanded"),
        keyboard="Enter и стрелки открывают и перемещают по пунктам; Escape закрывает меню.",
        responsive=(
            "Меню раскрывается на всю ширину экрана под триггером.",
            "Меню шириной триггера, пункты с увеличенной областью нажатия.",
            "Меню шириной по содержимому, выравнивание по правому краю триггера.",
            "Меню с увеличенными отступами, мега-вариант в несколько колонок.",
        ),
        tokens=(
            "colors.light.surface_elevated",
            "colors.dark.surface_elevated",
            "radii.md",
            "spacing.sm",
            "shadows.lg",
            "typography.sizes.sm",
        ),
    ),
    "Tooltip": ComponentBlueprint(
        description="Всплывающая подсказка к элементу с закрытием по Escape и клику вне области.",
        role="tooltip",
        aria=("aria-describedby",),
        keyboard="Подсказка показывается при фокусе и скрывается по Escape.",
        responsive=(
            "Подсказка над элементом, ширина ограничена шириной экрана.",
            "Подсказка над элементом по центру триггера.",
            "Подсказка над элементом с отступом от края области.",
            "Подсказка с увеличенным отступом и максимальной шириной текста.",
        ),
        tokens=(
            "colors.light.surface_elevated",
            "colors.dark.surface_elevated",
            "radii.sm",
            "spacing.xs",
            "shadows.md",
            "typography.sizes.xs",
        ),
    ),
    "Avatar": ComponentBlueprint(
        description="Аватар пользователя: изображение, инициалы на градиенте и группа участников.",
        role="img",
        aria=("aria-label",),
        keyboard="Аватар доступен для чтения; интерактивная группа переключается Tab и Enter.",
        responsive=(
            "Аватар 40px, группа показывает первых участников и счётчик.",
            "Аватар 44px, группа переносит элементы на следующую строку.",
            "Аватар 48px, группа выровнена в один ряд.",
            "Аватар 56px, увеличенные отступы между элементами группы.",
        ),
        tokens=(
            "colors.light.primary",
            "colors.dark.primary",
            "colors.light.secondary",
            "colors.dark.secondary",
            "radii.full",
            "typography.sizes.sm",
        ),
    ),
}


@dataclass(frozen=True)
class RegenerationResult:
    preset_key: str
    path: Path
    changed: bool
    previous_revision: int | None
    active_revision: int | None
    checklist_report: ChecklistReport


def _missing_component(spec: DesignSystemSpec, name: ComponentName) -> ComponentSpec:
    blueprint = COMPONENT_BLUEPRINTS[name]
    mobile, tablet, desktop, wide = blueprint.responsive
    return ComponentSpec(
        name=name,
        description=blueprint.description,
        variants=list(COMPONENT_VARIANTS[name]),
        states=list(REQUIRED_STATES),
        a11y=ComponentA11y(
            role=blueprint.role,
            aria=list(blueprint.aria),
            keyboard=blueprint.keyboard,
            min_contrast=spec.accessibility.min_contrast,
        ),
        responsive=ResponsiveRules(
            mobile=mobile,
            tablet=tablet,
            desktop=desktop,
            wide=wide,
        ),
        tokens=list(blueprint.tokens),
    )


def missing_preset_components(spec: DesignSystemSpec) -> list[ComponentSpec]:
    """Собрать компоненты обязательных категорий, которых нет в спеке."""
    present = {component.name for component in spec.components}
    return [
        _missing_component(spec, name) for name in REQUIRED_PRESET_COMPONENTS if name not in present
    ]


def regenerate_spec(spec: DesignSystemSpec) -> DesignSystemSpec:
    """Обогатить спеку компонентов визуалом, ассетами, состояниями и вариантами."""
    component_list = [*spec.components, *missing_preset_components(spec)]
    components = [enrich_component(spec, component) for component in component_list]
    candidate = spec.model_copy(update={"components": components})
    result = validate_spec(candidate)
    if result.spec is None:
        details = "; ".join(f"{issue.path}: {issue.message}" for issue in result.errors)
        raise ValueError(f"Перегенерированная спека невалидна: {details}")
    return result.spec


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def regenerate_preset_file(
    path: Path,
    *,
    reason: str = DEFAULT_REASON,
) -> RegenerationResult:
    directory = path.parent
    preset_key = path.stem
    original_payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(original_payload, dict):
        raise ValueError(f"Файл пресета {path.name} должен содержать объект")
    validated = validate_spec(original_payload)
    if validated.spec is None:
        details = "; ".join(f"{issue.path}: {issue.message}" for issue in validated.errors)
        raise ValueError(f"Пресет {path.name} невалиден: {details}")
    original_report = run_checklist(validated.spec)
    regenerated = regenerate_spec(validated.spec)
    new_payload = regenerated.model_dump(mode="json")
    new_report = run_checklist(regenerated)
    changed = new_payload != original_payload
    previous_revision: int | None = None
    active_revision: int | None = None
    if changed:
        old_record = save_revision(
            preset_key,
            original_payload,
            reason=f"Версия до перегенерации: {reason}",
            checklist_report=original_report,
            directory=directory,
        )
        previous_revision = old_record.revision
        path.write_text(_canonical(new_payload), encoding="utf-8")
        new_record = save_revision(
            preset_key,
            new_payload,
            reason=reason,
            checklist_report=new_report,
            directory=directory,
        )
        active_revision = new_record.revision
    else:
        revisions = list_revisions(preset_key, directory=directory)
        active = next((item for item in revisions if item.is_active), None)
        active_revision = active.revision if active is not None else None
    write_checklist_report(preset_key, new_report, directory=directory)
    return RegenerationResult(
        preset_key=preset_key,
        path=path,
        changed=changed,
        previous_revision=previous_revision,
        active_revision=active_revision,
        checklist_report=new_report,
    )


def regenerate_presets(
    presets_dir: Path | None = None,
    keys: Sequence[str] | None = None,
    *,
    reason: str = DEFAULT_REASON,
) -> list[RegenerationResult]:
    directory = Path(presets_dir) if presets_dir is not None else DEFAULT_PRESETS_DIR
    selected = tuple(keys) if keys is not None else REGENERATED_PRESET_KEYS
    results: list[RegenerationResult] = []
    for key in selected:
        path = directory / f"{key}.json"
        if not path.is_file():
            raise FileNotFoundError(f"Пресет не найден: {path}")
        results.append(regenerate_preset_file(path, reason=reason))
    return results


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--presets-dir",
        type=Path,
        default=None,
        help="Каталог встроенных пресетов (по умолчанию пакетный presets/)",
    )
    parser.add_argument(
        "--key",
        action="append",
        dest="keys",
        help="Ключ пресета; можно повторить. По умолчанию шесть перегенерируемых пресетов",
    )
    parser.add_argument("--reason", default=DEFAULT_REASON, help="Причина ревизии")
    args = parser.parse_args(argv)
    results = regenerate_presets(args.presets_dir, args.keys, reason=args.reason)
    for result in results:
        components = result.checklist_report.components
        failed = [item.component for item in components if not item.passed]
        status = "ok" if not failed else f"manual: {', '.join(failed)}"
        print(
            f"{result.preset_key}: score={result.checklist_report.score:.2f} "
            f"passed={result.checklist_report.passed} changed={result.changed} "
            f"revision={result.active_revision} {status}"
        )
    return 0 if all(result.checklist_report.passed for result in results) else 1


__all__ = [
    "DEFAULT_REASON",
    "REGENERATED_PRESET_KEYS",
    "REQUIRED_PRESET_COMPONENTS",
    "RegenerationResult",
    "enrich_component",
    "main",
    "regenerate_preset_file",
    "regenerate_presets",
    "regenerate_spec",
]


if __name__ == "__main__":
    raise SystemExit(main())
