"""Категорийные визуальные дефолты и общие помощники премиального визуала."""

from __future__ import annotations

from .categories import category_of
from .colors import css_color_with_alpha
from .models import (
    COMPONENT_VARIANTS,
    AssetRef,
    ColorScheme,
    ComponentName,
    ComponentSpec,
    ComponentVisual,
    DesignSystemSpec,
    VisualAnimation,
)

CATEGORY_ANIMATIONS: dict[str, VisualAnimation] = {
    "Buttons": "3d-press",
    "Inputs": "fade-in",
    "Forms": "fade-in",
    "Cards": "hover-lift",
    "Badges": "pulse",
    "Navigation": "fade-in",
    "Modals": "scale-pop",
    "Dropdowns": "fade-in",
    "Tabs": "fade-in",
    "Tables": "fade-in",
    "Tooltips": "fade-in",
    "Avatars": "hover-lift",
}
CATEGORY_BLUR: dict[str, bool] = {
    "Buttons": False,
    "Inputs": False,
    "Forms": False,
    "Cards": True,
    "Badges": False,
    "Navigation": True,
    "Modals": True,
    "Dropdowns": True,
    "Tabs": False,
    "Tables": False,
    "Tooltips": False,
    "Avatars": False,
}
CATEGORY_TYPOGRAPHY: dict[str, str] = {
    "Buttons": "Inter 600, контраст текста к градиенту не ниже min_contrast",
    "Inputs": "Inter 400 базовый текст, label 500",
    "Forms": "Inter 600 у заголовка формы, 400 у подсказок",
    "Cards": "заголовок 600 с градиентным акцентом primary через background-clip:text",
    "Badges": "Inter 600, uppercase-подпись с увеличенным letter-spacing",
    "Navigation": "Inter 500 пункты, 600 активный пункт",
    "Modals": "заголовок Inter 600, градиентный акцент только в иконке-бейдже",
    "Dropdowns": "Inter 500 пункты, 600 выбранный пункт",
    "Tabs": "Inter 600 активная вкладка, 400 остальные",
    "Tables": "Inter 600 заголовки столбцов, 400 ячейки, табличные цифры",
    "Tooltips": "Inter 400 12–13px, высокий контраст к поверхности",
    "Avatars": "инициалы Inter 600 на градиенте primary → secondary",
}
COMPONENT_ICONS: dict[ComponentName, tuple[str, str]] = {
    "Button": ("arrow-right", "Действие"),
    "Input": ("search", "Поиск"),
    "Select": ("chevron-down", "Раскрыть список"),
    "Switch": ("toggle-left", "Переключатель"),
    "Card": ("sparkles", "Искры"),
    "Badge": ("check-circle", "Готово"),
    "Navbar": ("menu", "Меню"),
    "Hero": ("sparkles", "Первый экран"),
    "FeatureGrid": ("layout-grid", "Сетка возможностей"),
    "PricingCards": ("credit-card", "Тариф"),
    "Accordion": ("chevron-down", "Раскрыть раздел"),
    "Modal": ("x", "Закрыть"),
    "Tabs": ("layout-grid", "Вкладки"),
    "Table": ("arrow-up-down", "Сортировка"),
    "Toast": ("bell", "Уведомление"),
    "Footer": ("link", "Ссылка"),
    "Form": ("shield-check", "Защищённая отправка"),
    "Dropdown": ("chevron-down", "Раскрыть меню"),
    "Tooltip": ("info", "Подсказка"),
    "Avatar": ("user", "Пользователь"),
}


def default_scheme(spec: DesignSystemSpec) -> ColorScheme:
    if spec.meta.default_theme == "dark":
        return spec.tokens.colors.dark
    return spec.tokens.colors.light


def shadow_value(spec: DesignSystemSpec, name: str) -> str:
    shadows = spec.tokens.shadows
    shadow = {
        "sm": shadows.sm,
        "md": shadows.md,
        "lg": shadows.lg,
        "xl": shadows.xl,
        "glow": shadows.glow,
    }[name]
    if shadow is None:
        shadow = shadows.xl
    color = css_color_with_alpha(shadow.color, shadow.opacity)
    return f"{shadow.offset_x} {shadow.offset_y} {shadow.blur} {shadow.spread} {color}"


def background_for(spec: DesignSystemSpec, category: str) -> str:
    scheme = default_scheme(spec)
    primary = scheme.primary
    secondary = scheme.secondary
    if category == "Buttons":
        return f"linear-gradient(135deg, {primary}, {scheme.primary_hover})"
    if category == "Inputs":
        return f"surface {scheme.surface} с границей {scheme.border}"
    if category == "Forms":
        return (
            f"surface {scheme.surface} на фоне {scheme.background}, без градиентной заливки полей"
        )
    if category == "Cards":
        glow = css_color_with_alpha(primary, 0.28)
        return (
            f"radial-gradient(120% 80% at 100% 0%, {glow}, transparent 60%), "
            f"{scheme.surface_elevated}"
        )
    if category == "Badges":
        start = css_color_with_alpha(primary, 0.28)
        end = css_color_with_alpha(secondary, 0.14)
        return f"linear-gradient(135deg, {start}, {end}), {scheme.surface_elevated}"
    if category == "Navigation":
        top = css_color_with_alpha(scheme.background, 0.72)
        return f"linear-gradient(180deg, {top}, {top}), {scheme.background}"
    if category == "Modals":
        glow = css_color_with_alpha(primary, 0.32)
        return (
            f"radial-gradient(120% 90% at 100% 0%, {glow}, transparent 60%), "
            f"{scheme.surface_elevated}"
        )
    if category == "Dropdowns":
        return f"surface {scheme.surface_elevated} с границей {scheme.border}"
    if category == "Tabs":
        start = css_color_with_alpha(primary, 0.24)
        end = css_color_with_alpha(secondary, 0.12)
        return f"linear-gradient(135deg, {start}, {end}), {scheme.surface}"
    if category == "Tables":
        return f"surface {scheme.surface}, шапка {scheme.surface_elevated}, без градиентов"
    if category == "Tooltips":
        return f"surface {scheme.surface_elevated} с границей {scheme.border}"
    if category == "Avatars":
        return f"conic-gradient({primary}, {secondary}, {primary}), {scheme.surface_elevated}"
    return f"surface {scheme.surface} с границей {scheme.border}"


def shadow_for(spec: DesignSystemSpec, category: str) -> str:
    scheme = default_scheme(spec)
    if category == "Buttons":
        inset = css_color_with_alpha(scheme.primary_foreground, 0.18)
        return f"inset 0 1px 0 {inset}, {shadow_value(spec, 'md')}, {shadow_value(spec, 'glow')}"
    if category in {"Inputs", "Forms", "Tables"}:
        return shadow_value(spec, "sm")
    if category == "Cards":
        return f"{shadow_value(spec, 'xl')}, {shadow_value(spec, 'glow')}"
    if category == "Badges":
        return shadow_value(spec, "glow")
    if category in {"Navigation", "Tabs", "Tooltips"}:
        return shadow_value(spec, "md")
    if category == "Modals":
        return f"{shadow_value(spec, 'xl')}, {shadow_value(spec, 'glow')}"
    if category == "Dropdowns":
        return shadow_value(spec, "lg")
    if category == "Avatars":
        return f"{shadow_value(spec, 'sm')}, {shadow_value(spec, 'glow')}"
    return shadow_value(spec, "md")


def icon_ref(component: ComponentName) -> AssetRef:
    icon_name, alt = COMPONENT_ICONS[component]
    return AssetRef(
        id=f"builtin-icon-{icon_name}",
        source="builtin",
        type="icon",
        alt=alt,
    )


def gradient_ref(component: ComponentName) -> AssetRef:
    return AssetRef(
        id=f"gradient-{component.lower()}",
        source="fallback",
        type="gradient",
        alt=f"Градиент компонента {component} из токенов пресета",
        fallback_reason="MCP media assets недоступен: градиент собран из токенов пресета",
    )


def ensure_variants(component: ComponentSpec) -> list[str]:
    variants = list(component.variants)
    if len(variants) < 2:
        for candidate in COMPONENT_VARIANTS[component.name]:
            if candidate not in variants:
                variants.append(candidate)
            if len(variants) >= 2:
                break
    return variants


def enrich_component(spec: DesignSystemSpec, component: ComponentSpec) -> ComponentSpec:
    category = category_of(component.name)
    icon = icon_ref(component.name)
    gradient = gradient_ref(component.name)
    visual = ComponentVisual(
        icon=icon,
        background=background_for(spec, category),
        shadow=shadow_for(spec, category),
        blur=CATEGORY_BLUR[category],
        animation=CATEGORY_ANIMATIONS[category],
        typography_accent=CATEGORY_TYPOGRAPHY[category],
    )
    states = list(dict.fromkeys([*component.states, "active"]))
    return component.model_copy(
        update={
            "variants": ensure_variants(component),
            "states": states,
            "assets": [icon, gradient],
            "visual": visual,
        }
    )


__all__ = [
    "CATEGORY_ANIMATIONS",
    "CATEGORY_BLUR",
    "CATEGORY_TYPOGRAPHY",
    "COMPONENT_ICONS",
    "background_for",
    "default_scheme",
    "enrich_component",
    "ensure_variants",
    "gradient_ref",
    "icon_ref",
    "shadow_for",
    "shadow_value",
]
