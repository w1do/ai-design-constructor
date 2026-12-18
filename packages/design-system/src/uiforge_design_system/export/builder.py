import json
import re
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

from jinja2 import Environment

from ..categories import COMPONENT_CATEGORIES, category_of
from ..checklist import ChecklistReport, run_checklist
from ..colors import css_color_with_alpha
from ..models import (
    FONT_SIZE_KEYS,
    FONT_WEIGHT_KEYS,
    LINE_HEIGHT_KEYS,
    ColorScheme,
    DesignSystemSpec,
    ShadowSpec,
)
from ..templating import TEMPLATES_DIR, build_template_env
from ..validation import SpecValidationError, validate_spec
from .checks import check_export
from .package import TARGETS, ExportPackage, ExportPathError, Target, build_manifest

COLOR_VARIABLES: tuple[tuple[str, str], ...] = (
    ("background", "background"),
    ("surface", "surface"),
    ("surface_elevated", "surface-elevated"),
    ("text_primary", "text-primary"),
    ("text_secondary", "text-secondary"),
    ("text_muted", "text-muted"),
    ("primary", "primary"),
    ("primary_hover", "primary-hover"),
    ("primary_foreground", "primary-foreground"),
    ("secondary", "secondary"),
    ("secondary_foreground", "secondary-foreground"),
    ("border", "border"),
    ("success", "success"),
    ("warning", "warning"),
    ("danger", "danger"),
    ("focus_ring", "focus-ring"),
    ("overlay", "overlay"),
)
SPACING_FIELDS: tuple[str, ...] = (
    "none",
    "xs",
    "sm",
    "md",
    "lg",
    "xl",
    "xxl",
    "xxxl",
)
RADII_FIELDS: tuple[str, ...] = ("none", "sm", "md", "lg", "xl", "full")
DURATION_FIELDS: tuple[str, ...] = ("fast", "normal", "slow")
EASING_FIELDS: tuple[str, ...] = ("standard", "emphasized")
SHADOW_FIELDS: tuple[str, ...] = ("sm", "md", "lg", "xl", "glow")
DRIVE_LETTER = re.compile(r"^[A-Za-z]:")


def _shadow_value(shadow: ShadowSpec | None) -> str:
    if shadow is None:
        return "none"
    color = css_color_with_alpha(shadow.color, shadow.opacity)
    return f"{shadow.offset_x} {shadow.offset_y} {shadow.blur} {shadow.spread} {color}"


def _scheme_rows(scheme: ColorScheme) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for attribute, css_name in COLOR_VARIABLES:
        value = getattr(scheme, attribute)
        if attribute == "overlay":
            value = css_color_with_alpha(value, 0.65)
        rows.append({"name": css_name, "value": value})
    return rows


def _token_context(spec: DesignSystemSpec) -> dict[str, Any]:
    tokens = spec.tokens
    typography = tokens.typography
    theme = spec.meta.default_theme
    default_scheme = tokens.colors.dark if theme == "dark" else tokens.colors.light
    alternate_scheme = tokens.colors.light if theme == "dark" else tokens.colors.dark
    return {
        "default_theme": theme,
        "alternate_theme": "light" if theme == "dark" else "dark",
        "color_rows_default": _scheme_rows(default_scheme),
        "color_rows_alternate": _scheme_rows(alternate_scheme),
        "fonts": {
            "heading": typography.families.heading,
            "body": typography.families.body,
            "mono": typography.families.mono,
        },
        "sizes": [{"key": key, "value": typography.sizes[key]} for key in FONT_SIZE_KEYS],
        "line_heights": [
            {"key": key, "value": typography.line_heights[key]} for key in LINE_HEIGHT_KEYS
        ],
        "weights": [{"key": key, "value": typography.weights[key]} for key in FONT_WEIGHT_KEYS],
        "spacing": [
            {"name": name, "value": getattr(tokens.spacing, name)} for name in SPACING_FIELDS
        ],
        "radii": [{"name": name, "value": getattr(tokens.radii, name)} for name in RADII_FIELDS],
        "shadows": [
            {
                "name": name,
                "value": _shadow_value(getattr(tokens.shadows, name)),
            }
            for name in SHADOW_FIELDS
        ],
        "durations": [
            {"name": name, "value": getattr(tokens.motion.durations, name)}
            for name in DURATION_FIELDS
        ],
        "easings": [
            {"name": name, "value": getattr(tokens.motion.easings, name)} for name in EASING_FIELDS
        ],
        "breakpoints": {
            "mobile": tokens.breakpoints.mobile,
            "tablet": tokens.breakpoints.tablet,
            "desktop": tokens.breakpoints.desktop,
            "wide": tokens.breakpoints.wide,
        },
        "focus_ring_width": spec.accessibility.focus_ring_width,
        "focus_ring_offset": spec.accessibility.focus_ring_offset,
        "touch_target": spec.accessibility.touch_target_min,
    }


def _template_context(spec: DesignSystemSpec) -> dict[str, Any]:
    sections = sorted(
        spec.page_composition.sections,
        key=lambda section: (section.order, section.id),
    )
    return {
        **_token_context(spec),
        "brand_name": spec.meta.name,
        "theme": spec.meta.default_theme,
        "component_names": [component.name for component in spec.components],
        "component_variants": {
            component.name: list(component.variants) for component in spec.components
        },
        "sections": [
            {
                "id": section.id,
                "title": section.title,
                "component": section.component,
                "variant": section.variant,
                "order": section.order,
                "purpose": section.purpose,
                "file": section.component.lower(),
            }
            for section in sections
        ],
        "demo_component_names": sorted({section.component for section in sections}),
        "demo_component_count": len({section.component for section in sections}),
        "component_states": {
            component.name: list(component.states) for component in spec.components
        },
        "component_categories": [
            {
                "name": category,
                "components": [
                    {
                        "name": component.name,
                        "variants": list(component.variants),
                        "states": list(component.states),
                    }
                    for component in spec.components
                    if component.name in names
                ],
            }
            for category, names in COMPONENT_CATEGORIES.items()
        ],
    }


def _package_json(environment: Environment) -> str:
    return _render(environment, "base/package.json.j2", {})


def _asset_report_payload(
    spec: DesignSystemSpec,
    assets_report: Mapping[str, Any] | None,
) -> dict[str, Any]:
    if assets_report is not None:
        return dict(assets_report)
    requested = 0
    resolved = 0
    degraded: list[dict[str, str]] = []
    mcp_available = False
    for component in spec.components:
        for asset in component.assets:
            requested += 1
            if asset.source == "media-assets" and asset.url:
                resolved += 1
                mcp_available = True
            else:
                if asset.source == "media-assets":
                    mcp_available = True
                reason = asset.fallback_reason or (
                    "asset_url_missing"
                    if asset.source == "media-assets"
                    else f"{asset.source}_fallback"
                )
                degraded.append(
                    {
                        "component": component.name,
                        "kind": asset.type,
                        "reason": reason,
                        "fallback": asset.id,
                    }
                )
    return {
        "requested": requested,
        "resolved": resolved,
        "degraded": degraded,
        "mcp_available": mcp_available,
    }


def _checklist_report_payload(
    spec: DesignSystemSpec,
    checklist_report: ChecklistReport | Mapping[str, Any] | None,
) -> dict[str, Any]:
    if checklist_report is None:
        return run_checklist(spec).model_dump(mode="json")
    if isinstance(checklist_report, ChecklistReport):
        return checklist_report.model_dump(mode="json")
    return dict(checklist_report)


def _json_report(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _component_context(
    context: dict[str, Any],
    component: Any,
) -> dict[str, Any]:
    return {
        **context,
        "variants": list(component.variants),
        "visual": component.visual,
        "assets": component.assets,
        "category": category_of(component.name),
    }


def _validate_targets(targets: Sequence[Target]) -> tuple[Target, ...]:
    if not targets:
        raise ValueError("Нужен хотя бы один таргет: react или astro")
    selected: list[Target] = []
    for target in targets:
        if target not in TARGETS:
            raise ValueError(f"Неизвестный таргет экспорта: {target}")
        if target not in selected:
            selected.append(target)
    return tuple(selected)


def _json_spec(spec: DesignSystemSpec) -> str:
    return json.dumps(spec.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"


def _render(environment: Environment, template: str, context: dict[str, Any]) -> str:
    return environment.get_template(template).render(**context)


def _build_react(
    spec: DesignSystemSpec,
    files: dict[str, str],
    context: dict[str, Any],
    environment: Environment,
) -> None:
    files["react/styles.css"] = _render(environment, "base/styles.css.j2", context)
    files["react/tailwind.config.ts"] = _render(
        environment,
        "react/tailwind.config.ts.j2",
        context,
    )
    files["react/lib/motion.tsx"] = (TEMPLATES_DIR / "react/lib/motion.tsx").read_text(
        encoding="utf-8"
    )
    files["react/package.json"] = _package_json(environment)
    files["react/tsconfig.json"] = _render(
        environment,
        "base/tsconfig.json.j2",
        {**context, "tsconfig_include": ["components", "demo", "lib", "vite-env.d.ts"]},
    )
    files["react/vite-env.d.ts"] = (TEMPLATES_DIR / "react/vite-env.d.ts").read_text(
        encoding="utf-8"
    )
    for component in spec.components:
        files[f"react/components/{component.name}.tsx"] = _render(
            environment,
            f"react/components/{component.name}.tsx.j2",
            _component_context(context, component),
        )
    files["react/components/index.ts"] = _render(
        environment,
        "react/components/index.ts.j2",
        context,
    )
    files["react/index.ts"] = _render(environment, "react/index.ts.j2", context)
    files["react/demo/DemoPage.tsx"] = _render(
        environment,
        "react/demo/DemoPage.tsx.j2",
        context,
    )


def _build_astro(
    spec: DesignSystemSpec,
    files: dict[str, str],
    context: dict[str, Any],
    environment: Environment,
) -> None:
    files["astro/styles.css"] = _render(environment, "base/styles.css.j2", context)
    files["astro/tailwind.config.mjs"] = _render(
        environment,
        "astro/tailwind.config.mjs.j2",
        context,
    )
    files["astro/lib/motion.ts"] = (TEMPLATES_DIR / "astro/lib/motion.ts").read_text(
        encoding="utf-8"
    )
    files["astro/package.json"] = _package_json(environment)
    for component in spec.components:
        files[f"astro/components/{component.name}.astro"] = _render(
            environment,
            f"astro/components/{component.name}.astro.j2",
            _component_context(context, component),
        )
    files["astro/demo/DemoPage.astro"] = _render(
        environment,
        "astro/demo/DemoPage.astro.j2",
        context,
    )
    files["astro/pages/demo.astro"] = _render(
        environment,
        "astro/pages/demo.astro.j2",
        context,
    )


def build_export_package(
    spec: DesignSystemSpec,
    targets: Sequence[Target] = TARGETS,
    checklist_report: ChecklistReport | Mapping[str, Any] | None = None,
    assets_report: Mapping[str, Any] | None = None,
) -> ExportPackage:
    result = validate_spec(spec)
    if result.spec is None:
        raise SpecValidationError(result.errors)
    validated = result.spec
    selected = _validate_targets(targets)
    environment = build_template_env(autoescape=False)
    context = _template_context(validated)
    files: dict[str, str] = {
        "design-system.json": _json_spec(validated),
        "package.json": _package_json(environment),
        "checklist-report.json": _json_report(
            _checklist_report_payload(validated, checklist_report)
        ),
        "assets-report.json": _json_report(_asset_report_payload(validated, assets_report)),
        "manifest.json": (
            json.dumps(
                build_manifest(validated, selected).model_dump(mode="json"),
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        ),
    }
    if "react" in selected:
        _build_react(validated, files, context, environment)
        files["tsconfig.json"] = _render(
            environment,
            "base/tsconfig.json.j2",
            {
                **context,
                "tsconfig_include": [
                    "react/components",
                    "react/demo",
                    "react/lib",
                    "react/vite-env.d.ts",
                ],
            },
        )
    if "astro" in selected:
        _build_astro(validated, files, context, environment)
    tokens_css = _render(environment, "base/tokens.css.j2", context)
    for target in selected:
        files[f"{target}/tokens.css"] = tokens_css
    readme_environment = build_template_env(autoescape=True)
    files["README.md"] = _render(
        readme_environment,
        "README.md.j2",
        {**context, "spec": validated, "targets": list(selected)},
    )
    package = ExportPackage(spec=validated, files=files, targets=selected)
    check_export(package)
    return package


def _safe_relative_path(raw: str) -> PurePosixPath:
    if not raw or "\x00" in raw or "\\" in raw:
        raise ExportPathError(f"Недопустимый путь в пакете: {raw!r}")
    if raw.startswith("/") or DRIVE_LETTER.match(raw):
        raise ExportPathError(f"Путь должен быть относительным: {raw!r}")
    pure = PurePosixPath(raw)
    if any(part in {"", ".", ".."} for part in pure.parts) or str(pure) != raw:
        raise ExportPathError(f"Путь выходит за пределы пакета или не нормализован: {raw!r}")
    return pure


def validated_package_paths(package: ExportPackage) -> dict[str, PurePosixPath]:
    return {raw: _safe_relative_path(raw) for raw in package.files}


def write_export_package(package: ExportPackage, destination: Path) -> Path:
    paths = validated_package_paths(package)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    for raw, pure in paths.items():
        target = destination.joinpath(*pure.parts)
        if not target.resolve().is_relative_to(root):
            raise ExportPathError(f"Путь выходит за пределы каталога экспорта: {raw!r}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(package.files[raw], encoding="utf-8", newline="\n")
    return destination


def archive_export_package(package: ExportPackage, archive_path: Path) -> Path:
    paths = validated_package_paths(package)
    archive_path = Path(archive_path)
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for raw in sorted(paths):
            info = zipfile.ZipInfo(
                filename=str(paths[raw]),
                date_time=(2020, 1, 1, 0, 0, 0),
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, package.files[raw])
    return archive_path
