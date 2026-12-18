import copy
import json
from typing import Any

import pytest

from uiforge_design_system import (
    AssetRef,
    ComponentVisual,
    DesignSystemSpec,
    build_export_package,
    check_export,
    validate_spec,
)
from uiforge_design_system.export.builder import _template_context
from uiforge_design_system.export.checks import astro_is_balanced, code_is_balanced
from uiforge_design_system.templating import TEMPLATES_DIR, build_template_env

NEW_COMPONENTS: dict[str, list[str]] = {
    "Form": ["stacked", "inline", "grid"],
    "Dropdown": ["default", "mega", "context"],
    "Tooltip": ["dark", "light", "accent"],
    "Avatar": ["image", "initials", "group"],
}


def full_payload(spec_payload: dict[str, Any]) -> dict[str, Any]:
    payload = copy.deepcopy(spec_payload)
    names = {component["name"] for component in payload["components"]}
    template = copy.deepcopy(payload["components"][0])
    for name, variants in NEW_COMPONENTS.items():
        if name in names:
            continue
        component = copy.deepcopy(template)
        component["name"] = name
        component["variants"] = variants
        payload["components"].append(component)
    return payload


def full_spec(spec_payload: dict[str, Any]) -> DesignSystemSpec:
    result = validate_spec(full_payload(spec_payload))
    assert result.spec is not None
    return result.spec


def full_visual() -> ComponentVisual:
    return ComponentVisual(
        icon=AssetRef(
            id="icon-spark",
            url="https://cdn.example.com/icons/spark.svg",
            source="media-assets",
            type="icon",
            alt="Искра",
        ),
        background="linear-gradient(135deg, #713CFF, #A855F7)",
        shadow="0 12px 32px rgba(113, 60, 255, 0.35)",
        blur=True,
        animation="border-sweep",
        typography_accent="primary",
    )


def visual_assets() -> list[AssetRef]:
    return [
        AssetRef(
            id="icon-extra",
            url="https://cdn.example.com/icons/extra.svg",
            source="media-assets",
            type="icon",
        ),
        AssetRef(
            id="bg-grid",
            url="https://cdn.example.com/bg/grid.webp",
            source="fallback",
            type="background",
        ),
    ]


def render_targets() -> tuple[tuple[str, str, Any], ...]:
    return (
        ("react", "tsx", code_is_balanced),
        ("astro", "astro", astro_is_balanced),
    )


def test_all_component_templates_render_with_and_without_visual_assets(
    spec_payload: dict[str, Any],
) -> None:
    spec = full_spec(spec_payload)
    package = build_export_package(spec)
    assert check_export(package).ok
    environment = build_template_env(autoescape=False)
    context = _template_context(spec)
    variants_list: list[tuple[ComponentVisual | None, list[AssetRef]]] = [
        (None, []),
        (full_visual(), visual_assets()),
        (None, visual_assets()),
    ]
    for component in spec.components:
        for target, extension, checker in render_targets():
            template = environment.get_template(
                f"{target}/components/{component.name}.{extension}.j2"
            )
            rendered_default = template.render(
                **context,
                variants=list(component.variants),
            )
            assert rendered_default.strip()
            assert checker(rendered_default)
            for visual, assets in variants_list:
                rendered = template.render(
                    **context,
                    variants=list(component.variants),
                    visual=visual,
                    assets=assets,
                )
                assert rendered.strip()
                assert checker(rendered)


def test_export_with_visual_and_assets_passes_checks(
    spec_payload: dict[str, Any],
) -> None:
    spec = full_spec(spec_payload)
    components = [
        component.model_copy(update={"visual": full_visual(), "assets": visual_assets()})
        for component in spec.components
    ]
    enriched = validate_spec(spec.model_copy(update={"components": components}))
    assert enriched.spec is not None
    package = build_export_package(enriched.spec)
    assert check_export(package).ok


def test_visual_values_reach_rendered_components(spec_payload: dict[str, Any]) -> None:
    spec = full_spec(spec_payload)
    context = _template_context(spec)
    environment = build_template_env(autoescape=False)
    button = next(component for component in spec.components if component.name == "Button")
    for target, extension, _ in render_targets():
        template = environment.get_template(f"{target}/components/Button.{extension}.j2")
        rendered = template.render(
            **context,
            variants=list(button.variants),
            visual=full_visual(),
            assets=[],
        )
        assert "linear-gradient(135deg, #713CFF, #A855F7)" in rendered
        assert "0 12px 32px rgba(113, 60, 255, 0.35)" in rendered
        assert "https://cdn.example.com/icons/spark.svg" in rendered
        assert "border-sweep" in rendered
        assert "text-primary" in rendered
        asset_icon = visual_assets()[0]
        asset_background = visual_assets()[1]
        rendered_assets = template.render(
            **context,
            variants=list(button.variants),
            visual=None,
            assets=[asset_icon, asset_background],
        )
        assert asset_icon.url is not None
        assert asset_background.url is not None
        assert asset_icon.url in rendered_assets
        assert asset_background.url in rendered_assets


def test_generated_components_have_premium_markers(spec_payload: dict[str, Any]) -> None:
    spec = full_spec(spec_payload)
    package = build_export_package(spec)
    markers = (
        "uiforge-surface",
        "uiforge-shadow",
        "data-animation",
        "hover:",
        "active:",
        "focus-visible:",
        "disabled:",
        "motion-safe:",
        "motion-reduce:",
    )
    for component in spec.components:
        react = package.files[f"react/components/{component.name}.tsx"]
        astro = package.files[f"astro/components/{component.name}.astro"]
        for marker in markers:
            assert marker in react, f"react/{component.name}: нет {marker}"
            assert marker in astro, f"astro/{component.name}: нет {marker}"
        assert "lucide-react" in react
        assert "<svg" in astro


def test_motion_files_and_styles_cover_reduced_motion() -> None:
    motion = (TEMPLATES_DIR / "react/lib/motion.tsx").read_text(encoding="utf-8")
    assert '"use client"' in motion
    assert "usePrefersReducedMotion" in motion
    assert "prefers-reduced-motion" in motion
    assert "matchMedia" in motion
    assert 'reducedMotion="user"' in motion
    assert 'import("gsap")' in motion
    assert "motion-reduce:" in motion
    astro_motion = (TEMPLATES_DIR / "astro/lib/motion.ts").read_text(encoding="utf-8")
    assert "prefers-reduced-motion" in astro_motion
    assert "motion-reduce" in astro_motion
    styles = (TEMPLATES_DIR / "base/styles.css.j2").read_text(encoding="utf-8")
    assert "prefers-reduced-motion: reduce" in styles
    assert "motion-safe:" in styles
    assert "motion-reduce:" in styles
    assert "uiforge-blur-layer" in styles
    assert "uiforge-3d-button" in styles
    assert "uiforge-border-sweep" in styles


@pytest.mark.parametrize(
    ("target", "extension"),
    [("react", "tsx"), ("astro", "astro")],
)
@pytest.mark.parametrize("component", ["Modal", "Dropdown", "Tooltip"])
def test_popup_templates_handle_escape_and_outside_click(
    target: str,
    extension: str,
    component: str,
) -> None:
    source = (TEMPLATES_DIR / target / "components" / f"{component}.{extension}.j2").read_text(
        encoding="utf-8"
    )
    assert "Escape" in source
    if component == "Modal" and target == "react":
        assert "onMouseDown" in source
    elif component == "Modal":
        assert 'dialog.addEventListener("click"' in source
    else:
        assert 'addEventListener("mousedown"' in source
    if component == "Dropdown":
        assert "ArrowDown" in source
        assert "ArrowUp" in source
        assert "Escape" in source
        assert 'role="menu"' in source


def test_dropdown_tabs_and_modal_keyboard_markers() -> None:
    for target, extension in (("react", "tsx"), ("astro", "astro")):
        dropdown = (TEMPLATES_DIR / target / "components" / f"Dropdown.{extension}.j2").read_text(
            encoding="utf-8"
        )
        assert "Home" in dropdown
        assert "End" in dropdown
        assert "aria-expanded" in dropdown
        tabs = (TEMPLATES_DIR / target / "components" / f"Tabs.{extension}.j2").read_text(
            encoding="utf-8"
        )
        assert "ArrowRight" in tabs
        assert "ArrowLeft" in tabs
        assert 'role="tablist"' in tabs
        tooltip = (TEMPLATES_DIR / target / "components" / f"Tooltip.{extension}.j2").read_text(
            encoding="utf-8"
        )
        assert 'role="tooltip"' in tooltip
        assert "aria-describedby" in tooltip
        modal = (TEMPLATES_DIR / target / "components" / f"Modal.{extension}.j2").read_text(
            encoding="utf-8"
        )
        assert 'role="dialog"' in modal or "HTMLDialogElement" in modal


def test_package_json_template_renders_valid_json() -> None:
    environment = build_template_env(autoescape=False)
    rendered = environment.get_template("base/package.json.j2").render()
    payload = json.loads(rendered)
    assert payload["type"] == "module"
    dependencies = payload["dependencies"]
    for name in (
        "react",
        "react-dom",
        "tailwindcss",
        "framer-motion",
        "gsap",
        "lucide-react",
    ):
        assert name in dependencies
    assert dependencies["react"].startswith("^19")
    assert dependencies["framer-motion"].startswith("^12")
    assert dependencies["gsap"].startswith("^3")
    assert dependencies["tailwindcss"].startswith("^3")
    assert dependencies["lucide-react"].startswith("^0")
