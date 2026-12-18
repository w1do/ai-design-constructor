from app.modules.export.models import ExportPackage
from app.modules.export.schemas import ExportResponse


def export_payload(package: ExportPackage, api_prefix: str) -> ExportResponse:
    return ExportResponse(
        id=package.id,
        project_id=package.project_id,
        spec_id=package.spec_id,
        spec_version=package.spec_version,
        incomplete=package.incomplete,
        missing_components=list(package.missing_components),
        issues=list(package.issues),
        manifest=dict(package.manifest),
        size_bytes=package.size_bytes,
        sha256=package.sha256,
        created_at=package.created_at,
        download_url=(f"{api_prefix}/projects/{package.project_id}/exports/{package.id}/download"),
    )
