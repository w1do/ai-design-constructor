import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from uiforge_design_system import (
    PresetCatalog,
    PresetCatalogError,
    build_export_package,
    validate_spec,
)
from uiforge_design_system.presets import DEFAULT_PRESETS_DIR

EXPECTED_PROJECT_TYPES = {
    "saas",
    "ecommerce",
    "portfolio",
    "agency",
    "real_estate",
    "landing",
    "blog",
    "dashboard",
}


def preset_names(presets: list[Any]) -> set[str]:
    return {preset.meta.name for preset in presets}


def test_catalog_has_at_least_eight_presets(catalog: PresetCatalog) -> None:
    assert len(catalog.presets) >= 8
    names = [preset.meta.name for preset in catalog.presets]
    assert len(set(names)) == len(names)
    project_types = {preset.meta.project_type for preset in catalog.presets}
    assert EXPECTED_PROJECT_TYPES <= project_types


def test_all_presets_validate_and_are_rich(catalog: PresetCatalog) -> None:
    for preset in catalog.presets:
        result = validate_spec(preset)
        assert result.ok
        assert result.spec is not None
        assert result.spec.meta.description
        assert result.spec.meta.tags
        assert len(result.spec.components) >= 12
        assert len({section.component for section in result.spec.page_composition.sections}) >= 10


def test_saas_modern_visual_style(catalog: PresetCatalog) -> None:
    spec = catalog.find_by_name("SaaS Modern")
    assert spec is not None
    assert spec.meta.default_theme == "dark"
    assert spec.meta.project_type == "saas"
    assert spec.tokens.colors.dark.background == "#0b0b12"
    assert spec.tokens.colors.dark.surface == "#14141f"
    assert spec.tokens.colors.dark.primary == "#6d4dff"
    assert spec.tokens.colors.dark.text_primary == "#f4f4f8"
    assert spec.tokens.radii.md == "12px"
    assert spec.tokens.radii.lg == "16px"


def test_find_by_name_is_case_insensitive(catalog: PresetCatalog) -> None:
    spec = catalog.find_by_name("  saas modern  ")
    assert spec is not None
    assert spec.meta.name == "SaaS Modern"
    assert catalog.find_by_name("нет такого") is None


def test_find_by_tag_any_and_all(catalog: PresetCatalog) -> None:
    assert preset_names(catalog.find_by_tag("saas")) == {"SaaS Modern", "SaaS Light"}
    assert preset_names(catalog.find_by_tags(["saas", "landing"], match="any")) == {
        "SaaS Modern",
        "SaaS Light",
        "Landing Launch",
    }
    assert preset_names(catalog.find_by_tags(["saas", "dark"], match="all")) == {"SaaS Modern"}
    assert catalog.find_by_tags(["saas", "landing"], match="all") == []
    assert catalog.find_by_tag("unknown-tag") == []
    assert catalog.find_by_tags([]) == []


def test_filter_by_project_type_and_tags(catalog: PresetCatalog) -> None:
    assert preset_names(catalog.list_by_project_type("saas")) == {
        "SaaS Modern",
        "SaaS Light",
    }
    assert preset_names(catalog.list_by_project_type("ecommerce")) == {"E-commerce Editorial"}
    assert preset_names(catalog.list_by_project_type("dashboard")) == {"Dashboard Dense"}
    assert preset_names(catalog.filter(project_type="saas", tags=["dark"])) == {"SaaS Modern"}
    assert preset_names(catalog.filter(project_type="saas", tags=["light"])) == {"SaaS Light"}
    assert preset_names(catalog.filter(tags=["saas", "dark"], match="all")) == {"SaaS Modern"}
    assert catalog.filter(project_type="saas", tags=["landing"]) == []
    assert preset_names(catalog.filter(tags=["dark", "modern"], match="all")) == {
        "SaaS Modern",
        "Landing Launch",
    }


def test_catalog_from_directory(tmp_path: Path) -> None:
    source = DEFAULT_PRESETS_DIR / "saas-modern.json"
    shutil.copy(source, tmp_path / source.name)
    catalog = PresetCatalog.from_directory(tmp_path)
    assert len(catalog.presets) == 1
    assert catalog.presets[0].meta.name == "SaaS Modern"


def test_catalog_rejects_empty_directory(tmp_path: Path) -> None:
    with pytest.raises(PresetCatalogError):
        PresetCatalog.from_directory(tmp_path)


def test_catalog_rejects_invalid_preset_file(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text('{"meta": {}}', encoding="utf-8")
    with pytest.raises(PresetCatalogError):
        PresetCatalog.from_directory(tmp_path)


def test_catalog_rejects_broken_json(tmp_path: Path) -> None:
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(PresetCatalogError):
        PresetCatalog.from_directory(tmp_path)


def test_catalog_rejects_duplicate_names(catalog: PresetCatalog) -> None:
    spec = catalog.presets[0]
    with pytest.raises(PresetCatalogError):
        PresetCatalog([spec, spec])


def test_all_presets_export_fully(catalog: PresetCatalog) -> None:
    for preset in catalog.presets:
        package = build_export_package(preset)
        manifest = package.manifest()
        assert manifest.incomplete is False
        assert manifest.issues == []
        assert manifest.missing_components == []
        component_names = [component.name for component in preset.components]
        assert manifest.components["react"] == component_names
        assert manifest.components["astro"] == component_names
        assert len(component_names) >= 12
        for name in component_names:
            assert f"react/components/{name}.tsx" in package.files
            assert f"astro/components/{name}.astro" in package.files
        assert "react/demo/DemoPage.tsx" in package.files
        assert "astro/demo/DemoPage.astro" in package.files
        stored = json.loads(package.files["design-system.json"])
        assert stored["meta"]["name"] == preset.meta.name
