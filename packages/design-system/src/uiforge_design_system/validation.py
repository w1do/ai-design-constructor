from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import jsonpatch
from jsonpatch import JsonPatchException
from pydantic import ValidationError

from .colors import contrast_ratio
from .models import (
    MIN_COMPONENTS,
    MIN_DEMO_COMPONENTS,
    ComponentSpec,
    DesignSystemSpec,
    TokenSet,
)

ERROR_CODES: dict[str, str] = {
    "missing": "missing",
    "extra_forbidden": "unknown_key",
    "literal_error": "invalid_value",
    "string_pattern_mismatch": "invalid_format",
    "string_too_short": "too_short",
    "string_too_long": "too_long",
    "too_short": "too_short",
    "too_long": "too_long",
    "greater_than_equal": "out_of_range",
    "less_than_equal": "out_of_range",
    "greater_than": "out_of_range",
    "less_than": "out_of_range",
    "multiple_of": "invalid_value",
    "value_error": "invalid_value",
    "dict_type": "invalid_type",
    "list_type": "invalid_type",
    "string_type": "invalid_type",
    "int_type": "invalid_type",
    "float_type": "invalid_type",
    "bool_type": "invalid_type",
    "model_attributes_type": "invalid_type",
}

CONTRAST_PAIRS: tuple[tuple[str, str], ...] = (
    ("text_primary", "background"),
    ("text_primary", "surface"),
    ("text_secondary", "background"),
    ("text_secondary", "surface"),
    ("text_muted", "background"),
    ("primary_foreground", "primary"),
    ("danger", "surface"),
    ("success", "surface"),
    ("warning", "surface"),
)


@dataclass(frozen=True)
class SpecIssue:
    path: str
    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    spec: DesignSystemSpec | None
    errors: tuple[SpecIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.errors and self.spec is not None


@dataclass(frozen=True)
class PatchResult:
    spec: DesignSystemSpec
    errors: tuple[SpecIssue, ...]
    applied: bool


class SpecValidationError(ValueError):
    def __init__(self, errors: Sequence[SpecIssue]) -> None:
        self.errors = tuple(errors)
        summary = "; ".join(f"{issue.path}: {issue.message}" for issue in errors)
        super().__init__(summary or "Спецификация не прошла валидацию")


def _format_path(location: Sequence[str | int]) -> str:
    return ".".join(str(part) for part in location)


def _clean_message(message: str) -> str:
    prefix = "Value error, "
    return message[len(prefix) :] if message.startswith(prefix) else message


def validation_issues(
    error: ValidationError,
    code: str | None = None,
) -> tuple[SpecIssue, ...]:
    issues: list[SpecIssue] = []
    for item in error.errors():
        kind = str(item["type"])
        issues.append(
            SpecIssue(
                path=_format_path(item["loc"]),
                code=code if code is not None else ERROR_CODES.get(kind, "invalid_value"),
                message=_clean_message(str(item["msg"])),
            )
        )
    return tuple(issues)


def _resolve_token(tokens: TokenSet, path: str) -> bool:
    current: Any = tokens.model_dump(mode="python")
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return False
        current = current[part]
    return True


def _contrast_issues(spec: DesignSystemSpec) -> list[SpecIssue]:
    issues: list[SpecIssue] = []
    required = spec.accessibility.min_contrast
    for theme in ("light", "dark"):
        scheme = getattr(spec.tokens.colors, theme)
        for foreground, background in CONTRAST_PAIRS:
            foreground_value = getattr(scheme, foreground)
            background_value = getattr(scheme, background)
            ratio = contrast_ratio(foreground_value, background_value)
            if ratio + 1e-9 < required:
                issues.append(
                    SpecIssue(
                        path=f"tokens.colors.{theme}.{foreground}",
                        code="contrast",
                        message=(
                            f"Контраст {foreground} к {background} равен {ratio:.2f}, "
                            f"требуется не меньше {required:g}"
                        ),
                    )
                )
    return issues


def _component_issues(spec: DesignSystemSpec) -> list[SpecIssue]:
    issues: list[SpecIssue] = []
    if len(spec.components) < MIN_COMPONENTS:
        issues.append(
            SpecIssue(
                path="components",
                code="too_few_components",
                message=f"Нужно не меньше {MIN_COMPONENTS} компонентов",
            )
        )
    seen: set[str] = set()
    for index, component in enumerate(spec.components):
        if component.name in seen:
            issues.append(
                SpecIssue(
                    path=f"components.{index}.name",
                    code="duplicate_component",
                    message=f"Компонент {component.name} уже описан",
                )
            )
        seen.add(component.name)
        if component.a11y.min_contrast + 1e-9 < spec.accessibility.min_contrast:
            issues.append(
                SpecIssue(
                    path=f"components.{index}.a11y.min_contrast",
                    code="contrast",
                    message=(
                        f"Контраст компонента {component.name} ниже минимального "
                        f"{spec.accessibility.min_contrast:g}"
                    ),
                )
            )
        for token_index, token in enumerate(component.tokens):
            if not _resolve_token(spec.tokens, token):
                issues.append(
                    SpecIssue(
                        path=f"components.{index}.tokens.{token_index}",
                        code="unknown_token",
                        message=f"Токен {token} не найден",
                    )
                )
    return issues


def _page_issues(spec: DesignSystemSpec) -> list[SpecIssue]:
    issues: list[SpecIssue] = []
    components: dict[str, ComponentSpec] = {
        component.name: component for component in spec.components
    }
    section_ids: set[str] = set()
    section_orders: set[int] = set()
    used_components: set[str] = set()
    for index, section in enumerate(spec.page_composition.sections):
        prefix = f"page_composition.sections.{index}"
        if section.id in section_ids:
            issues.append(
                SpecIssue(
                    path=f"{prefix}.id",
                    code="duplicate_section_id",
                    message=f"Секция {section.id} уже есть",
                )
            )
        section_ids.add(section.id)
        if section.order in section_orders:
            issues.append(
                SpecIssue(
                    path=f"{prefix}.order",
                    code="duplicate_section_order",
                    message=f"Порядковый номер {section.order} уже занят",
                )
            )
        section_orders.add(section.order)
        component = components.get(section.component)
        if component is None:
            issues.append(
                SpecIssue(
                    path=f"{prefix}.component",
                    code="unknown_component",
                    message=f"Компонент {section.component} не описан",
                )
            )
            continue
        used_components.add(section.component)
        if section.variant not in component.variants:
            issues.append(
                SpecIssue(
                    path=f"{prefix}.variant",
                    code="unknown_variant",
                    message=f"У компонента {section.component} нет варианта {section.variant}",
                )
            )
    if len(used_components) < MIN_DEMO_COMPONENTS:
        issues.append(
            SpecIssue(
                path="page_composition.sections",
                code="too_few_demo_components",
                message=(
                    f"Демо-страница должна показать не меньше {MIN_DEMO_COMPONENTS} компонентов"
                ),
            )
        )
    return issues


def _reference_issues(spec: DesignSystemSpec) -> list[SpecIssue]:
    summary = spec.references_summary
    if summary.count > 0 and summary.analysis is None:
        return [
            SpecIssue(
                path="references_summary.analysis",
                code="missing_reference_analysis",
                message="При наличии референсов нужен агрегированный анализ",
            )
        ]
    if summary.count == 0 and summary.analysis is not None:
        return [
            SpecIssue(
                path="references_summary.analysis",
                code="unexpected_reference_analysis",
                message="Анализ не может существовать без референсов",
            )
        ]
    return []


def _semantic_issues(spec: DesignSystemSpec) -> list[SpecIssue]:
    issues = _component_issues(spec)
    issues.extend(_contrast_issues(spec))
    issues.extend(_page_issues(spec))
    issues.extend(_reference_issues(spec))
    return issues


def validate_spec(payload: Mapping[str, Any] | DesignSystemSpec) -> ValidationResult:
    if isinstance(payload, DesignSystemSpec):
        document = payload.model_dump(mode="json")
    elif isinstance(payload, Mapping):
        document = dict(payload)
    else:
        issue = SpecIssue(
            path="",
            code="invalid_payload",
            message="Спецификация должна быть объектом",
        )
        return ValidationResult(spec=None, errors=(issue,))
    try:
        spec = DesignSystemSpec.model_validate(document)
    except ValidationError as error:
        return ValidationResult(spec=None, errors=validation_issues(error))
    issues = _semantic_issues(spec)
    if issues:
        return ValidationResult(spec=None, errors=tuple(issues))
    return ValidationResult(spec=spec, errors=())


def apply_patch(
    spec: DesignSystemSpec,
    patch: jsonpatch.JsonPatch | Sequence[Mapping[str, Any]],
) -> PatchResult:
    try:
        operations = patch if isinstance(patch, jsonpatch.JsonPatch) else jsonpatch.JsonPatch(patch)
    except (JsonPatchException, TypeError, ValueError) as error:
        issue = SpecIssue(path="", code="invalid_patch", message=str(error))
        return PatchResult(spec=spec, errors=(issue,), applied=False)
    try:
        document = operations.apply(spec.model_dump(mode="json"))
    except (JsonPatchException, TypeError, ValueError) as error:
        issue = SpecIssue(path="", code="patch_failed", message=str(error))
        return PatchResult(spec=spec, errors=(issue,), applied=False)
    result = validate_spec(document)
    if result.spec is None:
        return PatchResult(spec=spec, errors=result.errors, applied=False)
    return PatchResult(spec=result.spec, errors=(), applied=True)
