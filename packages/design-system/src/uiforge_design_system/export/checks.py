import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser

from pydantic import ValidationError

from .package import ExportManifest, ExportPackage, Target, build_manifest

VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

OPENERS = {"(": ")", "[": "]", "{": "}"}
CLOSERS = {")": "(", "]": "[", "}": "{"}
EXPORTED_COMPONENT = re.compile(r"^export function [A-Za-z<]", re.MULTILINE)


@dataclass(frozen=True)
class ExportReport:
    ok: bool
    incomplete: bool
    missing_components: tuple[str, ...]
    issues: tuple[str, ...]


class TagBalanceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in VOID_ELEMENTS:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        return

    def handle_endtag(self, tag: str) -> None:
        if not self.stack:
            self.errors.append(f"лишний закрывающий тег </{tag}>")
            return
        if self.stack[-1] == tag:
            self.stack.pop()
            return
        if tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.stack.pop()
            if self.stack:
                self.stack.pop()
            self.errors.append(f"нарушен порядок закрытия тега </{tag}>")
            return
        self.errors.append(f"тег </{tag}> не открывался")


def code_is_balanced(source: str) -> bool:
    stack: list[str] = []
    state = "code"
    index = 0
    length = len(source)
    while index < length:
        char = source[index]
        following = source[index + 1] if index + 1 < length else ""
        if state == "code":
            if char == "/" and following == "/":
                state = "line_comment"
                index += 2
                continue
            if char == "/" and following == "*":
                state = "block_comment"
                index += 2
                continue
            if char == '"':
                state = "double"
            elif char == "'":
                state = "single"
            elif char == "`":
                state = "template"
            elif char in OPENERS:
                stack.append(char)
            elif char in CLOSERS:
                if not stack or stack.pop() != CLOSERS[char]:
                    return False
        elif state == "single":
            if char == "\\":
                index += 2
                continue
            if char == "'":
                state = "code"
            elif char == "\n":
                return False
        elif state == "double":
            if char == "\\":
                index += 2
                continue
            if char == '"':
                state = "code"
            elif char == "\n":
                return False
        elif state == "template":
            if char == "\\":
                index += 2
                continue
            if char == "`":
                state = "code"
        elif state == "line_comment":
            if char == "\n":
                state = "code"
        elif state == "block_comment":
            if char == "*" and following == "/":
                state = "code"
                index += 2
                continue
        index += 1
    return state in {"code", "line_comment"} and not stack


def _split_astro(source: str) -> tuple[str, str] | None:
    if not source.startswith("---\n"):
        return None
    end = source.find("\n---", 4)
    if end < 0:
        return None
    return source[4:end], source[end + 4 :]


def astro_is_balanced(source: str) -> bool:
    parts = _split_astro(source)
    if parts is None:
        return False
    frontmatter, markup = parts
    if not code_is_balanced(frontmatter):
        return False
    parser = TagBalanceParser()
    try:
        parser.feed(markup)
        parser.close()
    except Exception:
        return False
    return not parser.errors and not parser.stack


def _component_extension(target: Target) -> str:
    return "tsx" if target == "react" else "astro"


def _base_files(target: Target) -> tuple[str, ...]:
    if target == "react":
        return (
            "react/tokens.css",
            "react/styles.css",
            "react/tailwind.config.ts",
            "react/index.ts",
            "react/components/index.ts",
            "react/demo/DemoPage.tsx",
        )
    return (
        "astro/tokens.css",
        "astro/styles.css",
        "astro/tailwind.config.mjs",
        "astro/demo/DemoPage.astro",
    )


def _check_component(
    package: ExportPackage,
    target: Target,
    name: str,
) -> list[str]:
    path = f"{target}/components/{name}.{_component_extension(target)}"
    source = package.files.get(path)
    if source is None:
        return []
    if not source.strip():
        return [f"{path}: файл пустой"]
    issues: list[str] = []
    if target == "react":
        if not code_is_balanced(source):
            issues.append(f"{path}: несбалансированные скобки или строки")
        if not EXPORTED_COMPONENT.search(source):
            issues.append(f"{path}: нет экспорта компонента")
    else:
        if _split_astro(source) is None:
            issues.append(f"{path}: нет frontmatter")
        elif not astro_is_balanced(source):
            issues.append(f"{path}: несбалансированная разметка")
    return issues


def check_export(package: ExportPackage) -> ExportReport:
    issues: list[str] = []
    missing: list[str] = []
    manifest_payload = package.files.get("manifest.json")
    manifest: ExportManifest | None = None
    if manifest_payload is None:
        issues.append("manifest.json: файл отсутствует")
    else:
        try:
            manifest = ExportManifest.model_validate_json(manifest_payload)
        except (ValidationError, ValueError) as error:
            issues.append(f"manifest.json: не читается ({error})")
    if manifest is None:
        manifest = build_manifest(package.spec, package.targets)
    for target in package.targets:
        for required in _base_files(target):
            if required not in package.files:
                issues.append(f"{required}: файл отсутствует")
        for component in package.spec.components:
            path = f"{target}/components/{component.name}.{_component_extension(target)}"
            if path not in package.files:
                missing.append(f"{target}/{component.name}")
                continue
            issues.extend(_check_component(package, target, component.name))
    incomplete = bool(missing)
    updated = manifest.model_copy(
        update={
            "targets": list(package.targets),
            "components": {
                target: [component.name for component in package.spec.components]
                for target in package.targets
            },
            "demo_components": len(
                {section.component for section in package.spec.page_composition.sections}
            ),
            "incomplete": incomplete,
            "missing_components": missing,
            "issues": issues,
        }
    )
    package.files["manifest.json"] = (
        json.dumps(updated.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
    )
    return ExportReport(
        ok=not incomplete and not issues,
        incomplete=incomplete,
        missing_components=tuple(missing),
        issues=tuple(issues),
    )
