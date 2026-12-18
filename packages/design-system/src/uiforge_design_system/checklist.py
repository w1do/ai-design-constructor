"""Авточек-лист качества компонентов и цикл повторной генерации."""

from collections.abc import Callable, Sequence
from typing import Annotated

from pydantic import Field

from .autofix import REQUIRED_CHECK_STATES, AutofixAction, autofix_spec
from .categories import COMPONENT_CATEGORIES, category_of
from .models import (
    ComponentName,
    ComponentSpec,
    DesignSystemSpec,
    PlainText,
    StateName,
    StrictModel,
)

PASS_SCORE = 1.0
CHECK_NAMES: tuple[str, ...] = (
    "icon",
    "background_or_gradient",
    "shadow",
    "min_two_variants",
    "states",
    "animation",
)


class Defect(StrictModel):
    component: ComponentName
    check: str
    message: Annotated[PlainText, Field(min_length=1, max_length=500)]


class ComponentCheck(StrictModel):
    component: ComponentName
    score: Annotated[float, Field(ge=0, le=1)]
    passed: bool
    checks: dict[str, bool]
    defects: list[Defect] = Field(default_factory=list)
    needs_manual_work: bool = False


class ChecklistReport(StrictModel):
    components: list[ComponentCheck]
    score: Annotated[float, Field(ge=0, le=1)]
    passed: bool
    pass_score: Annotated[float, Field(ge=0, le=1)] = PASS_SCORE
    missing_categories: list[str] = Field(default_factory=list)
    autofixed: list[AutofixAction] = Field(default_factory=list)


Regenerator = Callable[[DesignSystemSpec, list[Defect]], DesignSystemSpec]


def _has_icon(component: ComponentSpec) -> bool:
    if component.visual is not None and component.visual.icon is not None:
        return True
    return any(asset.type == "icon" for asset in component.assets)


def _has_background_or_gradient(component: ComponentSpec) -> bool:
    if component.visual is not None and component.visual.background is not None:
        background = component.visual.background
        if isinstance(background, str):
            return bool(background.strip())
        return True
    return any(asset.type in {"background", "gradient"} for asset in component.assets)


def _has_shadow(component: ComponentSpec) -> bool:
    if component.visual is None or component.visual.shadow is None:
        return False
    return bool(component.visual.shadow.strip())


def _missing_states(component: ComponentSpec) -> list[StateName]:
    return [state for state in REQUIRED_CHECK_STATES if state not in component.states]


def _has_animation(component: ComponentSpec) -> bool:
    return component.visual is not None and component.visual.animation != "none"


def _check_component(component: ComponentSpec, pass_score: float) -> ComponentCheck:
    missing_states = _missing_states(component)
    results = {
        "icon": _has_icon(component),
        "background_or_gradient": _has_background_or_gradient(component),
        "shadow": _has_shadow(component),
        "min_two_variants": len(component.variants) >= 2,
        "states": not missing_states,
        "animation": _has_animation(component),
    }
    messages = {
        "icon": "Не задана иконка компонента",
        "background_or_gradient": "Не задан фон или градиент",
        "shadow": "Не задана тень",
        "min_two_variants": "Нужно минимум два варианта",
        "states": "Не хватает состояний: " + ", ".join(missing_states),
        "animation": "Не задана анимация",
    }
    defects = [
        Defect(component=component.name, check=name, message=messages[name])
        for name in CHECK_NAMES
        if not results[name]
    ]
    score = sum(1 for ok in results.values() if ok) / len(CHECK_NAMES)
    return ComponentCheck(
        component=component.name,
        score=score,
        passed=score >= pass_score,
        checks=results,
        defects=defects,
    )


def category_coverage(spec: DesignSystemSpec) -> list[str]:
    """Вернуть категории из COMPONENT_CATEGORIES, которые не покрыты компонентами спеки."""
    covered = {category_of(component.name) for component in spec.components}
    return [category for category in COMPONENT_CATEGORIES if category not in covered]


def run_checklist(spec: DesignSystemSpec, pass_score: float = PASS_SCORE) -> ChecklistReport:
    """Проверить каждый компонент спеки по шести правилам премиального визуала."""
    if not 0.0 <= pass_score <= 1.0:
        raise ValueError("Порог pass_score должен быть от 0 до 1")
    checks = [_check_component(component, pass_score) for component in spec.components]
    overall = sum(item.score for item in checks) / len(checks) if checks else 0.0
    return ChecklistReport(
        components=checks,
        score=overall,
        passed=bool(checks) and all(item.passed for item in checks),
        pass_score=pass_score,
        missing_categories=category_coverage(spec),
    )


def build_defect_list(report: ChecklistReport) -> list[Defect]:
    """Собрать плоский список дефектов по всем компонентам отчёта."""
    return [defect for item in report.components for defect in item.defects]


def defect_prompt_block(defects: Sequence[Defect]) -> str:
    """Сформировать текстовый блок дефектов для промта повторной генерации."""
    if not defects:
        return "Дефектов авточек-листа нет."
    lines = ["Дефекты авточек-листа — исправь их в повторной генерации:"]
    for defect in defects:
        lines.append(f"- {defect.component} [{defect.check}]: {defect.message}")
    return "\n".join(lines)


def regeneration_loop(
    spec: DesignSystemSpec,
    regenerate: Regenerator,
    max_iterations: int = 3,
    pass_score: float = PASS_SCORE,
) -> tuple[DesignSystemSpec, ChecklistReport]:
    """Повторно генерировать спеку, пока она не пройдёт чек-лист, и вернуть лучший вариант.

    Лучший вариант выбирается по общему скорингу; при равенстве предпочтение
    отдаётся варианту, прошедшему проверку. Если после исчерпания лимита
    компоненты так и не прошли проверку, они помечаются ``needs_manual_work``.
    """
    if max_iterations < 0:
        raise ValueError("max_iterations не может быть отрицательным")
    best_spec = spec
    best_report = run_checklist(spec, pass_score=pass_score)
    iterations = 0
    while not best_report.passed and iterations < max_iterations:
        defects = build_defect_list(best_report)
        candidate = regenerate(best_spec, defects)
        candidate_report = run_checklist(candidate, pass_score=pass_score)
        iterations += 1
        if candidate_report.score > best_report.score or (
            candidate_report.passed and not best_report.passed
        ):
            best_spec = candidate
            best_report = candidate_report
    if not best_report.passed:
        updated = [
            item.model_copy(update={"needs_manual_work": True}) if not item.passed else item
            for item in best_report.components
        ]
        best_report = best_report.model_copy(update={"components": updated})
    return best_spec, best_report


__all__ = [
    "CHECK_NAMES",
    "PASS_SCORE",
    "REQUIRED_CHECK_STATES",
    "AutofixAction",
    "ChecklistReport",
    "ComponentCheck",
    "Defect",
    "Regenerator",
    "autofix_spec",
    "build_defect_list",
    "category_coverage",
    "defect_prompt_block",
    "regeneration_loop",
    "run_checklist",
]
