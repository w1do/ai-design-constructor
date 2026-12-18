from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from .models import DesignSystemSpec, ProjectType
from .validation import validate_spec

DEFAULT_PRESETS_DIR = Path(__file__).resolve().parent / "presets"
MatchMode = Literal["any", "all"]


class PresetCatalogError(ValueError):
    pass


class PresetCatalog:
    def __init__(self, presets: Sequence[DesignSystemSpec]) -> None:
        by_name: dict[str, DesignSystemSpec] = {}
        for spec in presets:
            key = spec.meta.name.strip().lower()
            if key in by_name:
                raise PresetCatalogError(f"Пресет с именем {spec.meta.name} уже есть")
            by_name[key] = spec
        self._presets = tuple(sorted(presets, key=lambda spec: spec.meta.name.lower()))
        self._by_name = by_name

    @classmethod
    def load_default(cls) -> PresetCatalog:
        return cls.from_directory(DEFAULT_PRESETS_DIR)

    @classmethod
    def from_directory(cls, directory: Path) -> PresetCatalog:
        if not directory.is_dir():
            raise PresetCatalogError(f"Каталог пресетов не найден: {directory}")
        specs: list[DesignSystemSpec] = []
        for path in sorted(directory.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise PresetCatalogError(f"Пресет {path.name} не читается: {error}") from error
            result = validate_spec(payload)
            if result.spec is None:
                details = "; ".join(f"{issue.path}: {issue.message}" for issue in result.errors)
                raise PresetCatalogError(f"Пресет {path.name} невалиден: {details}")
            specs.append(result.spec)
        if not specs:
            raise PresetCatalogError(f"В каталоге нет пресетов: {directory}")
        return cls(specs)

    @property
    def presets(self) -> tuple[DesignSystemSpec, ...]:
        return self._presets

    def find_by_name(self, name: str) -> DesignSystemSpec | None:
        return self._by_name.get(name.strip().lower())

    def find_by_tag(self, tag: str) -> list[DesignSystemSpec]:
        return self.find_by_tags([tag])

    def find_by_tags(
        self,
        tags: Sequence[str],
        match: MatchMode = "any",
    ) -> list[DesignSystemSpec]:
        normalized = {tag.strip().lower() for tag in tags if tag.strip()}
        if not normalized:
            return []
        if match == "all":
            return [spec for spec in self._presets if normalized.issubset(set(spec.meta.tags))]
        if match == "any":
            return [spec for spec in self._presets if normalized.intersection(spec.meta.tags)]
        raise PresetCatalogError(f"Неизвестный режим сопоставления тегов: {match}")

    def list_by_project_type(self, project_type: ProjectType) -> list[DesignSystemSpec]:
        return [spec for spec in self._presets if spec.meta.project_type == project_type]

    def filter(
        self,
        project_type: ProjectType | None = None,
        tags: Sequence[str] = (),
        match: MatchMode = "any",
    ) -> list[DesignSystemSpec]:
        candidates = (
            self.list_by_project_type(project_type)
            if project_type is not None
            else list(self._presets)
        )
        if not tags:
            return candidates
        normalized = {tag.strip().lower() for tag in tags if tag.strip()}
        if not normalized:
            return candidates
        if match == "all":
            return [spec for spec in candidates if normalized.issubset(set(spec.meta.tags))]
        if match == "any":
            return [spec for spec in candidates if normalized.intersection(spec.meta.tags)]
        raise PresetCatalogError(f"Неизвестный режим сопоставления тегов: {match}")
