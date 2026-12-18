from collections import Counter

import pytest

from uiforge_design_system import COMPONENT_CATEGORIES, COMPONENT_VARIANTS, category_of
from uiforge_design_system.models import ComponentName

EXPECTED_CATEGORIES = [
    "Buttons",
    "Inputs",
    "Forms",
    "Cards",
    "Badges",
    "Navigation",
    "Modals",
    "Dropdowns",
    "Tabs",
    "Tables",
    "Tooltips",
    "Avatars",
]

EXPECTED_MEMBERS = {
    "Buttons": {"Button"},
    "Inputs": {"Input", "Select", "Switch"},
    "Forms": {"Form"},
    "Cards": {"Card", "PricingCards", "FeatureGrid", "Hero"},
    "Badges": {"Badge"},
    "Navigation": {"Navbar", "Footer"},
    "Modals": {"Modal", "Toast"},
    "Dropdowns": {"Dropdown", "Accordion"},
    "Tabs": {"Tabs"},
    "Tables": {"Table"},
    "Tooltips": {"Tooltip"},
    "Avatars": {"Avatar"},
}


def test_component_categories_has_twelve_categories() -> None:
    assert list(COMPONENT_CATEGORIES) == EXPECTED_CATEGORIES
    assert all(COMPONENT_CATEGORIES.values())


def test_component_categories_mapping() -> None:
    for category, expected in EXPECTED_MEMBERS.items():
        assert set(COMPONENT_CATEGORIES[category]) == expected


def test_every_component_belongs_to_exactly_one_category() -> None:
    counts = Counter(
        component for members in COMPONENT_CATEGORIES.values() for component in members
    )
    assert set(counts) == set(COMPONENT_VARIANTS)
    assert all(count == 1 for count in counts.values())


@pytest.mark.parametrize(
    ("component", "category"),
    [
        ("Button", "Buttons"),
        ("Switch", "Inputs"),
        ("Form", "Forms"),
        ("Hero", "Cards"),
        ("PricingCards", "Cards"),
        ("FeatureGrid", "Cards"),
        ("Accordion", "Dropdowns"),
        ("Toast", "Modals"),
        ("Footer", "Navigation"),
        ("Tooltip", "Tooltips"),
        ("Avatar", "Avatars"),
    ],
)
def test_category_of(component: str, category: str) -> None:
    assert category_of(component) == category


def test_category_of_unknown_component_raises() -> None:
    with pytest.raises(ValueError):
        category_of("Unknown")


@pytest.mark.parametrize("name", ["Form", "Dropdown", "Tooltip", "Avatar"])
def test_new_components_have_at_least_two_variants(name: ComponentName) -> None:
    assert len(COMPONENT_VARIANTS[name]) >= 2
