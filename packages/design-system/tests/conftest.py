import copy
from collections.abc import Callable
from typing import Any

import pytest

from uiforge_design_system import (
    DesignSystemSpec,
    PresetCatalog,
    validate_spec,
)


@pytest.fixture(scope="session")
def catalog() -> PresetCatalog:
    return PresetCatalog.load_default()


@pytest.fixture(scope="session")
def base_payload(catalog: PresetCatalog) -> dict[str, Any]:
    spec = catalog.find_by_name("SaaS Modern")
    assert spec is not None
    return spec.model_dump(mode="json")


@pytest.fixture
def spec_payload(base_payload: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(base_payload)


@pytest.fixture
def base_spec(base_payload: dict[str, Any]) -> DesignSystemSpec:
    result = validate_spec(base_payload)
    assert result.spec is not None
    return result.spec


@pytest.fixture
def trimmed_payload(base_payload: dict[str, Any]) -> dict[str, Any]:
    payload = copy.deepcopy(base_payload)
    kept = [component["name"] for component in payload["components"][:12]]
    payload["components"] = payload["components"][:12]
    sections = [
        section
        for section in payload["page_composition"]["sections"]
        if section["component"] in kept
    ]
    sections.sort(key=lambda section: section["order"])
    for index, section in enumerate(sections):
        section["order"] = index
    payload["page_composition"]["sections"] = sections
    for component in payload["components"]:
        if component["name"] == "Button":
            component["variants"] = ["primary", "secondary"]
        if component["name"] == "Card":
            component["variants"] = ["default", "elevated"]
    return payload


@pytest.fixture
def trimmed_spec(trimmed_payload: dict[str, Any]) -> DesignSystemSpec:
    result = validate_spec(trimmed_payload)
    assert result.spec is not None
    return result.spec


@pytest.fixture
def openspec_payload_factory() -> Callable[[dict[str, Any]], dict[str, Any]]:
    def build(spec_payload: dict[str, Any]) -> dict[str, Any]:
        colors = spec_payload["tokens"]["colors"]["dark"]
        components = spec_payload["components"]
        return {
            "visual": {
                "summary": "Тёмный минимализм с фиолетовыми акцентами.",
                "palette": [colors["background"], colors["primary"], colors["text_primary"]],
                "typography": "Контрастные заголовки и спокойный основной текст.",
                "shapes": "Скругления 12–16px, тонкие границы.",
                "density": "comfortable",
                "animations": ["fade-in", "slide-up"],
            },
            "components": [
                {
                    "name": component["name"],
                    "purpose": component["description"],
                    "variants": component["variants"],
                    "states": component["states"],
                    "accessibility": component["a11y"]["keyboard"],
                }
                for component in components
            ],
            "behavior": [
                {
                    "component": component["name"],
                    "summary": component["a11y"]["keyboard"],
                    "states": component["states"],
                }
                for component in components
            ],
            "accessibility": {
                "min_contrast": spec_payload["accessibility"]["min_contrast"],
                "focus_visible": True,
                "reduced_motion": True,
                "requirements": ["Контраст не ниже 4.5", "Видимый focus-visible"],
            },
            "page_composition": {
                "sections": copy.deepcopy(spec_payload["page_composition"]["sections"]),
                "rules": copy.deepcopy(spec_payload["page_composition"]["rules"]),
            },
            "conflicts": [],
            "json_spec": copy.deepcopy(spec_payload),
        }

    return build
