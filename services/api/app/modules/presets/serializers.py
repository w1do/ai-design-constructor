from app.core.contracts import SpecRecord
from app.modules.presets.schemas import (
    PresetApplyResponse,
    PresetResponse,
    PresetRevisionResponse,
    PresetSummaryResponse,
)
from app.modules.presets.service import PresetRevisionView, PresetView


def preset_summary(view: PresetView) -> PresetSummaryResponse:
    return PresetSummaryResponse(
        id=view.id,
        source=view.source,
        name=view.name,
        description=view.description,
        project_type=view.project_type,
        tags=list(view.tags),
        created_at=view.created_at,
    )


def preset_detail(view: PresetView) -> PresetResponse:
    return PresetResponse(
        id=view.id,
        source=view.source,
        name=view.name,
        description=view.description,
        project_type=view.project_type,
        tags=list(view.tags),
        created_at=view.created_at,
        content=dict(view.content),
    )


def preset_revision(view: PresetRevisionView) -> PresetRevisionResponse:
    return PresetRevisionResponse(
        preset_key=view.preset_key,
        revision=view.revision,
        content=dict(view.content),
        checklist_report=(
            dict(view.checklist_report) if view.checklist_report is not None else None
        ),
        created_at=view.created_at,
        reason=view.reason,
        is_active=view.is_active,
    )


def applied_spec(record: SpecRecord) -> PresetApplyResponse:
    return PresetApplyResponse(
        id=record.id,
        project_id=record.project_id,
        version=record.version,
        content=dict(record.content),
        openspec=dict(record.openspec) if record.openspec is not None else None,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
