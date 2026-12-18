import copy
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from uiforge_design_system import (
    DesignSystemSpec,
    ExportPackage,
    ExportPathError,
    SpecValidationError,
    apply_patch,
    archive_export_package,
    build_export_package,
    check_export,
    validate_spec,
    write_export_package,
)
from uiforge_design_system.export.checks import astro_is_balanced, code_is_balanced


def component_names(spec: DesignSystemSpec) -> list[str]:
    return [component.name for component in spec.components]


def test_export_contains_expected_files(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    names = component_names(base_spec)
    expected = {
        "design-system.json",
        "manifest.json",
        "README.md",
        "react/tokens.css",
        "react/styles.css",
        "react/tailwind.config.ts",
        "react/index.ts",
        "react/components/index.ts",
        "react/demo/DemoPage.tsx",
        "astro/tokens.css",
        "astro/styles.css",
        "astro/tailwind.config.mjs",
        "astro/demo/DemoPage.astro",
    }
    expected |= {f"react/components/{name}.tsx" for name in names}
    expected |= {f"astro/components/{name}.astro" for name in names}
    assert expected <= set(package.files)
    assert len(names) >= 12
    react_components = [path for path in package.files if path.startswith("react/components/")]
    astro_components = [
        path
        for path in package.files
        if path.startswith("astro/components/") and path.endswith(".astro")
    ]
    assert len(react_components) == len(names) + 1
    assert len(astro_components) == len(names)
    manifest = package.manifest()
    assert manifest.targets == ["react", "astro"]
    assert manifest.incomplete is False
    assert manifest.issues == []
    assert manifest.missing_components == []
    assert manifest.name == base_spec.meta.name
    assert manifest.version == base_spec.meta.version
    assert manifest.schema_version == "1.0"
    assert manifest.demo_components == len(
        {section.component for section in base_spec.page_composition.sections}
    )
    assert check_export(package).ok


def test_design_system_json_matches_spec(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    stored = json.loads(package.files["design-system.json"])
    assert stored == base_spec.model_dump(mode="json")


def test_readme_contains_agent_contract(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    readme = package.files["README.md"]
    for phrase in (
        "design-system.json",
        "page_composition",
        "focus-visible",
        "prefers-reduced-motion",
        "manifest.json",
        "incomplete",
        "## Подключение React",
        "## Подключение Astro",
        base_spec.meta.name,
    ):
        assert phrase in readme


def test_tokens_and_tailwind_use_spec_tokens(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    tokens_css = package.files["react/tokens.css"]
    assert package.files["astro/tokens.css"] == tokens_css
    for fragment in (
        "--color-primary: #6d4dff;",
        "--color-background: #0b0b12;",
        "--radius-lg: 16px;",
        "--text-base: 16px;",
        "--shadow-glow:",
        "prefers-reduced-motion",
        '[data-theme="light"]',
        '[data-theme="dark"]',
    ):
        assert fragment in tokens_css
    react_config = package.files["react/tailwind.config.ts"]
    astro_config = package.files["astro/tailwind.config.mjs"]
    for config in (react_config, astro_config):
        assert 'primary: "var(--color-primary)"' in config
        assert 'tablet: "768px"' in config
        assert 'desktop: "1024px"' in config
        assert 'wide: "1440px"' in config
        assert '"fade-in"' in config
        assert "export default config;" in config


def test_breakpoints_come_from_spec(base_spec: DesignSystemSpec) -> None:
    patched = apply_patch(
        base_spec,
        [{"op": "replace", "path": "/tokens/breakpoints/tablet", "value": 800}],
    )
    assert patched.applied
    package = build_export_package(patched.spec)
    assert 'tablet: "800px"' in package.files["react/tailwind.config.ts"]


def test_targets_subset(base_spec: DesignSystemSpec) -> None:
    react_only = build_export_package(base_spec, ["react"])
    assert react_only.manifest().targets == ["react"]
    assert not any(path.startswith("astro/") for path in react_only.files)
    assert "## Подключение Astro" not in react_only.files["README.md"]
    astro_only = build_export_package(base_spec, ["astro"])
    assert astro_only.manifest().targets == ["astro"]
    assert not any(path.startswith("react/") for path in astro_only.files)
    assert "## Подключение React" not in astro_only.files["README.md"]
    deduped = build_export_package(base_spec, ["react", "react"])
    assert deduped.manifest().targets == ["react"]
    with pytest.raises(ValueError):
        build_export_package(base_spec, [])


def test_trimmed_spec_export(trimmed_spec: DesignSystemSpec) -> None:
    package = build_export_package(trimmed_spec)
    names = component_names(trimmed_spec)
    assert len(names) == 12
    for name in names:
        assert f"react/components/{name}.tsx" in package.files
        assert f"astro/components/{name}.astro" in package.files
    manifest = package.manifest()
    assert manifest.incomplete is False
    assert manifest.demo_components == 12
    button_tsx = package.files["react/components/Button.tsx"]
    assert 'export type ButtonVariant = "primary" | "secondary";' in button_tsx
    assert '"ghost"' not in button_tsx
    button_astro = package.files["astro/components/Button.astro"]
    assert 'variant?: "primary" | "secondary";' in button_astro
    assert '"ghost"' not in button_astro
    assert check_export(package).ok


def test_check_export_marks_incomplete(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    del package.files["react/components/Button.tsx"]
    del package.files["astro/components/Button.astro"]
    report = check_export(package)
    assert not report.ok
    assert report.incomplete
    assert set(report.missing_components) == {"react/Button", "astro/Button"}
    manifest = package.manifest()
    assert manifest.incomplete is True
    assert set(manifest.missing_components) == {"react/Button", "astro/Button"}


def test_check_export_detects_missing_export(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    package.files["react/components/Button.tsx"] = "const value = 1;\n"
    report = check_export(package)
    assert not report.ok
    assert not report.incomplete
    assert any("нет экспорта" in issue for issue in report.issues)
    assert package.manifest().issues == list(report.issues)


def test_check_export_detects_unbalanced_tsx(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    package.files["react/components/Button.tsx"] = "export function Button() {\n"
    report = check_export(package)
    assert not report.ok
    assert any("скобки" in issue for issue in report.issues)


def test_check_export_detects_broken_astro(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    package.files["astro/components/Button.astro"] = "---\nconst value = 1;\n---\n<div>\n"
    report = check_export(package)
    assert not report.ok
    assert any("разметка" in issue for issue in report.issues)
    package.files["astro/components/Button.astro"] = "const value = 1;\n"
    report = check_export(package)
    assert not report.ok
    assert any("frontmatter" in issue for issue in report.issues)


def test_code_balance_helpers() -> None:
    assert code_is_balanced('const value = "(";\n')
    assert code_is_balanced("const value = `)`;\n")
    assert code_is_balanced("// (\nconst value = 1;\n")
    assert code_is_balanced("/* [ */ const value = 1;\n")
    assert not code_is_balanced("const value = (;\n")
    assert not code_is_balanced("const value = 'unterminated;\n")
    assert astro_is_balanced("---\nconst value = 1;\n---\n<div>ok</div>\n")
    assert not astro_is_balanced("---\nconst value = 1;\n---\n<div>\n")
    assert not astro_is_balanced("<div></div>\n")


def test_write_export_package(base_spec: DesignSystemSpec, tmp_path: Path) -> None:
    package = build_export_package(base_spec)
    destination = write_export_package(package, tmp_path / "export")
    assert (destination / "design-system.json").is_file()
    assert (destination / "README.md").read_text(encoding="utf-8") == package.files["README.md"]
    assert (destination / "react/components/Button.tsx").read_text(encoding="utf-8") == (
        package.files["react/components/Button.tsx"]
    )
    assert (destination / "astro/demo/DemoPage.astro").is_file()


def test_archive_export_package(base_spec: DesignSystemSpec, tmp_path: Path) -> None:
    package = build_export_package(base_spec)
    archive_path = archive_export_package(package, tmp_path / "export.zip")
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.namelist() == sorted(package.files)
        assert (
            archive.read("design-system.json").decode("utf-8")
            == package.files["design-system.json"]
        )
        for name in archive.namelist():
            assert not name.startswith("/")
            assert ".." not in name.split("/")


def test_write_and_archive_reject_unsafe_paths(
    base_spec: DesignSystemSpec,
    tmp_path: Path,
) -> None:
    package = build_export_package(base_spec)
    unsafe_paths = [
        "../escape.txt",
        "/tmp/escape.txt",
        "react/../../escape.txt",
        "react\\..\\escape.txt",
        "C:\\escape.txt",
        "react//Button.tsx",
        "react/./Button.tsx",
        "",
    ]
    for index, bad_path in enumerate(unsafe_paths):
        unsafe = ExportPackage(
            spec=package.spec,
            files={**package.files, bad_path: "evil"},
            targets=package.targets,
        )
        with pytest.raises(ExportPathError):
            write_export_package(unsafe, tmp_path / f"out-{index}")
        with pytest.raises(ExportPathError):
            archive_export_package(unsafe, tmp_path / f"out-{index}.zip")
    assert list(tmp_path.iterdir()) == []


def test_malicious_values_are_escaped_in_output(
    trimmed_payload: dict[str, Any],
) -> None:
    malicious = '"><script>alert(1)</script><img src=x onerror=alert(1)>'
    payload = copy.deepcopy(trimmed_payload)
    payload["meta"]["name"] = malicious
    payload["components"][0]["description"] = malicious
    payload["components"][0]["responsive"]["mobile"] = malicious
    payload["components"][0]["a11y"]["keyboard"] = malicious
    payload["page_composition"]["sections"][0]["title"] = malicious
    payload["page_composition"]["rules"][0] = malicious
    result = validate_spec(payload)
    assert result.spec is not None
    package = build_export_package(result.spec)
    for path, content in package.files.items():
        if path in {"design-system.json", "manifest.json"}:
            continue
        assert "<script>alert(1)</script>" not in content
    readme = package.files["README.md"]
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in readme
    demo = package.files["react/demo/DemoPage.tsx"]
    assert "\\u003cscript\\u003e" in demo
    astro_demo = package.files["astro/demo/DemoPage.astro"]
    assert "\\u003cscript\\u003e" in astro_demo
    assert check_export(package).ok


def test_injection_values_rejected_by_validation(spec_payload: dict[str, Any]) -> None:
    cases = [
        ("/tokens/colors/dark/primary", "#fff;}</style><script>alert(1)</script>"),
        ("/tokens/typography/families/body", "Inter; } body { background: url(evil)"),
        ("/tokens/motion/easings/standard", "cubic-bezier(0,0,0,1); } body{"),
        ("/tokens/shadows/sm/color", "red; } body { background: url(evil)"),
    ]
    for pointer, value in cases:
        payload = copy.deepcopy(spec_payload)
        tokens = pointer.split("/")[1:]
        target: Any = payload
        for key in tokens[:-1]:
            target = target[key]
        target[tokens[-1]] = value
        result = validate_spec(payload)
        assert result.spec is None
        assert result.errors
    variants_payload = copy.deepcopy(spec_payload)
    variants_payload["components"][0]["variants"] = ["primary", 'x" onload="alert(1)']
    assert validate_spec(variants_payload).spec is None


def test_build_revalidates_mutated_spec(base_spec: DesignSystemSpec) -> None:
    spec = base_spec.model_copy(deep=True)
    spec.tokens.colors.dark.primary = "bad"
    with pytest.raises(SpecValidationError):
        build_export_package(spec)


def test_export_contains_valid_tsconfig(base_spec: DesignSystemSpec) -> None:
    package = build_export_package(base_spec)
    for path in ("tsconfig.json", "react/tsconfig.json"):
        assert path in package.files
        payload = json.loads(package.files[path])
        options = payload["compilerOptions"]
        assert options["jsx"] == "react-jsx"
        assert options["strict"] is True
        assert options["moduleResolution"] == "bundler"
        assert "DOM" in options["lib"]
    react_include = json.loads(package.files["react/tsconfig.json"])["include"]
    assert {"components", "demo", "lib"} <= set(react_include)
    assert "react/vite-env.d.ts" in package.files
    package.files["react/tsconfig.json"] = "{ broken"
    report = check_export(package)
    assert any("tsconfig.json" in issue for issue in report.issues)
