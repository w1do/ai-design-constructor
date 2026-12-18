import copy
import json
from typing import Any

from uiforge_design_system import (
    COMPONENT_CATEGORIES,
    AssetRef,
    ChecklistReport,
    ComponentVisual,
    build_export_package,
    check_export,
    run_checklist,
    validate_spec,
)

NEW_COMPONENTS: dict[str, list[str]] = {
    "Form": ["stacked", "inline", "grid"],
    "Dropdown": ["default", "mega", "context"],
    "Tooltip": ["dark", "light", "accent"],
    "Avatar": ["image", "initials", "group"],
}


def full_spec(payload: dict[str, Any]) -> Any:
    data = copy.deepcopy(payload)
    names = {component["name"] for component in data["components"]}
    template = copy.deepcopy(data["components"][0])
    for name, variants in NEW_COMPONENTS.items():
        if name in names:
            continue
        component = copy.deepcopy(template)
        component["name"] = name
        component["variants"] = variants
        data["components"].append(component)
    result = validate_spec(data)
    assert result.spec is not None
    return result.spec


def test_premium_package_contains_motion_package_demo_and_reports(
    base_payload: dict[str, Any],
) -> None:
    spec = full_spec(base_payload)
    package = build_export_package(spec)
    expected = {
        "react/lib/motion.tsx",
        "astro/lib/motion.ts",
        "package.json",
        "react/package.json",
        "astro/package.json",
        "react/demo/DemoPage.tsx",
        "astro/pages/demo.astro",
        "checklist-report.json",
        "assets-report.json",
    }
    assert expected <= set(package.files)
    assert "usePrefersReducedMotion" in package.files["react/lib/motion.tsx"]
    assert "prefers-reduced-motion" in package.files["astro/lib/motion.ts"]
    for path in ("package.json", "react/package.json", "astro/package.json"):
        payload = json.loads(package.files[path])
        assert "framer-motion" in payload["dependencies"]
        assert "tailwindcss" in payload["dependencies"]
    checklist = json.loads(package.files["checklist-report.json"])
    assets = json.loads(package.files["assets-report.json"])
    assert checklist["score"] == run_checklist(spec).score
    assert len(checklist["components"]) == len(spec.components)
    assert set(assets) >= {"requested", "resolved", "degraded", "mcp_available"}
    manifest = package.manifest()
    assert manifest.files == sorted(package.files)
    assert set(manifest.reports) == {"checklist-report.json", "assets-report.json"}
    assert check_export(package).ok


def test_demo_contains_all_categories_variants_and_states(
    base_payload: dict[str, Any],
) -> None:
    spec = full_spec(base_payload)
    package = build_export_package(spec)
    react_demo = package.files["react/demo/DemoPage.tsx"]
    astro_demo = package.files["astro/pages/demo.astro"]
    for category in COMPONENT_CATEGORIES:
        assert category in react_demo
        assert category in astro_demo
    for component in spec.components:
        for variant in component.variants:
            assert f'data-variant="{variant}"' in react_demo
            assert f'data-variant="{variant}"' in astro_demo
        for state in component.states:
            assert f'data-state="{state}"' in react_demo
            assert f'data-state="{state}"' in astro_demo
        assert f'data-component="{component.name}"' in react_demo
        assert f'data-component="{component.name}"' in astro_demo


def test_check_export_catches_broken_motion_import(base_payload: dict[str, Any]) -> None:
    spec = full_spec(base_payload)
    package = build_export_package(spec)
    modal = package.files["react/components/Modal.tsx"]
    assert "../lib/motion" in modal
    package.files["react/components/Modal.tsx"] = modal.replace(
        "../lib/motion", "../lib/missing-motion"
    )
    report = check_export(package)
    assert not report.ok
    assert any("missing-motion" in issue and "не резолвится" in issue for issue in report.issues)

    astro_package = build_export_package(spec)
    astro_package.files["astro/components/Button.astro"] = astro_package.files[
        "astro/components/Button.astro"
    ].replace("---\n", '---\nimport "../lib/missing-motion";\n', 1)
    astro_report = check_export(astro_package)
    assert not astro_report.ok
    assert any(
        "astro/components/Button.astro" in issue and "не резолвится" in issue
        for issue in astro_report.issues
    )


def test_check_export_catches_invalid_package_json(base_payload: dict[str, Any]) -> None:
    spec = full_spec(base_payload)
    package = build_export_package(spec)
    package.files["react/package.json"] = "{broken"
    report = check_export(package)
    assert not report.ok
    assert any("react/package.json" in issue for issue in report.issues)


def test_export_without_reports_uses_builtin_reports(base_payload: dict[str, Any]) -> None:
    spec = full_spec(base_payload)
    package = build_export_package(spec, ["react"])
    checklist = ChecklistReport.model_validate_json(package.files["checklist-report.json"])
    assert len(checklist.components) == len(spec.components)
    assert package.files["assets-report.json"]
    assert "astro/pages/demo.astro" not in package.files
    assert "react/package.json" in package.files
    assert check_export(package).ok


def test_export_uses_passed_reports(base_payload: dict[str, Any]) -> None:
    spec = full_spec(base_payload)
    report = run_checklist(spec)
    checklist_payload = report.model_dump(mode="json")
    checklist_payload["components"][0]["needs_manual_work"] = True
    assets_payload = {
        "requested": 2,
        "resolved": 1,
        "degraded": [
            {
                "component": "Button",
                "kind": "gradient",
                "reason": "mcp_unavailable",
                "fallback": "builtin-gradient",
            }
        ],
        "mcp_available": False,
    }
    package = build_export_package(
        spec,
        checklist_report=checklist_payload,
        assets_report=assets_payload,
    )
    assert json.loads(package.files["checklist-report.json"]) == checklist_payload
    assert json.loads(package.files["assets-report.json"]) == assets_payload
    assert check_export(package).ok


def test_export_all_components_as_sections_with_fallback_assets(
    base_payload: dict[str, Any],
) -> None:
    spec = full_spec(base_payload)
    payload = spec.model_dump(mode="json")
    payload["page_composition"]["sections"] = [
        {
            "id": f"section-{component.name.lower()}",
            "title": component.name,
            "component": component.name,
            "variant": component.variants[0],
            "order": index,
            "purpose": component.description,
        }
        for index, component in enumerate(spec.components)
    ]
    result = validate_spec(payload)
    assert result.spec is not None
    assert len(result.spec.components) == 20
    data_uri = (
        "data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' "
        "viewBox='0 0 24 24'%3E%3Cpath d='M20 6L9 17l-5-5'/%3E%3C/svg%3E"
    )
    gradient = "linear-gradient(135deg, #713CFF 0%, #A855F7 100%)"
    components = [
        component.model_copy(
            update={
                "visual": ComponentVisual(
                    icon=AssetRef(
                        id=f"fallback:icon:{component.name.lower()}",
                        url=data_uri,
                        source="fallback",
                        type="icon",
                        alt=f"Иконка {component.name}",
                        fallback_reason="mcp_disabled",
                    ),
                    background=gradient,
                    shadow="0 12px 32px rgba(0, 0, 0, 0.35)",
                    blur=True,
                    animation="fade-in",
                    typography_accent="primary",
                ),
                "assets": [
                    AssetRef(
                        id=f"fallback:icon:{component.name.lower()}",
                        url=data_uri,
                        source="fallback",
                        type="icon",
                        alt=f"Иконка {component.name}",
                        fallback_reason="mcp_disabled",
                    ),
                    AssetRef(
                        id=f"fallback:gradient:{component.name.lower()}",
                        url=gradient,
                        source="fallback",
                        type="gradient",
                        alt=f"Градиент {component.name}",
                        fallback_reason="mcp_disabled",
                    ),
                ],
            }
        )
        for component in result.spec.components
    ]
    enriched = validate_spec(
        result.spec.model_copy(update={"components": components}).model_dump(mode="json")
    )
    assert enriched.spec is not None
    package = build_export_package(enriched.spec, ("react", "astro"))
    assert check_export(package).ok
    for component in enriched.spec.components:
        for target, extension in (("react", "tsx"), ("astro", "astro")):
            source = package.files[f"{target}/components/{component.name}.{extension}"]
            assert "linear-gradient(135deg, #713CFF 0%, #A855F7 100%)" in source
            assert "data:image/svg+xml;utf8," in source
