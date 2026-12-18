"""Категории компонентов UI Forge.

Двенадцать категорий покрывают все допустимые компоненты из ``ComponentName``.
Hero отнесён к категории Cards: это крупный визуальный блок первого экрана,
отдельной категории для него в утверждённом списке двенадцати нет.
"""

from .models import ComponentName

COMPONENT_CATEGORIES: dict[str, list[ComponentName]] = {
    "Buttons": ["Button"],
    "Inputs": ["Input", "Select", "Switch"],
    "Forms": ["Form"],
    "Cards": ["Card", "PricingCards", "FeatureGrid", "Hero"],
    "Badges": ["Badge"],
    "Navigation": ["Navbar", "Footer"],
    "Modals": ["Modal", "Toast"],
    "Dropdowns": ["Dropdown", "Accordion"],
    "Tabs": ["Tabs"],
    "Tables": ["Table"],
    "Tooltips": ["Tooltip"],
    "Avatars": ["Avatar"],
}


def category_of(component: str) -> str:
    """Вернуть категорию компонента или поднять ValueError для неизвестного имени."""
    for category, members in COMPONENT_CATEGORIES.items():
        if component in members:
            return category
    raise ValueError(f"Компонент {component} не относится ни к одной категории")
