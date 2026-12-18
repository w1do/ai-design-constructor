import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from uiforge_design_system import (
    ExportPackage,
    build_export_package,
    check_export,
    validate_spec,
)

from app.core.contracts import CodeAgentResult

Target = Literal["react", "astro"]
TARGETS: tuple[Target, ...] = ("react", "astro")
COMPONENT_PATH = re.compile(r"^(react|astro)/components/([A-Za-z]+)\.(tsx|astro)$")


class CodeAgentError(Exception):
    def __init__(self, message: str, code: str = "component_build_failed") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _selected_targets(targets: Sequence[str]) -> tuple[Target, ...]:
    selected: list[Target] = []
    for target in targets:
        if target not in TARGETS:
            raise CodeAgentError(f"Неизвестный таргет экспорта: {target}")
        if target not in selected:
            selected.append(target)
    if not selected:
        raise CodeAgentError("Нужен хотя бы один таргет: react или astro")
    return tuple(selected)


def _result_from_package(
    package: ExportPackage, incomplete: bool, missing: tuple[str, ...], issues: tuple[str, ...]
) -> CodeAgentResult:
    return CodeAgentResult(
        files=dict(package.files),
        targets=tuple(package.targets),
        manifest=package.manifest().model_dump(mode="json"),
        incomplete=incomplete,
        missing_components=missing,
        issues=issues,
    )


class DeterministicCodeAgent:
    async def generate(
        self,
        *,
        openspec: Mapping[str, Any] | None,
        spec: Mapping[str, Any],
        targets: Sequence[str],
        checklist_report: Mapping[str, Any] | None = None,
        assets_report: Mapping[str, Any] | None = None,
    ) -> CodeAgentResult:
        validated = validate_spec(spec)
        if validated.spec is None:
            raise CodeAgentError("Спека не прошла валидацию перед генерацией компонентов")
        selected = _selected_targets(targets)
        package = build_export_package(
            validated.spec,
            selected,
            checklist_report=checklist_report,
            assets_report=assets_report,
        )
        manifest = package.manifest()
        return _result_from_package(
            package,
            manifest.incomplete,
            tuple(manifest.missing_components),
            tuple(manifest.issues),
        )


def _extract_files(text: str) -> dict[str, str]:
    start = text.find("{")
    if start < 0:
        raise CodeAgentError("Ответ кодового агента не содержит JSON")
    try:
        payload, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError as exc:
        raise CodeAgentError("Ответ кодового агента не разбирается как JSON") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("files"), dict):
        raise CodeAgentError("Ответ кодового агента не содержит объекта files")
    files: dict[str, str] = {}
    for raw_path, raw_content in payload["files"].items():
        if not isinstance(raw_path, str) or not isinstance(raw_content, str):
            raise CodeAgentError("Файлы кодового агента должны быть строками")
        if not COMPONENT_PATH.match(raw_path):
            raise CodeAgentError(f"Недопустимый путь файла компонента: {raw_path}")
        files[raw_path] = raw_content
    return files


class LlmCodeAgent:
    def __init__(self, llm: Any) -> None:
        self._llm = llm

    async def generate(
        self,
        *,
        openspec: Mapping[str, Any] | None,
        spec: Mapping[str, Any],
        targets: Sequence[str],
        checklist_report: Mapping[str, Any] | None = None,
        assets_report: Mapping[str, Any] | None = None,
    ) -> CodeAgentResult:
        validated = validate_spec(spec)
        if validated.spec is None:
            raise CodeAgentError("Спека не прошла валидацию перед генерацией компонентов")
        selected = _selected_targets(targets)
        base = build_export_package(
            validated.spec,
            selected,
            checklist_report=checklist_report,
            assets_report=assets_report,
        )
        names = [component.name for component in validated.spec.components]
        files = dict(base.files)
        for target in selected:
            extension = "tsx" if target == "react" else "astro"
            for name in names:
                files.pop(f"{target}/components/{name}.{extension}", None)
        prompt = {
            "openspec": openspec,
            "spec": validated.spec.model_dump(mode="json"),
            "targets": list(selected),
            "components": names,
        }
        messages = [
            {
                "role": "system",
                "content": (
                    "Ты кодовый агент UI Forge. Сгенерируй компоненты React на Tailwind "
                    "и Astro на Tailwind по OpenSpec и JSON-спеке. Верни только JSON-объект "
                    '{"files": {"react/components/Button.tsx": "...", '
                    '"astro/components/Button.astro": "..."}} '
                    "Пути только из "
                    "react/components/*.tsx и astro/components/*.astro."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(prompt, ensure_ascii=False),
            },
        ]
        text = await self._llm.chat(messages)
        generated = _extract_files(text)
        allowed = {
            f"{target}/components/{name}.{'tsx' if target == 'react' else 'astro'}"
            for target in selected
            for name in names
        }
        unknown = sorted(set(generated) - allowed)
        if unknown:
            raise CodeAgentError(f"Кодовый агент вернул лишние файлы: {', '.join(unknown[:5])}")
        files.update(generated)
        package = ExportPackage(spec=validated.spec, files=files, targets=selected)
        report = check_export(package)
        return _result_from_package(
            package,
            report.incomplete,
            report.missing_components,
            report.issues,
        )
