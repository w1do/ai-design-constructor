import pytest

from uiforge_design_system import (
    ChecklistReport,
    Defect,
    DesignSystemSpec,
    build_defect_list,
    category_coverage,
    defect_prompt_block,
    regeneration_loop,
    run_checklist,
    validate_spec,
)
from uiforge_design_system.checklist import CHECK_NAMES
from uiforge_design_system.models import AssetRef, ComponentVisual


def full_visual() -> ComponentVisual:
    return ComponentVisual(
        icon=AssetRef(
            id="icon-spark",
            url="https://cdn.example.com/icons/spark.svg",
            source="media-assets",
            type="icon",
        ),
        background="linear-gradient(135deg, #713CFF, #A855F7)",
        shadow="0 12px 32px rgba(113, 60, 255, 0.35)",
        blur=True,
        animation="hover-lift",
        typography_accent="primary",
    )


def enrich_spec(
    spec: DesignSystemSpec,
    visuals: dict[str, ComponentVisual] | None = None,
) -> DesignSystemSpec:
    overrides = visuals or {}
    components = []
    for component in spec.components:
        states = list(dict.fromkeys([*component.states, "active"]))
        visual = overrides.get(component.name, full_visual())
        components.append(
            component.model_copy(
                update={
                    "states": states,
                    "visual": visual,
                    "assets": [
                        AssetRef(
                            id=f"bg-{component.name.lower()}",
                            source="builtin",
                            type="background",
                        )
                    ],
                }
            )
        )
    candidate = spec.model_copy(update={"components": components})
    result = validate_spec(candidate)
    assert result.spec is not None
    return result.spec


def legacy_spec(spec: DesignSystemSpec) -> DesignSystemSpec:
    components = [
        component.model_copy(
            update={
                "states": [state for state in component.states if state != "active"],
                "visual": None,
                "assets": [],
            }
        )
        for component in spec.components
    ]
    candidate = spec.model_copy(update={"components": components})
    result = validate_spec(candidate)
    assert result.spec is not None
    return result.spec


def almost_passing_spec(base_spec: DesignSystemSpec) -> DesignSystemSpec:
    visual_without_shadow = full_visual().model_copy(update={"shadow": None})
    return enrich_spec(base_spec, {"Button": visual_without_shadow})


def test_checklist_passes_premium_spec(base_spec: DesignSystemSpec) -> None:
    spec = enrich_spec(base_spec)
    report = run_checklist(spec)
    assert report.passed
    assert report.pass_score == 1.0
    assert report.score == pytest.approx(1.0)
    assert len(report.components) == len(spec.components)
    for check in report.components:
        assert check.passed
        assert check.score == pytest.approx(1.0)
        assert check.needs_manual_work is False
        assert list(check.checks) == list(CHECK_NAMES)
        assert all(check.checks.values())
        assert check.defects == []
    assert build_defect_list(report) == []
    assert "Дефектов авточек-листа нет" in defect_prompt_block([])
    assert report.model_dump(mode="json")


def test_checklist_failed_legacy_spec_and_defects(base_spec: DesignSystemSpec) -> None:
    legacy = legacy_spec(base_spec)
    report = run_checklist(legacy)
    assert not report.passed
    assert 0 < report.score < 1
    button = next(check for check in report.components if check.component == "Button")
    assert not button.passed
    assert button.checks["icon"] is False
    assert button.checks["background_or_gradient"] is False
    assert button.checks["shadow"] is False
    assert button.checks["animation"] is False
    assert button.checks["states"] is False
    assert button.checks["min_two_variants"] is True
    defects = build_defect_list(report)
    assert defects
    assert any(
        defect.component == "Button" and defect.check == "states" and "active" in defect.message
        for defect in defects
    )
    block = defect_prompt_block(defects)
    assert "Button [icon]" in block
    assert "Не задана иконка компонента" in block
    assert report.model_dump(mode="json")


def test_checklist_icon_from_assets_and_background_from_assets(
    base_spec: DesignSystemSpec,
) -> None:
    visual = ComponentVisual(
        background="linear-gradient(180deg, #111, #222)",
        shadow="0 8px 24px rgba(0, 0, 0, 0.4)",
        animation="fade-in",
    )
    spec = enrich_spec(base_spec, {component.name: visual for component in base_spec.components})
    components = [
        component.model_copy(
            update={
                "assets": [
                    AssetRef(id="icon", source="builtin", type="icon"),
                    AssetRef(id="gradient", source="builtin", type="gradient"),
                ]
            }
        )
        for component in spec.components
    ]
    candidate = spec.model_copy(update={"components": components})
    report = run_checklist(candidate)
    assert report.passed
    assert report.score == pytest.approx(1.0)


def test_checklist_pass_score_parameter(base_spec: DesignSystemSpec) -> None:
    legacy = legacy_spec(base_spec)
    default_report = run_checklist(legacy)
    assert not default_report.passed
    report = run_checklist(legacy, pass_score=0.1)
    assert report.pass_score == 0.1
    assert report.passed
    assert report.score == pytest.approx(default_report.score)
    with pytest.raises(ValueError):
        run_checklist(legacy, pass_score=1.5)


def test_regeneration_loop_stops_when_passed(base_spec: DesignSystemSpec) -> None:
    legacy = legacy_spec(base_spec)
    good = enrich_spec(base_spec)
    calls: list[list[Defect]] = []

    def regenerate(spec: DesignSystemSpec, defects: list[Defect]) -> DesignSystemSpec:
        calls.append(defects)
        return good

    final_spec, report = regeneration_loop(legacy, regenerate, max_iterations=3)
    assert len(calls) == 1
    assert calls[0]
    assert report.passed
    assert final_spec.model_dump(mode="json") == good.model_dump(mode="json")
    assert all(not check.needs_manual_work for check in report.components)


def test_regeneration_loop_cycles_until_pass(base_spec: DesignSystemSpec) -> None:
    legacy = legacy_spec(base_spec)
    almost = almost_passing_spec(base_spec)
    good = enrich_spec(base_spec)
    results = iter([almost, good])
    calls = 0

    def regenerate(spec: DesignSystemSpec, defects: list[Defect]) -> DesignSystemSpec:
        nonlocal calls
        calls += 1
        return next(results)

    final_spec, report = regeneration_loop(legacy, regenerate, max_iterations=3)
    assert calls == 2
    assert report.passed
    assert final_spec.model_dump(mode="json") == good.model_dump(mode="json")


def test_regeneration_loop_respects_limit_and_marks_manual(
    base_spec: DesignSystemSpec,
) -> None:
    legacy = legacy_spec(base_spec)
    calls = 0

    def regenerate(spec: DesignSystemSpec, defects: list[Defect]) -> DesignSystemSpec:
        nonlocal calls
        calls += 1
        return spec

    final_spec, report = regeneration_loop(legacy, regenerate, max_iterations=2)
    assert calls == 2
    assert not report.passed
    assert final_spec.model_dump(mode="json") == legacy.model_dump(mode="json")
    assert all(check.needs_manual_work for check in report.components)


def test_regeneration_loop_keeps_best_score(base_spec: DesignSystemSpec) -> None:
    legacy = legacy_spec(base_spec)
    almost = almost_passing_spec(base_spec)
    calls = 0

    def regenerate(spec: DesignSystemSpec, defects: list[Defect]) -> DesignSystemSpec:
        nonlocal calls
        calls += 1
        return almost if calls == 1 else legacy

    final_spec, report = regeneration_loop(legacy, regenerate, max_iterations=2)
    almost_report = run_checklist(almost)
    assert calls == 2
    assert final_spec.model_dump(mode="json") == almost.model_dump(mode="json")
    assert report.score == pytest.approx(almost_report.score)
    assert report.score > run_checklist(legacy).score
    button = next(check for check in report.components if check.component == "Button")
    assert button.needs_manual_work
    assert not button.passed
    assert all(not check.needs_manual_work for check in report.components if check.passed)


def test_category_coverage_lists_missing_categories(base_spec: DesignSystemSpec) -> None:
    spec = enrich_spec(base_spec)
    assert category_coverage(spec) == []
    without_forms = spec.model_copy(
        update={
            "components": [
                component
                for component in spec.components
                if component.name not in {"Form", "Avatar"}
            ]
        }
    )
    assert category_coverage(without_forms) == ["Forms", "Avatars"]
    report = run_checklist(without_forms)
    assert report.missing_categories == ["Forms", "Avatars"]
    assert report.passed


def test_checklist_report_missing_categories_is_backward_compatible(
    base_spec: DesignSystemSpec,
) -> None:
    spec = enrich_spec(base_spec)
    payload = run_checklist(spec).model_dump(mode="json")
    assert payload["missing_categories"] == []
    legacy_payload = {key: value for key, value in payload.items() if key != "missing_categories"}
    restored = ChecklistReport.model_validate(legacy_payload)
    assert restored.missing_categories == []
