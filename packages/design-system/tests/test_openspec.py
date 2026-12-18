import copy
import json
import re
from collections.abc import Callable
from typing import Any

import pytest

from uiforge_design_system import (
    DesignSystemSpec,
    OpenSpecDocument,
    PresetCatalog,
    PromptMessage,
    SpecValidationError,
    build_conflict_note,
    conflict_owner,
    extract_json_spec,
    merge_design_systems,
    parse_openspec_response,
    render_openspec_prompt,
    validate_spec,
)
from uiforge_design_system.models import (
    COMPONENT_VARIANTS,
    PaletteColor,
    ReferenceAnalysis,
    ShapeTraits,
    TypographyTraits,
)


def make_analysis(
    background: str = "#0b0b12",
    primary: str = "#6d4dff",
    density: str = "spacious",
) -> ReferenceAnalysis:
    return ReferenceAnalysis(
        palette=[
            PaletteColor(color=background, share=0.7),
            PaletteColor(color=primary, share=0.3),
        ],
        background=background,
        primary=primary,
        text="#f5f5fa",
        typography=TypographyTraits(
            style="sans",
            heading_scale=1.25,
            heading_weight=700,
            body_line_height=1.5,
        ),
        shapes=ShapeTraits(radius="rounded", elevation="subtle", borders="hairline"),
        density=density,
        animations=["fade-in"],
    )


def test_render_prompt_has_roles_and_required_sections(base_spec: DesignSystemSpec) -> None:
    messages = render_openspec_prompt("Создай тёмный SaaS", preset=base_spec)
    assert [message.role for message in messages] == ["system", "user"]
    assert all(isinstance(message, PromptMessage) for message in messages)
    system = messages[0].content
    for section in (
        "visual",
        "components",
        "behavior",
        "accessibility",
        "page_composition",
        "json_spec",
        "conflicts",
    ):
        assert section in system
    assert "Референс определяет визуал" in system
    assert "Промт определяет тип проекта и состав компонентов" in system
    assert "reference_wins" in system
    assert "prompt_wins" in system
    user = messages[1].content
    assert "Создай тёмный SaaS" in user
    assert base_spec.meta.name in user
    assert "json_spec" in user


def test_render_prompt_includes_reference_analysis() -> None:
    reference = make_analysis(primary="#123456")
    messages = render_openspec_prompt("Тёмный SaaS", references_analysis=reference)
    user = messages[1].content
    assert "#123456" in user
    assert "#0b0b12" in user
    assert '"palette"' in user
    assert "Референс определяет визуал" in messages[0].content


def test_render_prompt_aggregates_reference_sequence() -> None:
    first = make_analysis(primary="#123456")
    second = make_analysis(primary="#abcdef")
    messages = render_openspec_prompt("SaaS", references_analysis=[first, second])
    user = messages[1].content
    assert "#123456" in user
    assert "#abcdef" in user


def test_render_prompt_without_references_states_it() -> None:
    messages = render_openspec_prompt("Лендинг продукта", project_type_hint="landing")
    assert "landing" in messages[1].content
    assert "Референсы не переданы" in messages[1].content


PREMIUM_CATEGORIES: tuple[str, ...] = (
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
)

ASSET_SOURCES = {"media-assets", "fallback", "builtin"}
ASSET_TYPES = {"icon", "illustration", "gradient", "background", "decor"}
VISUAL_ANIMATIONS = {
    "none",
    "hover-lift",
    "hover-glow",
    "border-sweep",
    "fade-in",
    "scale-pop",
    "3d-press",
    "slide-up",
    "scale-in",
    "pulse",
    "shimmer",
    "spin",
}
VISUAL_KEYS = {"icon", "background", "shadow", "blur", "animation", "typography_accent"}
TOKEN_PREFIXES = (
    "colors.",
    "typography.",
    "spacing.",
    "radii.",
    "shadows.",
    "motion.",
    "breakpoints.",
)


def _fewshot_blocks(system: str) -> list[dict[str, Any]]:
    raw_blocks = re.findall(r"```json\n(.*?)\n```", system, flags=re.DOTALL)
    return [json.loads(block) for block in raw_blocks]


def _token_exists(spec: DesignSystemSpec, path: str) -> bool:
    current: Any = spec.tokens.model_dump(mode="json")
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return False
        current = current[part]
    return True


def _assert_asset_ref(asset: dict[str, Any]) -> None:
    assert {"id", "url", "source", "type", "alt"} <= set(asset)
    assert set(asset) <= {"id", "url", "source", "type", "alt", "fallback_reason"}
    assert asset["source"] in ASSET_SOURCES
    assert asset["type"] in ASSET_TYPES
    assert asset["id"] and asset["alt"]
    assert isinstance(asset["url"], str) and asset["url"].startswith("https://")


def test_render_prompt_contains_premium_visual_rules() -> None:
    system = render_openspec_prompt("Тёмный SaaS")[0].content
    assert "Правила премиального визуала" in system
    for marker in (
        "lucide-react",
        "сторонн",
        "#0B0D17",
        "#121525",
        "#171B2D",
        "#713CFF",
        "#A855F7",
        "10–16px",
        "Inter",
        "Фоновые слои и градиенты",
        "backdrop-blur",
        "не больше 2 слоёв",
        "многослойные",
        "conic",
        "gradient border sweep",
        "Escape",
        "клику вне",
        "3D",
        "translateZ",
        "градиентный акцент",
        "framer-motion",
        "GSAP",
        "prefers-reduced-motion",
        "motion-reduce:",
        "transform и opacity",
    ):
        assert marker in system


def test_render_prompt_requires_component_state_set() -> None:
    system = render_openspec_prompt("Тёмный SaaS")[0].content
    assert "Обязательный состав состояний компонента" in system
    assert "default, hover, focus, active, disabled" in system
    assert "loading и error" in system
    assert '["hover", "active", "focus", "disabled", "loading", "error"]' in system
    assert "active обязателен" in system


def test_render_prompt_has_reference_priority_synced_with_conflicts() -> None:
    system = render_openspec_prompt("Тёмный SaaS")[0].content
    assert "Референс определяет визуал" in system
    assert "Промт определяет тип проекта и состав компонентов" in system
    assert 'resolution = "reference_wins"' in system
    assert 'resolution = "prompt_wins"' in system
    assert "conflicts" in system
    assert "визуал берётся из референса" in system


def test_render_prompt_has_composition_limits() -> None:
    system = render_openspec_prompt("Тёмный SaaS")[0].content
    assert "Правила композиции против перегруженности" in system
    assert "Tables, Inputs, Forms" in system
    assert "Не более одного «вау»-приёма" in system
    assert "≤ 2 слоя backdrop-blur" in system
    assert "не применяй все приёмы одновременно" in system.lower()


def test_render_prompt_has_fewshot_for_all_twelve_categories(
    base_spec: DesignSystemSpec,
) -> None:
    system = render_openspec_prompt("Тёмный SaaS")[0].content
    for category in PREMIUM_CATEGORIES:
        assert f"#### {category}" in system
    assert system.count("Уместно:") == len(PREMIUM_CATEGORIES)
    assert system.count("Неуместно:") == len(PREMIUM_CATEGORIES)

    blocks = _fewshot_blocks(system)
    assert len(blocks) == len(PREMIUM_CATEGORIES)
    names = {block["name"] for block in blocks}
    assert {
        "Button",
        "Input",
        "Form",
        "Card",
        "Badge",
        "Navbar",
        "Modal",
        "Dropdown",
        "Tabs",
        "Table",
        "Tooltip",
        "Avatar",
    } == names

    for block in blocks:
        assert isinstance(block["variants"], list)
        assert len(block["variants"]) >= 2
        assert set(block["variants"]) <= set(COMPONENT_VARIANTS[block["name"]])
        assert {"hover", "active", "focus", "disabled", "loading", "error"} <= set(block["states"])
        assert block["assets"]
        for asset in block["assets"]:
            _assert_asset_ref(asset)
        assert set(block["visual"]) == VISUAL_KEYS
        visual = block["visual"]
        _assert_asset_ref(visual["icon"])
        assert isinstance(visual["blur"], bool)
        assert visual["animation"] in VISUAL_ANIMATIONS
        for key in ("background", "shadow", "typography_accent"):
            assert isinstance(visual[key], str) and visual[key]
        assert block["tokens"]
        for token in block["tokens"]:
            assert token.startswith(TOKEN_PREFIXES)
            assert _token_exists(base_spec, token), token

    tables = next(block for block in blocks if block["name"] == "Table")
    assert tables["visual"]["blur"] is False
    inputs = next(block for block in blocks if block["name"] == "Input")
    assert inputs["visual"]["blur"] is False
    forms = next(block for block in blocks if block["name"] == "Form")
    assert forms["visual"]["blur"] is False


@pytest.mark.parametrize("prompt", ["", "   "])
def test_render_prompt_rejects_empty(prompt: str) -> None:
    with pytest.raises(ValueError):
        render_openspec_prompt(prompt)


def test_parse_valid_response(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    result = parse_openspec_response(json.dumps(payload, ensure_ascii=False))
    assert result.ok
    assert result.spec is not None
    assert result.openspec is not None
    assert result.errors == ()
    assert result.conflicts == ()
    assert validate_spec(result.spec).ok


def test_parse_accepts_code_fences_and_trailing_text(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    text = "```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```\nГотово."
    result = parse_openspec_response(text)
    assert result.ok
    assert result.spec is not None


def test_parse_missing_sections(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    del payload["behavior"]
    del payload["accessibility"]
    result = parse_openspec_response(json.dumps(payload, ensure_ascii=False))
    assert not result.ok
    assert result.spec is None
    assert result.openspec is None
    assert result.errors[0].code == "missing_sections"
    assert "behavior" in result.errors[0].message
    assert "accessibility" in result.errors[0].message


def test_parse_partial_json_is_rejected(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    text = json.dumps(payload, ensure_ascii=False)
    result = parse_openspec_response(text[: len(text) // 2])
    assert not result.ok
    assert result.spec is None
    assert result.openspec is None
    assert result.errors[0].code == "partial_response"


def test_parse_non_json_is_rejected() -> None:
    result = parse_openspec_response("Просто текст без объекта")
    assert not result.ok
    assert result.errors[0].code == "partial_response"
    assert result.spec is None


def test_parse_broken_section_shape(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    payload["visual"]["palette"] = []
    result = parse_openspec_response(json.dumps(payload, ensure_ascii=False))
    assert not result.ok
    assert result.spec is None
    assert result.openspec is None
    assert result.errors
    assert all(issue.code == "partial_response" for issue in result.errors)
    assert any(issue.path == "visual.palette" for issue in result.errors)


def test_parse_invalid_json_spec_saves_nothing(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    payload["json_spec"]["tokens"]["colors"]["dark"]["primary"] = "bad"
    result = parse_openspec_response(json.dumps(payload, ensure_ascii=False))
    assert not result.ok
    assert result.spec is None
    assert result.openspec is None
    assert result.conflicts == ()
    assert any(issue.path == "tokens.colors.dark.primary" for issue in result.errors)


def test_parse_missing_json_spec_section(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    del payload["json_spec"]
    result = parse_openspec_response(json.dumps(payload, ensure_ascii=False))
    assert not result.ok
    assert result.errors[0].code == "missing_sections"
    assert "json_spec" in result.errors[0].message


def test_extract_json_spec(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    document = OpenSpecDocument.model_validate(payload)
    extracted = extract_json_spec(document)
    assert isinstance(extracted, DesignSystemSpec)
    assert validate_spec(extracted).ok
    same = extract_json_spec(payload)
    assert same.meta.name == extracted.meta.name


def test_extract_json_spec_missing_section() -> None:
    with pytest.raises(SpecValidationError) as caught:
        extract_json_spec({})
    assert caught.value.errors[0].code == "missing_json_spec"


def test_extract_json_spec_invalid_spec(
    base_payload: dict[str, Any],
    openspec_payload_factory: Callable[[dict[str, Any]], dict[str, Any]],
) -> None:
    payload = openspec_payload_factory(base_payload)
    payload["json_spec"]["tokens"]["colors"]["dark"]["primary"] = "bad"
    with pytest.raises(SpecValidationError) as caught:
        extract_json_spec(payload)
    assert any(issue.path == "tokens.colors.dark.primary" for issue in caught.value.errors)


def test_conflict_owner_policy() -> None:
    assert conflict_owner("visual.colors") == "reference_wins"
    assert conflict_owner("colors") == "reference_wins"
    assert conflict_owner("visual.accessibility") == "reference_wins"
    assert conflict_owner("project_type") == "prompt_wins"
    assert conflict_owner("components") == "prompt_wins"
    assert conflict_owner("components.Button") == "prompt_wins"
    assert conflict_owner("page_composition") == "prompt_wins"
    with pytest.raises(ValueError):
        conflict_owner("something_else")


def test_conflict_note_defaults_and_truncation() -> None:
    note = build_conflict_note("visual.primary", "#000000", "#ffffff")
    assert note.resolution == "reference_wins"
    assert note.note
    prompt_note = build_conflict_note("project_type", "saas", "ecommerce")
    assert prompt_note.resolution == "prompt_wins"
    long_note = build_conflict_note("visual.colors", "x" * 600, "y" * 600)
    assert len(long_note.reference_value) == 400
    assert len(long_note.prompt_value) == 400


def test_merge_visual_from_reference_and_composition_from_prompt(
    catalog: PresetCatalog,
    trimmed_payload: dict[str, Any],
) -> None:
    reference = catalog.find_by_name("SaaS Modern")
    assert reference is not None
    prompt_payload = copy.deepcopy(trimmed_payload)
    prompt_payload["meta"]["project_type"] = "ecommerce"
    prompt_payload["meta"]["default_theme"] = "light"
    prompt_payload["tokens"]["colors"]["dark"]["primary"] = "#5b3dff"
    prompt_result = validate_spec(prompt_payload)
    assert prompt_result.spec is not None
    prompt_spec = prompt_result.spec
    merged = merge_design_systems(reference, prompt_spec)
    assert merged.tokens == reference.tokens
    assert merged.accessibility == reference.accessibility
    assert merged.components == prompt_spec.components
    assert merged.page_composition == prompt_spec.page_composition
    assert merged.meta.project_type == "ecommerce"
    assert merged.meta.default_theme == reference.meta.default_theme
    assert merged.meta.name == prompt_spec.meta.name
    assert validate_spec(merged).ok
    conflicts = {note.field: note for note in merged.references_summary.conflicts}
    assert conflicts["visual.colors"].resolution == "reference_wins"
    assert conflicts["visual.default_theme"].resolution == "reference_wins"
    assert conflicts["project_type"].resolution == "prompt_wins"
    assert conflicts["components"].resolution == "prompt_wins"
    assert conflicts["page_composition"].resolution == "prompt_wins"
    assert len(merged.references_summary.conflicts) <= 30
