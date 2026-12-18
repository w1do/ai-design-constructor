import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from .colors import Color
from .models import (
    COMPONENT_VARIANTS,
    PROJECT_TYPES,
    ComponentName,
    ConflictNote,
    ConflictResolution,
    DesignSystemSpec,
    PlainText,
    ProjectType,
    ReferenceAnalysis,
    StateName,
    StrictModel,
    TokenSet,
    VariantName,
)
from .references import aggregate_reference_analyses
from .templating import build_template_env
from .validation import SpecIssue, SpecValidationError, validate_spec, validation_issues

REQUIRED_SECTIONS: tuple[str, ...] = (
    "visual",
    "components",
    "behavior",
    "accessibility",
    "page_composition",
    "json_spec",
)

REFERENCE_WINS_FIELDS: tuple[str, ...] = (
    "colors",
    "typography",
    "shapes",
    "density",
    "animations",
    "spacing",
    "radii",
    "shadows",
    "motion",
    "breakpoints",
    "default_theme",
    "accessibility",
)

PROMPT_WINS_FIELDS: tuple[str, ...] = (
    "project_type",
    "components",
    "page_composition",
)

OpenSpecText = Annotated[PlainText, Field(min_length=1, max_length=2000)]
ShortText = Annotated[PlainText, Field(min_length=1, max_length=500)]
SectionId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
PageOrder = Annotated[int, Field(ge=0, le=200)]


class PromptMessage(StrictModel):
    role: Literal["system", "user"]
    content: str


class OpenSpecVisual(StrictModel):
    summary: OpenSpecText
    palette: Annotated[list[Color], Field(min_length=1, max_length=20)]
    typography: OpenSpecText
    shapes: OpenSpecText
    density: OpenSpecText
    animations: Annotated[list[str], Field(max_length=20)] = Field(default_factory=list)


class OpenSpecComponent(StrictModel):
    name: ComponentName
    purpose: ShortText
    variants: Annotated[list[VariantName], Field(min_length=1, max_length=20)]
    states: Annotated[list[StateName], Field(min_length=1, max_length=6)]
    accessibility: ShortText


class OpenSpecBehavior(StrictModel):
    component: ComponentName
    summary: OpenSpecText
    states: Annotated[list[StateName], Field(min_length=1, max_length=6)]


class OpenSpecAccessibility(StrictModel):
    min_contrast: Annotated[float, Field(ge=4.5, le=21.0)]
    focus_visible: bool
    reduced_motion: bool
    requirements: Annotated[list[ShortText], Field(min_length=1, max_length=20)]

    @field_validator("focus_visible", "reduced_motion")
    @classmethod
    def _must_be_enabled(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Доступность требует focus_visible и reduced_motion")
        return value


class OpenSpecPageSection(StrictModel):
    id: SectionId
    title: Annotated[PlainText, Field(min_length=1, max_length=120)]
    component: ComponentName
    variant: VariantName
    order: PageOrder
    purpose: ShortText


class OpenSpecPageComposition(StrictModel):
    sections: Annotated[list[OpenSpecPageSection], Field(min_length=1, max_length=40)]
    rules: Annotated[list[ShortText], Field(min_length=1, max_length=20)]


class OpenSpecDocument(StrictModel):
    visual: OpenSpecVisual
    components: Annotated[list[OpenSpecComponent], Field(min_length=1, max_length=64)]
    behavior: Annotated[list[OpenSpecBehavior], Field(min_length=1, max_length=64)]
    accessibility: OpenSpecAccessibility
    page_composition: OpenSpecPageComposition
    conflicts: Annotated[list[ConflictNote], Field(max_length=30)] = Field(default_factory=list)
    json_spec: dict[str, Any]


@dataclass(frozen=True)
class OpenSpecParseResult:
    openspec: OpenSpecDocument | None
    spec: DesignSystemSpec | None
    errors: tuple[SpecIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.errors and self.openspec is not None and self.spec is not None

    @property
    def conflicts(self) -> tuple[ConflictNote, ...]:
        if self.openspec is None:
            return ()
        return tuple(self.openspec.conflicts)


def _extract_json_object(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    if not stripped:
        return None
    start = stripped.find("{")
    if start < 0:
        return None
    try:
        payload, _ = json.JSONDecoder().raw_decode(stripped[start:])
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def parse_openspec_response(text: str) -> OpenSpecParseResult:
    payload = _extract_json_object(text)
    if payload is None:
        issue = SpecIssue(
            path="",
            code="partial_response",
            message="Ответ LLM не содержит цельного JSON-объекта",
        )
        return OpenSpecParseResult(openspec=None, spec=None, errors=(issue,))
    missing = [section for section in REQUIRED_SECTIONS if section not in payload]
    if missing:
        issue = SpecIssue(
            path="",
            code="missing_sections",
            message="Не хватает обязательных разделов: " + ", ".join(missing),
        )
        return OpenSpecParseResult(openspec=None, spec=None, errors=(issue,))
    try:
        document = OpenSpecDocument.model_validate(payload)
    except ValidationError as error:
        issues = validation_issues(error, code="partial_response")
        return OpenSpecParseResult(openspec=None, spec=None, errors=issues)
    result = validate_spec(document.json_spec)
    if result.spec is None:
        return OpenSpecParseResult(openspec=None, spec=None, errors=result.errors)
    return OpenSpecParseResult(openspec=document, spec=result.spec, errors=())


def extract_json_spec(openspec: OpenSpecDocument | Mapping[str, Any]) -> DesignSystemSpec:
    if isinstance(openspec, OpenSpecDocument):
        raw: Any = openspec.json_spec
    else:
        raw = openspec.get("json_spec")
    if not isinstance(raw, Mapping):
        raise SpecValidationError(
            [
                SpecIssue(
                    path="json_spec",
                    code="missing_json_spec",
                    message="В OpenSpec нет объекта json_spec",
                )
            ]
        )
    result = validate_spec(raw)
    if result.spec is None:
        raise SpecValidationError(result.errors)
    return result.spec


def conflict_owner(field: str) -> ConflictResolution:
    normalized = field.strip().lower()
    if normalized.startswith("visual.") or normalized in REFERENCE_WINS_FIELDS:
        return "reference_wins"
    if (
        normalized.startswith("prompt.")
        or normalized in PROMPT_WINS_FIELDS
        or normalized.startswith("components.")
        or normalized.startswith("page_composition.")
    ):
        return "prompt_wins"
    raise ValueError(f"Поле {field} не относится ни к визуалу, ни к составу проекта")


def build_conflict_note(
    field: str,
    reference_value: str,
    prompt_value: str,
    note: str = "",
) -> ConflictNote:
    resolution = conflict_owner(field)
    if not note:
        note = (
            "Визуальные токены берутся из референса"
            if resolution == "reference_wins"
            else "Тип проекта и состав компонентов берутся из промта"
        )
    return ConflictNote(
        field=field.strip()[:80],
        reference_value=reference_value[:400],
        prompt_value=prompt_value[:400],
        resolution=resolution,
        note=note[:400],
    )


def _dump_summary(model: BaseModel) -> str:
    return json.dumps(
        model.model_dump(mode="json"),
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _color_summary(tokens: TokenSet) -> str:
    parts: list[str] = []
    for theme in ("light", "dark"):
        scheme = getattr(tokens.colors, theme)
        parts.append(
            f"{theme}: background {scheme.background}, primary {scheme.primary}, "
            f"text {scheme.text_primary}"
        )
    return "; ".join(parts)


def _visual_summaries(tokens: TokenSet) -> dict[str, str]:
    return {
        "colors": _color_summary(tokens),
        "typography": _dump_summary(tokens.typography),
        "spacing": _dump_summary(tokens.spacing),
        "radii": _dump_summary(tokens.radii),
        "shadows": _dump_summary(tokens.shadows),
        "motion": _dump_summary(tokens.motion),
        "breakpoints": _dump_summary(tokens.breakpoints),
    }


def _components_summary(spec: DesignSystemSpec) -> str:
    ordered = sorted(spec.components, key=lambda component: component.name)
    return ", ".join(f"{component.name}({'/'.join(component.variants)})" for component in ordered)


def _composition_summary(spec: DesignSystemSpec) -> str:
    ordered = sorted(spec.page_composition.sections, key=lambda section: section.order)
    return " > ".join(f"{section.component}:{section.variant}" for section in ordered)


def merge_design_systems(
    reference_visual: DesignSystemSpec,
    prompt_blueprint: DesignSystemSpec,
) -> DesignSystemSpec:
    conflicts: list[ConflictNote] = [
        *reference_visual.references_summary.conflicts,
        *prompt_blueprint.references_summary.conflicts,
    ]
    reference_visuals = _visual_summaries(reference_visual.tokens)
    prompt_visuals = _visual_summaries(prompt_blueprint.tokens)
    for field_name, reference_value in reference_visuals.items():
        prompt_value = prompt_visuals[field_name]
        if reference_value != prompt_value:
            conflicts.append(
                build_conflict_note(f"visual.{field_name}", reference_value, prompt_value)
            )
    reference_accessibility = _dump_summary(reference_visual.accessibility)
    prompt_accessibility = _dump_summary(prompt_blueprint.accessibility)
    if reference_accessibility != prompt_accessibility:
        conflicts.append(
            build_conflict_note(
                "visual.accessibility",
                reference_accessibility,
                prompt_accessibility,
            )
        )
    if reference_visual.meta.default_theme != prompt_blueprint.meta.default_theme:
        conflicts.append(
            build_conflict_note(
                "visual.default_theme",
                reference_visual.meta.default_theme,
                prompt_blueprint.meta.default_theme,
            )
        )
    if reference_visual.meta.project_type != prompt_blueprint.meta.project_type:
        conflicts.append(
            build_conflict_note(
                "project_type",
                reference_visual.meta.project_type,
                prompt_blueprint.meta.project_type,
            )
        )
    if _components_summary(reference_visual) != _components_summary(prompt_blueprint):
        conflicts.append(
            build_conflict_note(
                "components",
                _components_summary(reference_visual),
                _components_summary(prompt_blueprint),
            )
        )
    if _composition_summary(reference_visual) != _composition_summary(prompt_blueprint):
        conflicts.append(
            build_conflict_note(
                "page_composition",
                _composition_summary(reference_visual),
                _composition_summary(prompt_blueprint),
            )
        )
    meta = prompt_blueprint.meta.model_copy(
        update={"default_theme": reference_visual.meta.default_theme}
    )
    summary = reference_visual.references_summary.model_copy(update={"conflicts": conflicts[:30]})
    merged = DesignSystemSpec(
        meta=meta,
        tokens=reference_visual.tokens,
        components=prompt_blueprint.components,
        page_composition=prompt_blueprint.page_composition,
        accessibility=reference_visual.accessibility,
        references_summary=summary,
    )
    result = validate_spec(merged)
    if result.spec is None:
        raise SpecValidationError(result.errors)
    return result.spec


def _coerce_analysis(
    value: ReferenceAnalysis | Sequence[ReferenceAnalysis] | None,
) -> ReferenceAnalysis | None:
    if value is None:
        return None
    if isinstance(value, ReferenceAnalysis):
        return value
    items = list(value)
    if not items:
        return None
    return aggregate_reference_analyses(items)


def _json_block(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def render_openspec_prompt(
    user_prompt: str,
    references_analysis: ReferenceAnalysis | Sequence[ReferenceAnalysis] | None = None,
    project_type_hint: ProjectType | None = None,
    preset: DesignSystemSpec | None = None,
) -> list[PromptMessage]:
    prompt = user_prompt.strip()
    if not prompt:
        raise ValueError("Промт пользователя не должен быть пустым")
    if project_type_hint is not None and project_type_hint not in PROJECT_TYPES:
        raise ValueError(f"Неизвестный тип проекта: {project_type_hint}")
    analysis = _coerce_analysis(references_analysis)
    context: dict[str, Any] = {
        "user_prompt": prompt,
        "project_type_hint": project_type_hint or "не задан, определи по промту",
        "has_reference_analysis": analysis is not None,
        "reference_json": (
            _json_block(analysis.model_dump(mode="json")) if analysis is not None else ""
        ),
        "preset_name": preset.meta.name if preset is not None else "",
        "preset_json": (_json_block(preset.model_dump(mode="json")) if preset is not None else ""),
        "component_variants": [
            {"name": name, "variants": ", ".join(variants)}
            for name, variants in COMPONENT_VARIANTS.items()
        ],
        "project_types": ", ".join(PROJECT_TYPES),
    }
    environment = build_template_env(autoescape=False)
    system = environment.get_template("openspec/system.md.j2").render(**context)
    user = environment.get_template("openspec/user.md.j2").render(**context)
    return [
        PromptMessage(role="system", content=system),
        PromptMessage(role="user", content=user),
    ]
