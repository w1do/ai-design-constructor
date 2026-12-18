import copy
from typing import Any

import pytest

from uiforge_design_system import (
    DesignSystemSpec,
    SpecIssue,
    apply_patch,
    validate_spec,
)


def test_all_presets_validate(catalog: Any) -> None:
    for preset in catalog.presets:
        result = validate_spec(preset)
        assert result.ok
        assert result.spec is not None
        assert len(result.spec.components) >= 12


def test_unknown_key_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["tokens"]["colors"]["light"]["accent"] = "#ffffff"
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert not result.ok
    assert any(issue.code == "unknown_key" for issue in result.errors)
    assert any(issue.path == "tokens.colors.light.accent" for issue in result.errors)


def test_invalid_color_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["tokens"]["colors"]["dark"]["primary"] = "not-a-color"
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.path == "tokens.colors.dark.primary" for issue in result.errors)


def test_low_contrast_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["tokens"]["colors"]["dark"]["text_secondary"] = "#14141f"
    result = validate_spec(spec_payload)
    assert result.spec is None
    contrast_issues = [issue for issue in result.errors if issue.code == "contrast"]
    assert contrast_issues
    assert any(issue.path == "tokens.colors.dark.text_secondary" for issue in contrast_issues)


def test_too_few_components_rejected(spec_payload: dict[str, Any]) -> None:
    kept = [component["name"] for component in spec_payload["components"][:11]]
    spec_payload["components"] = spec_payload["components"][:11]
    spec_payload["page_composition"]["sections"] = [
        section
        for section in spec_payload["page_composition"]["sections"]
        if section["component"] in kept
    ]
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.code == "too_few_components" for issue in result.errors)


def test_duplicate_component_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["components"].append(copy.deepcopy(spec_payload["components"][0]))
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.code == "duplicate_component" for issue in result.errors)


def test_missing_state_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["components"][0]["states"].remove("error")
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.path == "components.0.states" for issue in result.errors)


def test_unknown_variant_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["components"][0]["variants"] = ["primary", "neon"]
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.path == "components.0.variants" for issue in result.errors)


def test_unknown_token_reference_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["components"][0]["tokens"].append("colors.dark.neon")
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.code == "unknown_token" for issue in result.errors)


def test_unknown_section_variant_rejected(spec_payload: dict[str, Any]) -> None:
    for section in spec_payload["page_composition"]["sections"]:
        if section["component"] == "Button":
            section["variant"] = "neon"
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.code == "unknown_variant" for issue in result.errors)


def test_duplicate_section_order_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["page_composition"]["sections"][1]["order"] = 0
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.code == "duplicate_section_order" for issue in result.errors)


def test_too_few_demo_components_rejected(spec_payload: dict[str, Any]) -> None:
    spec_payload["page_composition"]["sections"] = spec_payload["page_composition"]["sections"][:9]
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.code == "too_few_demo_components" for issue in result.errors)


def analysis_payload() -> dict[str, Any]:
    return {
        "palette": [{"color": "#000000", "share": 1.0}],
        "background": "#000000",
        "primary": "#ffffff",
        "text": "#ffffff",
        "typography": {
            "style": "sans",
            "heading_scale": 1.25,
            "heading_weight": 700,
            "body_line_height": 1.5,
        },
        "shapes": {"radius": "rounded", "elevation": "subtle", "borders": "hairline"},
        "density": "comfortable",
        "animations": [],
    }


def test_reference_analysis_required_with_count(spec_payload: dict[str, Any]) -> None:
    spec_payload["references_summary"] = {"count": 2, "analysis": None, "conflicts": []}
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.code == "missing_reference_analysis" for issue in result.errors)


def test_reference_analysis_allowed_with_count(spec_payload: dict[str, Any]) -> None:
    spec_payload["references_summary"] = {
        "count": 2,
        "analysis": analysis_payload(),
        "conflicts": [],
    }
    result = validate_spec(spec_payload)
    assert result.ok


def test_reference_analysis_rejected_without_count(spec_payload: dict[str, Any]) -> None:
    spec_payload["references_summary"] = {
        "count": 0,
        "analysis": analysis_payload(),
        "conflicts": [],
    }
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(issue.code == "unexpected_reference_analysis" for issue in result.errors)


def test_validation_returns_no_partial_spec(spec_payload: dict[str, Any]) -> None:
    spec_payload["tokens"]["colors"]["light"]["primary"] = "bad"
    spec_payload["tokens"]["colors"]["dark"]["background"] = "worse"
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert len(result.errors) >= 2
    assert all(isinstance(issue, SpecIssue) for issue in result.errors)
    assert all(issue.path for issue in result.errors)
    assert all(issue.code for issue in result.errors)
    assert all(issue.message for issue in result.errors)


def test_component_min_contrast_below_accessibility(spec_payload: dict[str, Any]) -> None:
    spec_payload["accessibility"]["min_contrast"] = 7.0
    result = validate_spec(spec_payload)
    assert result.spec is None
    assert any(
        issue.code == "contrast" and issue.path.endswith(".a11y.min_contrast")
        for issue in result.errors
    )


def test_apply_patch_rejects_invalid_color(base_spec: DesignSystemSpec) -> None:
    patch = [
        {
            "op": "replace",
            "path": "/tokens/colors/dark/primary",
            "value": "not-a-color",
        }
    ]
    result = apply_patch(base_spec, patch)
    assert not result.applied
    assert result.spec is base_spec
    assert result.errors
    assert validate_spec(result.spec).ok


def test_apply_patch_rejects_contrast_regression(base_spec: DesignSystemSpec) -> None:
    patch = [
        {
            "op": "replace",
            "path": "/tokens/colors/dark/background",
            "value": "#f5f5fa",
        }
    ]
    result = apply_patch(base_spec, patch)
    assert not result.applied
    assert result.spec is base_spec
    assert any(issue.code == "contrast" for issue in result.errors)
    assert result.spec.tokens.colors.dark.background == "#0b0b12"


def test_apply_patch_rejects_missing_field(base_spec: DesignSystemSpec) -> None:
    patch = [{"op": "remove", "path": "/tokens/colors/light/primary"}]
    result = apply_patch(base_spec, patch)
    assert not result.applied
    assert result.spec is base_spec
    assert any(issue.path == "tokens.colors.light.primary" for issue in result.errors)


def test_apply_patch_rejects_broken_operation(base_spec: DesignSystemSpec) -> None:
    result = apply_patch(base_spec, [{"op": "add"}])
    assert not result.applied
    assert result.spec is base_spec
    assert result.errors[0].code == "invalid_patch"


def test_apply_patch_applies_valid_patch(base_spec: DesignSystemSpec) -> None:
    patch = [
        {"op": "replace", "path": "/tokens/radii/lg", "value": "15px"},
        {"op": "replace", "path": "/tokens/colors/dark/primary", "value": "#5b3dff"},
    ]
    result = apply_patch(base_spec, patch)
    assert result.applied
    assert not result.errors
    assert result.spec is not base_spec
    assert result.spec.tokens.radii.lg == "15px"
    assert result.spec.tokens.colors.dark.primary == "#5b3dff"
    assert validate_spec(result.spec).ok


def test_apply_patch_accepts_jsonpatch_instance(base_spec: DesignSystemSpec) -> None:
    import jsonpatch

    patch = jsonpatch.JsonPatch([{"op": "replace", "path": "/tokens/radii/md", "value": "13px"}])
    result = apply_patch(base_spec, patch)
    assert result.applied
    assert result.spec.tokens.radii.md == "13px"


@pytest.mark.parametrize(
    "payload",
    [
        ["not", "a", "mapping"],
        "not a mapping",
    ],
)
def test_validate_spec_rejects_non_mapping(payload: Any) -> None:
    result = validate_spec(payload)
    assert result.spec is None
    assert result.errors[0].code == "invalid_payload"
