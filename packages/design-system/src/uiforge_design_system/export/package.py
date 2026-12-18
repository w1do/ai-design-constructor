from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from ..models import DesignSystemSpec, StrictModel

Target = Literal["react", "astro"]
TARGETS: tuple[Target, ...] = ("react", "astro")


class ExportPathError(ValueError):
    pass


class ExportManifest(StrictModel):
    name: str
    version: str
    schema_version: str
    targets: list[Target]
    components: dict[str, list[str]]
    demo_components: int
    incomplete: bool = False
    missing_components: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list)
    reports: list[str] = Field(default_factory=list)


@dataclass
class ExportPackage:
    spec: DesignSystemSpec
    files: dict[str, str]
    targets: tuple[Target, ...]

    def manifest(self) -> ExportManifest:
        return ExportManifest.model_validate_json(self.files["manifest.json"])


def build_manifest(
    spec: DesignSystemSpec,
    targets: Sequence[Target],
) -> ExportManifest:
    component_names = [component.name for component in spec.components]
    return ExportManifest(
        name=spec.meta.name,
        version=spec.meta.version,
        schema_version=spec.meta.schema_version,
        targets=list(targets),
        components={target: list(component_names) for target in targets},
        demo_components=len({section.component for section in spec.page_composition.sections}),
    )
