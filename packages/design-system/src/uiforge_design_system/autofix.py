"""Детерминированный автофикс механически исправимых дефектов чек-листа."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from .categories import category_of
from .models import (
    AssetRef,
    ComponentName,
    ComponentSpec,
    ComponentVisual,
    DesignSystemSpec,
    PlainText,
    StateName,
    StrictModel,
)
from .validation import validate_spec
from .visual_defaults import (
    CATEGORY_ANIMATIONS,
    CATEGORY_BLUR,
    CATEGORY_TYPOGRAPHY,
    background_for,
    ensure_variants,
    gradient_ref,
    icon_ref,
    shadow_for,
)

REQUIRED_CHECK_STATES: tuple[StateName, ...] = ("hover", "active", "focus", "disabled")
CHECK_ORDER: tuple[str, ...] = (
    "icon",
    "background_or_gradient",
    "shadow",
    "min_two_variants",
    "states",
    "animation",
)


class AutofixAction(StrictModel):
    component: ComponentName
    check: Annotated[PlainText, Field(min_length=1, max_length=64)]
    action: Annotated[PlainText, Field(min_length=1, max_length=500)]


def _background_missing(value: AssetRef | str | None) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    return False


def _autofix_component(
    spec: DesignSystemSpec,
    component: ComponentSpec,
) -> tuple[ComponentSpec, list[AutofixAction]]:
    category = category_of(component.name)
    updates: dict[str, Any] = {}
    notes: dict[str, list[str]] = {}

    missing_states = [state for state in REQUIRED_CHECK_STATES if state not in component.states]
    if missing_states:
        updates["states"] = [*component.states, *missing_states]
        notes.setdefault("states", []).append("добавлены состояния: " + ", ".join(missing_states))

    variants = ensure_variants(component)
    if len(variants) > len(component.variants):
        added = variants[len(component.variants) :]
        updates["variants"] = variants
        notes.setdefault("min_two_variants", []).append("добавлены варианты: " + ", ".join(added))

    original_visual = component.visual
    visual = original_visual or ComponentVisual()
    visual_updates: dict[str, Any] = {}
    assets = list(component.assets)

    if visual.icon is None:
        existing_icon = next((asset for asset in assets if asset.type == "icon"), None)
        if existing_icon is not None:
            visual_updates["icon"] = existing_icon
            notes.setdefault("icon", []).append(f"иконка {existing_icon.id} взята из assets")
        else:
            icon = icon_ref(component.name)
            assets.append(icon)
            visual_updates["icon"] = icon
            notes.setdefault("icon", []).append(f"добавлена иконка {icon.id}")
    if not any(asset.type == "icon" for asset in assets):
        icon_value = visual_updates.get("icon", visual.icon)
        if not isinstance(icon_value, AssetRef):
            icon_value = icon_ref(component.name)
        assets.append(icon_value)
        notes.setdefault("icon", []).append(f"добавлен фолбэк-ассет иконки {icon_value.id}")

    if _background_missing(visual.background):
        visual_updates["background"] = background_for(spec, category)
        notes.setdefault("background_or_gradient", []).append(f"добавлен фон категории {category}")
    if not any(asset.type in {"background", "gradient"} for asset in assets):
        gradient = gradient_ref(component.name)
        assets.append(gradient)
        notes.setdefault("background_or_gradient", []).append(
            f"добавлен фолбэк-градиент {gradient.id}"
        )

    if visual.shadow is None or not visual.shadow.strip():
        visual_updates["shadow"] = shadow_for(spec, category)
        notes.setdefault("shadow", []).append(f"добавлена тень категории {category}")

    if visual.animation == "none":
        animation = CATEGORY_ANIMATIONS[category]
        visual_updates["animation"] = animation
        notes.setdefault("animation", []).append(f"добавлена анимация {animation}")

    if original_visual is None:
        visual_updates["blur"] = CATEGORY_BLUR[category]
        visual_updates["typography_accent"] = CATEGORY_TYPOGRAPHY[category]

    if original_visual is None or visual_updates:
        visual = visual.model_copy(update=visual_updates)
        updates["visual"] = visual
    if len(assets) != len(component.assets):
        updates["assets"] = assets

    actions = [
        AutofixAction(
            component=component.name,
            check=check,
            action="; ".join(notes[check]),
        )
        for check in CHECK_ORDER
        if check in notes
    ]
    if not updates:
        return component, actions
    return component.model_copy(update=updates), actions


def autofix_spec_actions(
    spec: DesignSystemSpec,
) -> tuple[DesignSystemSpec, list[AutofixAction]]:
    """Исправить механически исправимые дефекты и вернуть спеку со списком действий."""
    components: list[ComponentSpec] = []
    actions: list[AutofixAction] = []
    for component in spec.components:
        fixed, component_actions = _autofix_component(spec, component)
        components.append(fixed)
        actions.extend(component_actions)
    candidate = spec.model_copy(update={"components": components})
    result = validate_spec(candidate)
    if result.spec is None:
        details = "; ".join(f"{issue.path}: {issue.message}" for issue in result.errors)
        raise ValueError(f"Спека после автофикса невалидна: {details}")
    return result.spec, actions


def autofix_spec(spec: DesignSystemSpec) -> tuple[DesignSystemSpec, list[str]]:
    """Исправить механически исправимые дефекты; вернуть спеку и описания правок."""
    fixed, actions = autofix_spec_actions(spec)
    applied = [f"{item.component} [{item.check}]: {item.action}" for item in actions]
    return fixed, applied


__all__ = [
    "AutofixAction",
    "CHECK_ORDER",
    "REQUIRED_CHECK_STATES",
    "autofix_spec",
    "autofix_spec_actions",
]
