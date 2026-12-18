import copy
from typing import Any

from uiforge_design_system import (
    DesignSystemSpec,
    autofix_spec,
    run_checklist,
    validate_spec,
)


def without_active_and_single_variant(payload: dict[str, Any]) -> None:
    for component in payload["components"]:
        component["states"] = [state for state in component["states"] if state != "active"]
    first = payload["components"][0]
    first["variants"] = [first["variants"][0]]


def test_autofix_adds_active_and_second_variant(base_payload: dict[str, Any]) -> None:
    payload = copy.deepcopy(base_payload)
    without_active_and_single_variant(payload)
    validated = validate_spec(payload)
    assert validated.spec is not None

    fixed, applied = autofix_spec(validated.spec)

    assert isinstance(applied, list)
    assert applied and all(isinstance(item, str) for item in applied)
    assert any("states" in item and "active" in item for item in applied)
    assert any("min_two_variants" in item for item in applied)
    report = run_checklist(fixed)
    assert report.passed
    assert report.score == 1.0
    assert all(not component.defects for component in report.components)
    assert all("active" in component.states for component in fixed.components)
    assert all(len(component.variants) >= 2 for component in fixed.components)
    assert validate_spec(fixed).ok


def test_autofix_fills_visual_defaults_and_asset_fallbacks(
    base_payload: dict[str, Any],
) -> None:
    payload = copy.deepcopy(base_payload)
    for component in payload["components"]:
        component.pop("visual", None)
        component["assets"] = []
        component["states"] = [state for state in component["states"] if state != "active"]
    validated = validate_spec(payload)
    assert validated.spec is not None

    fixed, applied = autofix_spec(validated.spec)

    assert applied
    assert run_checklist(fixed).passed
    for component in fixed.components:
        assert component.visual is not None
        assert component.visual.icon is not None
        assert component.visual.background is not None
        assert component.visual.shadow
        assert component.visual.animation != "none"
        assert any(asset.type == "icon" for asset in component.assets)
        assert any(asset.type == "gradient" for asset in component.assets)
    assert validate_spec(fixed).ok


def test_autofix_preserves_llm_values(base_payload: dict[str, Any]) -> None:
    payload = copy.deepcopy(base_payload)
    button_payload = next(
        component for component in payload["components"] if component["name"] == "Button"
    )
    button_payload["visual"] = {
        "icon": {
            "id": "llm-icon",
            "url": "https://cdn.example.test/icon.svg",
            "source": "media-assets",
            "type": "icon",
            "alt": "Иконка LLM",
        },
        "background": "linear-gradient(135deg, #111111, #222222)",
        "shadow": "0 2px 8px rgba(0, 0, 0, 0.2)",
        "blur": True,
        "animation": "hover-glow",
        "typography_accent": "Акцент LLM",
    }
    button_payload["assets"] = [
        {
            "id": "llm-icon",
            "url": "https://cdn.example.test/icon.svg",
            "source": "media-assets",
            "type": "icon",
            "alt": "Иконка LLM",
        },
        {
            "id": "llm-bg",
            "url": "https://cdn.example.test/bg.webp",
            "source": "media-assets",
            "type": "background",
            "alt": "Фон LLM",
        },
    ]
    original_states = [state for state in button_payload["states"] if state != "active"]
    button_payload["states"] = list(original_states)
    button_payload["variants"] = ["primary"]
    validated = validate_spec(payload)
    assert validated.spec is not None

    fixed, _ = autofix_spec(validated.spec)

    button = next(component for component in fixed.components if component.name == "Button")
    assert button.visual is not None
    assert button.visual.icon is not None
    assert button.visual.icon.id == "llm-icon"
    assert button.visual.background == "linear-gradient(135deg, #111111, #222222)"
    assert button.visual.shadow == "0 2px 8px rgba(0, 0, 0, 0.2)"
    assert button.visual.blur is True
    assert button.visual.animation == "hover-glow"
    assert button.visual.typography_accent == "Акцент LLM"
    assert [asset.id for asset in button.assets] == ["llm-icon", "llm-bg"]
    assert button.variants[0] == "primary"
    assert len(button.variants) >= 2
    assert button.states[: len(original_states)] == original_states
    assert "active" in button.states
    assert validate_spec(fixed).ok


def test_autofix_is_noop_for_valid_premium_spec(base_spec: DesignSystemSpec) -> None:
    fixed, applied = autofix_spec(base_spec)
    assert applied == []
    assert fixed.model_dump(mode="json") == base_spec.model_dump(mode="json")
