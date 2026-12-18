from app.modules.pipeline.models import (
    DesignSystemSpec,
    GenerationRun,
    Project,
    ReferenceAsset,
)
from app.modules.pipeline.schemas import (
    GenerationRunResponse,
    ProjectResponse,
    ReferenceResponse,
    SpecResponse,
)


def project_payload(project: Project) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        workspace_id=project.workspace_id,
        name=project.name,
        description=project.description,
        created_by_user_id=project.created_by_user_id,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def spec_payload(spec: DesignSystemSpec) -> SpecResponse:
    return SpecResponse(
        id=spec.id,
        workspace_id=spec.workspace_id,
        project_id=spec.project_id,
        version=spec.version,
        content=dict(spec.content),
        openspec=dict(spec.openspec) if spec.openspec is not None else None,
        created_at=spec.created_at,
        updated_at=spec.updated_at,
    )


def reference_payload(asset: ReferenceAsset) -> ReferenceResponse:
    return ReferenceResponse(
        id=asset.id,
        project_id=asset.project_id,
        filename=asset.filename,
        content_type=asset.content_type,
        size_bytes=asset.size_bytes,
        sha256=asset.sha256,
        created_at=asset.created_at,
    )


def run_payload(run: GenerationRun) -> GenerationRunResponse:
    return GenerationRunResponse(
        id=run.id,
        project_id=run.project_id,
        status=run.status,
        stage=run.stage,
        prompt=run.prompt,
        reference_ids=list(run.reference_ids or []),
        references_count=run.references_count,
        references_analysis=(
            dict(run.references_analysis) if run.references_analysis is not None else None
        ),
        assets_report=(dict(run.assets_report) if run.assets_report is not None else None),
        checklist_report=(dict(run.checklist_report) if run.checklist_report is not None else None),
        spec_version=run.spec_version,
        attempt=run.attempt,
        parent_run_id=run.parent_run_id,
        error_code=run.error_code,
        error_message=run.error_message,
        created_at=run.created_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
    )
