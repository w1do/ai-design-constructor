"""Файловые ревизии встроенных пресетов и откат к предыдущей версии."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .checklist import ChecklistReport, run_checklist
from .models import DesignSystemSpec
from .presets import DEFAULT_PRESETS_DIR
from .validation import validate_spec

PRESET_KEY_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
REVISION_FILE_PATTERN = re.compile(r"^rev-(\d+)\.json$")
REVISIONS_DIRNAME = "revisions"
REPORTS_DIRNAME = "reports"


class PresetRevisionError(ValueError):
    pass


class PresetRevisionNotFoundError(PresetRevisionError):
    pass


@dataclass(frozen=True)
class PresetRevisionRecord:
    preset_key: str
    revision: int
    content: dict[str, Any]
    checklist_report: dict[str, Any] | None
    created_at: datetime
    reason: str
    is_active: bool

    def to_payload(self) -> dict[str, Any]:
        return {
            "preset_key": self.preset_key,
            "revision": self.revision,
            "content": self.content,
            "checklist_report": self.checklist_report,
            "created_at": self.created_at.isoformat(),
            "reason": self.reason,
            "is_active": self.is_active,
        }


def _root(directory: Path | None) -> Path:
    return Path(directory) if directory is not None else DEFAULT_PRESETS_DIR


def _validate_key(preset_key: str) -> str:
    if not PRESET_KEY_PATTERN.match(preset_key):
        raise PresetRevisionError(f"Некорректный ключ пресета: {preset_key!r}")
    return preset_key


def revisions_directory(preset_key: str, directory: Path | None = None) -> Path:
    key = _validate_key(preset_key)
    return _root(directory) / REVISIONS_DIRNAME / key


def reports_directory(directory: Path | None = None) -> Path:
    return _root(directory) / REPORTS_DIRNAME


def report_path(preset_key: str, directory: Path | None = None) -> Path:
    key = _validate_key(preset_key)
    return reports_directory(directory) / f"{key}.checklist.json"


def _revision_path(preset_key: str, revision: int, directory: Path | None) -> Path:
    return revisions_directory(preset_key, directory) / f"rev-{revision}.json"


def _parse_record(preset_key: str, payload: Mapping[str, Any]) -> PresetRevisionRecord:
    try:
        revision = int(payload["revision"])
        content = payload["content"]
        if not isinstance(content, Mapping):
            raise TypeError("content")
        report = payload.get("checklist_report")
        if report is not None and not isinstance(report, Mapping):
            raise TypeError("checklist_report")
        created_at_raw = str(payload["created_at"])
        created_at = datetime.fromisoformat(created_at_raw)
        reason = str(payload.get("reason", ""))
        is_active = bool(payload.get("is_active", False))
    except (KeyError, TypeError, ValueError) as error:
        raise PresetRevisionError(f"Ревизия {preset_key} повреждена: {error}") from error
    return PresetRevisionRecord(
        preset_key=preset_key,
        revision=revision,
        content=copy.deepcopy(dict(content)),
        checklist_report=copy.deepcopy(dict(report)) if report is not None else None,
        created_at=created_at,
        reason=reason,
        is_active=is_active,
    )


def _write_record(record: PresetRevisionRecord, directory: Path | None = None) -> None:
    path = _revision_path(record.preset_key, record.revision, directory)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(record.to_payload(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _validate_content(content: Mapping[str, Any]) -> None:
    result = validate_spec(content)
    if result.spec is None:
        details = "; ".join(f"{issue.path}: {issue.message}" for issue in result.errors)
        raise PresetRevisionError(f"Спека ревизии невалидна: {details}")


def _checklist_payload(
    report: ChecklistReport | Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    if report is None:
        return None
    if isinstance(report, ChecklistReport):
        return report.model_dump(mode="json")
    return copy.deepcopy(dict(report))


def list_revisions(
    preset_key: str,
    *,
    directory: Path | None = None,
) -> list[PresetRevisionRecord]:
    """Вернуть ревизии пресета, новые первыми."""
    folder = revisions_directory(preset_key, directory)
    if not folder.is_dir():
        return []
    records: list[PresetRevisionRecord] = []
    for path in folder.iterdir():
        match = REVISION_FILE_PATTERN.match(path.name)
        if not match:
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, Mapping):
            continue
        record = _parse_record(preset_key, payload)
        if record.revision != int(match.group(1)):
            record = replace(record, revision=int(match.group(1)))
        records.append(record)
    records.sort(key=lambda item: item.revision, reverse=True)
    return records


def load_revision(
    preset_key: str,
    revision: int,
    *,
    directory: Path | None = None,
) -> PresetRevisionRecord | None:
    path = _revision_path(preset_key, revision, directory)
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PresetRevisionError(f"Ревизия {revision} не читается: {error}") from error
    if not isinstance(payload, Mapping):
        raise PresetRevisionError(f"Ревизия {revision} повреждена")
    record = _parse_record(preset_key, payload)
    return replace(record, revision=revision)


def save_revision(
    preset_key: str,
    content: Mapping[str, Any],
    *,
    reason: str = "",
    checklist_report: ChecklistReport | Mapping[str, Any] | None = None,
    directory: Path | None = None,
) -> PresetRevisionRecord:
    """Сохранить новую активную ревизию; предыдущие остаются в истории."""
    _validate_key(preset_key)
    _validate_content(content)
    existing = list_revisions(preset_key, directory=directory)
    for record in existing:
        if record.is_active:
            _write_record(replace(record, is_active=False), directory)
    next_revision = max((record.revision for record in existing), default=0) + 1
    record = PresetRevisionRecord(
        preset_key=preset_key,
        revision=next_revision,
        content=copy.deepcopy(dict(content)),
        checklist_report=_checklist_payload(checklist_report),
        created_at=datetime.now(UTC),
        reason=reason,
        is_active=True,
    )
    _write_record(record, directory)
    return record


def write_checklist_report(
    preset_key: str,
    report: ChecklistReport | Mapping[str, Any],
    *,
    directory: Path | None = None,
) -> Path:
    path = report_path(preset_key, directory)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = _checklist_payload(report)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def read_checklist_report(
    preset_key: str,
    *,
    directory: Path | None = None,
) -> dict[str, Any] | None:
    path = report_path(preset_key, directory)
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return dict(payload) if isinstance(payload, Mapping) else None


def _preset_path(preset_key: str, directory: Path | None = None) -> Path:
    return _root(directory) / f"{_validate_key(preset_key)}.json"


def _spec_from_content(preset_key: str, content: Mapping[str, Any]) -> DesignSystemSpec:
    _validate_content(content)
    result = validate_spec(content)
    assert result.spec is not None
    return result.spec


def rollback(
    preset_key: str,
    revision: int,
    *,
    reason: str | None = None,
    directory: Path | None = None,
) -> PresetRevisionRecord:
    """Откатить встроенный пресет к ревизии, сохранив историю и текущую версию."""
    _validate_key(preset_key)
    target = load_revision(preset_key, revision, directory=directory)
    if target is None:
        raise PresetRevisionNotFoundError(f"Ревизия {revision} пресета {preset_key} не найдена")
    target_spec = _spec_from_content(preset_key, target.content)
    preset_path = _preset_path(preset_key, directory)
    if not preset_path.is_file():
        raise PresetRevisionNotFoundError(f"Файл пресета {preset_key} не найден")
    current_payload = json.loads(preset_path.read_text(encoding="utf-8"))
    if not isinstance(current_payload, Mapping):
        raise PresetRevisionError(f"Файл пресета {preset_key} повреждён")
    current_content = dict(current_payload)
    active = next(
        (record for record in list_revisions(preset_key, directory=directory) if record.is_active),
        None,
    )
    if active is None or active.content != current_content:
        save_revision(
            preset_key,
            current_content,
            reason="Версия перед откатом",
            checklist_report=run_checklist(_spec_from_content(preset_key, current_content)),
            directory=directory,
        )
    restored = save_revision(
        preset_key,
        target.content,
        reason=reason or f"Откат к ревизии {revision}",
        checklist_report=target.checklist_report,
        directory=directory,
    )
    preset_path.write_text(
        json.dumps(target.content, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    report = target.checklist_report
    if report is None:
        report = run_checklist(target_spec).model_dump(mode="json")
    write_checklist_report(preset_key, report, directory=directory)
    return restored
