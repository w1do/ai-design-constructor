import copy
from typing import Any

import pytest

from uiforge_design_system import AssetRef, ComponentVisual, validate_spec


def strip_asset_fields(payload: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(payload)
    for component in result["components"]:
        component.pop("assets", None)
        component.pop("visual", None)
        component["states"] = [state for state in component["states"] if state != "active"]
    return result


def full_visual_payload() -> dict[str, Any]:
    return {
        "icon": {
            "id": "icon-spark",
            "url": "https://cdn.example.com/icons/spark.svg",
            "source": "media-assets",
            "type": "icon",
            "alt": "Искра",
        },
        "background": "linear-gradient(135deg, #713CFF, #A855F7)",
        "shadow": "0 12px 32px rgba(113, 60, 255, 0.35)",
        "blur": True,
        "animation": "hover-lift",
        "typography_accent": "primary",
    }


def test_legacy_spec_without_assets_validates(spec_payload: dict[str, Any]) -> None:
    legacy = strip_asset_fields(spec_payload)
    assert all("assets" not in item and "visual" not in item for item in legacy["components"])
    result = validate_spec(legacy)
    assert result.ok
    assert result.spec is not None
    for component in result.spec.components:
        assert component.assets == []
        assert component.visual is None
    dumped = result.spec.model_dump(mode="json")
    assert all("assets" in item and "visual" in item for item in dumped["components"])


def test_assets_and_visual_roundtrip(spec_payload: dict[str, Any]) -> None:
    payload = copy.deepcopy(spec_payload)
    component = payload["components"][0]
    component["assets"] = [
        {
            "id": "icon-spark",
            "url": "https://cdn.example.com/icons/spark.svg",
            "source": "media-assets",
            "type": "icon",
        },
        {
            "id": "gradient-fallback",
            "url": None,
            "source": "builtin",
            "type": "gradient",
            "fallback_reason": "MCP media assets недоступен",
        },
    ]
    component["visual"] = full_visual_payload()
    component["states"] = ["hover", "active", "focus", "disabled", "loading", "error"]
    result = validate_spec(payload)
    assert result.ok
    assert result.spec is not None
    parsed = result.spec.components[0]
    assert [asset.id for asset in parsed.assets] == ["icon-spark", "gradient-fallback"]
    assert parsed.assets[1].url is None
    assert parsed.assets[1].fallback_reason == "MCP media assets недоступен"
    assert parsed.visual is not None
    assert isinstance(parsed.visual.icon, AssetRef)
    assert parsed.visual.background == "linear-gradient(135deg, #713CFF, #A855F7)"
    assert parsed.visual.animation == "hover-lift"
    roundtrip = validate_spec(result.spec.model_dump(mode="json"))
    assert roundtrip.ok


def test_visual_background_accepts_asset_ref(spec_payload: dict[str, Any]) -> None:
    payload = copy.deepcopy(spec_payload)
    component = payload["components"][0]
    component["visual"] = {
        "background": {
            "id": "bg-grid",
            "url": "https://cdn.example.com/bg/grid.webp",
            "source": "fallback",
            "type": "background",
        }
    }
    result = validate_spec(payload)
    assert result.ok
    assert result.spec is not None
    visual = result.spec.components[0].visual
    assert isinstance(visual, ComponentVisual)
    assert isinstance(visual.background, AssetRef)
    assert visual.animation == "none"
    assert visual.blur is False


@pytest.mark.parametrize(
    "visual",
    [
        {"shadow": "0 4px 12px #000", "glow": True},
        {"animation": "boomerang"},
    ],
)
def test_visual_rejects_unknown_fields_or_values(
    spec_payload: dict[str, Any], visual: dict[str, Any]
) -> None:
    payload = copy.deepcopy(spec_payload)
    payload["components"][0]["visual"] = visual
    result = validate_spec(payload)
    assert result.spec is None
    assert result.errors


@pytest.mark.parametrize(
    "asset",
    [
        {"id": "x", "source": "cdn", "type": "icon"},
        {"id": "x", "source": "builtin", "type": "video"},
        {"id": "x", "source": "builtin", "type": "icon", "size": 32},
    ],
)
def test_asset_ref_rejects_unknown_fields_or_values(
    spec_payload: dict[str, Any], asset: dict[str, Any]
) -> None:
    payload = copy.deepcopy(spec_payload)
    payload["components"][0]["assets"] = [asset]
    result = validate_spec(payload)
    assert result.spec is None
    assert result.errors


def test_new_components_and_active_state_validate(spec_payload: dict[str, Any]) -> None:
    payload = copy.deepcopy(spec_payload)
    template = copy.deepcopy(payload["components"][0])
    existing = {component["name"] for component in payload["components"]}
    for name, variants in (
        ("Form", ["stacked", "inline"]),
        ("Dropdown", ["default", "mega"]),
        ("Tooltip", ["dark", "light"]),
        ("Avatar", ["image", "initials"]),
    ):
        if name in existing:
            continue
        component = copy.deepcopy(template)
        component["name"] = name
        component["variants"] = variants
        component["states"] = ["hover", "active", "focus", "disabled", "loading", "error"]
        payload["components"].append(component)
    result = validate_spec(payload)
    assert result.ok
    assert result.spec is not None
    names = {component.name for component in result.spec.components}
    assert {"Form", "Dropdown", "Tooltip", "Avatar"} <= names
    form = next(component for component in result.spec.components if component.name == "Form")
    assert set(form.states) == {"hover", "active", "focus", "disabled", "loading", "error"}
