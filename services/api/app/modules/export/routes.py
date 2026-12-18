from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status

from app.core.contracts import ActorContext, MembershipRole
from app.core.dependencies import ContainerDep, SessionDep, WorkspaceAccess, require_role
from app.core.schemas import DataResponse
from app.modules.export.schemas import ExportResponse
from app.modules.export.serializers import export_payload
from app.modules.export.service import ExportService

exports_router = APIRouter(prefix="/projects", tags=["export"])

ReadAccess = Annotated[
    WorkspaceAccess,
    Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR, MembershipRole.VIEWER)),
]
WriteAccess = Annotated[
    WorkspaceAccess,
    Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR)),
]


def _human(access: WorkspaceAccess) -> ActorContext:
    return ActorContext.human(access.user.id)


@exports_router.post(
    "/{project_id}/exports",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[ExportResponse],
)
async def build_export(
    project_id: UUID,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[ExportResponse]:
    package = await ExportService(session, container, access.workspace_id).build(
        actor=_human(access), project_id=project_id
    )
    return DataResponse(data=export_payload(package, container.settings.api.prefix))


@exports_router.get(
    "/{project_id}/exports/{export_id}", response_model=DataResponse[ExportResponse]
)
async def show_export(
    project_id: UUID,
    export_id: UUID,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[ExportResponse]:
    package = await ExportService(session, container, access.workspace_id).get(
        project_id=project_id, export_id=export_id
    )
    return DataResponse(data=export_payload(package, container.settings.api.prefix))


@exports_router.get("/{project_id}/exports/{export_id}/download")
async def download_export(
    project_id: UUID,
    export_id: UUID,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
) -> Response:
    data, filename = await ExportService(session, container, access.workspace_id).download(
        project_id=project_id, export_id=export_id
    )
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Security-Policy": "sandbox",
        },
    )
