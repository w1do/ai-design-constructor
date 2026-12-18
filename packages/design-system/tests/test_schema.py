from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from uiforge_design_system import PresetCatalog, render_schema, schema_json
from uiforge_design_system.schema_export import DEFAULT_SCHEMA_PATH, main


def test_schema_file_matches_generated() -> None:
    assert DEFAULT_SCHEMA_PATH.is_file()
    assert DEFAULT_SCHEMA_PATH.read_text(encoding="utf-8") == schema_json()


def test_schema_declares_draft_and_title() -> None:
    schema = render_schema()
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["title"] == "DesignSystemSpec"


def test_presets_match_schema(catalog: PresetCatalog) -> None:
    validator = Draft202012Validator(render_schema())
    for preset in catalog.presets:
        errors = list(validator.iter_errors(preset.model_dump(mode="json")))
        assert errors == []


def test_schema_forbids_unknown_keys(catalog: PresetCatalog) -> None:
    preset = catalog.find_by_name("SaaS Modern")
    assert preset is not None
    payload = preset.model_dump(mode="json")
    payload["surprise"] = True
    errors = list(Draft202012Validator(render_schema()).iter_errors(payload))
    assert errors


def test_schema_cli_writes_file(tmp_path: Path) -> None:
    target = tmp_path / "schema.json"
    assert main(["--output", str(target)]) == 0
    assert target.read_text(encoding="utf-8") == schema_json()


def test_trimmed_spec_matches_schema(trimmed_payload: dict[str, Any]) -> None:
    errors = list(Draft202012Validator(render_schema()).iter_errors(trimmed_payload))
    assert errors == []
