import copy
import json
import shutil
from pathlib import Path

from uiforge_design_system import (
    COMPONENT_CATEGORIES,
    PresetCatalog,
    build_export_package,
    category_coverage,
    validate_spec,
)
from uiforge_design_system.checklist import run_checklist
from uiforge_design_system.preset_revisions import list_revisions, load_revision, rollback
from uiforge_design_system.presets import DEFAULT_PRESETS_DIR
from uiforge_design_system.regenerate_presets import (
    REGENERATED_PRESET_KEYS,
    regenerate_preset_file,
    regenerate_presets,
    regenerate_spec,
)


def legacy_saas_modern_payload() -> dict[str, object]:
    revision_file = DEFAULT_PRESETS_DIR / "revisions" / "saas-modern" / "rev-1.json"
    payload = json.loads(revision_file.read_text(encoding="utf-8"))
    content: dict[str, object] = payload["content"]
    return content


def test_regenerated_presets_validate_and_pass_checklist(catalog: PresetCatalog) -> None:
    by_name = {spec.meta.project_type: spec for spec in catalog.presets}
    expected_types = {"saas", "ecommerce", "real_estate", "portfolio", "agency", "landing"}
    for project_type in expected_types:
        spec = by_name[project_type]
        assert validate_spec(spec).ok
        report = run_checklist(spec)
        assert report.passed
        assert report.score == 1.0
        for check in report.components:
            assert check.passed
            assert check.score == 1.0
        for component in spec.components:
            assert "active" in component.states
            assert len(component.variants) >= 2
            assert component.visual is not None
            assert component.visual.icon is not None
            assert component.visual.background is not None
            assert component.visual.shadow
            assert component.visual.animation != "none"
            assert component.assets
            assert {asset.source for asset in component.assets} <= {"builtin", "fallback"}
            assert any(asset.type == "icon" for asset in component.assets)
            assert any(asset.type == "gradient" for asset in component.assets)


def test_regenerated_preset_reports_are_saved() -> None:
    for key in REGENERATED_PRESET_KEYS:
        report_path = DEFAULT_PRESETS_DIR / "reports" / f"{key}.checklist.json"
        assert report_path.is_file()
        report = json.loads(report_path.read_text(encoding="utf-8"))
        assert report["passed"] is True
        assert report["score"] == 1.0


def test_regenerate_spec_is_deterministic(catalog: PresetCatalog) -> None:
    spec = catalog.find_by_name("SaaS Modern")
    assert spec is not None
    first = regenerate_spec(spec)
    second = regenerate_spec(first)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")


def test_regenerate_spec_restores_active_state_and_second_variant(catalog: PresetCatalog) -> None:
    spec = catalog.find_by_name("SaaS Modern")
    assert spec is not None
    payload = copy.deepcopy(spec.model_dump(mode="json"))
    button = payload["components"][0]
    assert button["name"] == "Button"
    button["states"] = ["hover", "focus", "disabled", "loading", "error"]
    button["variants"] = ["primary"]
    button.pop("visual", None)
    button["assets"] = []
    validated = validate_spec(payload)
    assert validated.spec is not None
    result = regenerate_spec(validated.spec)
    component = result.components[0]
    assert "active" in component.states
    assert len(component.variants) >= 2
    assert component.visual is not None
    assert component.visual.icon is not None
    assert component.visual.animation != "none"
    assert run_checklist(result).passed


def test_regenerate_file_saves_revision_and_report_before_overwrite(
    tmp_path: Path,
) -> None:
    presets_dir = tmp_path / "presets"
    presets_dir.mkdir()
    legacy = legacy_saas_modern_payload()
    preset_path = presets_dir / "saas-modern.json"
    preset_path.write_text(
        json.dumps(legacy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    result = regenerate_preset_file(preset_path)

    assert result.changed is True
    assert result.previous_revision == 1
    assert result.active_revision == 2
    assert result.checklist_report.passed
    assert result.checklist_report.score == 1.0
    assert list_revisions("saas-modern", directory=presets_dir)[0].is_active
    old = load_revision("saas-modern", 1, directory=presets_dir)
    assert old is not None
    assert old.content == legacy
    assert old.is_active is False
    new = load_revision("saas-modern", 2, directory=presets_dir)
    assert new is not None
    assert new.is_active is True
    assert new.checklist_report is not None
    regenerated_payload = json.loads(preset_path.read_text(encoding="utf-8"))
    assert new.content == regenerated_payload
    report_path = presets_dir / "reports" / "saas-modern.checklist.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["passed"] is True

    again = regenerate_preset_file(preset_path)
    assert again.changed is False
    assert [item.revision for item in list_revisions("saas-modern", directory=presets_dir)] == [
        2,
        1,
    ]


def test_regenerate_presets_directory_only_touches_requested_files(tmp_path: Path) -> None:
    presets_dir = tmp_path / "presets"
    presets_dir.mkdir()
    shutil.copy(DEFAULT_PRESETS_DIR / "saas-modern.json", presets_dir / "saas-modern.json")
    shutil.copy(DEFAULT_PRESETS_DIR / "saas-light.json", presets_dir / "saas-light.json")
    before = (presets_dir / "saas-light.json").read_text(encoding="utf-8")
    results = regenerate_presets(presets_dir, ["saas-modern"])
    assert [item.preset_key for item in results] == ["saas-modern"]
    assert (presets_dir / "saas-light.json").read_text(encoding="utf-8") == before


def test_rollback_restores_revision_and_keeps_history(tmp_path: Path) -> None:
    presets_dir = tmp_path / "presets"
    presets_dir.mkdir()
    legacy = legacy_saas_modern_payload()
    preset_path = presets_dir / "saas-modern.json"
    preset_path.write_text(
        json.dumps(legacy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    regenerate_preset_file(preset_path)
    regenerated = json.loads(preset_path.read_text(encoding="utf-8"))

    restored = rollback("saas-modern", 1, directory=presets_dir)

    assert restored.revision == 3
    assert restored.is_active is True
    assert restored.content == legacy
    assert json.loads(preset_path.read_text(encoding="utf-8")) == legacy
    revisions = list_revisions("saas-modern", directory=presets_dir)
    assert [item.revision for item in revisions] == [3, 2, 1]
    assert revisions[1].content == regenerated
    assert [item.revision for item in revisions if item.is_active] == [3]
    report = json.loads(
        (presets_dir / "reports" / "saas-modern.checklist.json").read_text(encoding="utf-8")
    )
    assert report["passed"] is False


NEW_COMPONENTS = ("Form", "Dropdown", "Tooltip", "Avatar")


def test_regenerate_spec_adds_missing_components() -> None:
    legacy = validate_spec(legacy_saas_modern_payload())
    assert legacy.spec is not None
    assert category_coverage(legacy.spec)
    result = regenerate_spec(legacy.spec)
    names = {component.name for component in result.components}
    assert set(NEW_COMPONENTS) <= names
    assert category_coverage(result) == []
    report = run_checklist(result)
    assert report.passed
    assert report.score == 1.0
    assert report.missing_categories == []


def test_each_regenerated_preset_exports_all_categories() -> None:
    for key in REGENERATED_PRESET_KEYS:
        payload = json.loads((DEFAULT_PRESETS_DIR / f"{key}.json").read_text(encoding="utf-8"))
        validated = validate_spec(payload)
        assert validated.spec is not None
        spec = validated.spec
        assert category_coverage(spec) == []
        package = build_export_package(spec)
        checklist = json.loads(package.files["checklist-report.json"])
        assert checklist["passed"] is True
        assert checklist["missing_categories"] == []
        react_demo = package.files["react/demo/DemoPage.tsx"]
        astro_demo = package.files["astro/pages/demo.astro"]
        for name in NEW_COMPONENTS:
            assert f"react/components/{name}.tsx" in package.files
            assert f"astro/components/{name}.astro" in package.files
        for category in COMPONENT_CATEGORIES:
            assert f'data-category="{category}"' in react_demo
            assert f'data-category="{category}"' in astro_demo
        assert "В этой категории нет компонентов" not in react_demo
        assert "В этой категории нет компонентов" not in astro_demo
