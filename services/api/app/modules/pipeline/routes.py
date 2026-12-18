from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status

from app.core.contracts import ActorContext, MembershipRole
from app.core.dependencies import ContainerDep, SessionDep, WorkspaceAccess, require_role
from app.core.errors import AppError, ErrorCode
from app.core.schemas import DataResponse, ListResponse
from app.modules.pipeline.generation_service import GenerationService
from app.modules.pipeline.llm_service import LlmCheckService
from app.modules.pipeline.project_service import ProjectService
from app.modules.pipeline.reference_service import ReferenceInput, ReferenceService
from app.modules.pipeline.schemas import (
    GenerationRunResponse,
    LlmCheckResponse,
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
    ReferenceResponse,
    SpecPatchRequest,
    SpecResponse,
)
from app.modules.pipeline.serializers import (
    project_payload,
    reference_payload,
    run_payload,
    spec_payload,
)
from app.modules.pipeline.spec_service import SpecService

projects_router = APIRouter(prefix="/projects", tags=["projects"])
llm_router = APIRouter(prefix="/llm", tags=["llm"])

ReadAccess = Annotated[
    WorkspaceAccess,
    Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR, MembershipRole.VIEWER)),
]
WriteAccess = Annotated[
    WorkspaceAccess,
    Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR)),
]


async def _read_upload(upload: UploadFile, max_bytes: int) -> bytes:
    data = await upload.read(max_bytes + 1)
    await upload.close()
    if len(data) > max_bytes:
        raise AppError(
            ErrorCode.PAYLOAD_TOO_LARGE,
            "Файл референса больше допустимого размера",
            details={"max_bytes": max_bytes},
        )
    return data


def _human(access: WorkspaceAccess) -> ActorContext:
    return ActorContext.human(access.user.id)


@projects_router.get("", response_model=DataResponse[ListResponse[ProjectResponse]])
async def list_projects(
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> DataResponse[ListResponse[ProjectResponse]]:
    rows, next_cursor = await ProjectService(session, container, access.workspace_id).list(
        cursor=cursor, limit=limit
    )
    return DataResponse(
        data=ListResponse(
            data=[project_payload(row) for row in rows],
            next_cursor=next_cursor,
        )
    )


@projects_router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=DataResponse[ProjectResponse]
)
async def create_project(
    payload: ProjectCreateRequest,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[ProjectResponse]:
    project = await ProjectService(session, container, access.workspace_id).create(
        actor=_human(access),
        name=payload.name,
        description=payload.description,
    )
    return DataResponse(data=project_payload(project))


@projects_router.get("/{project_id}", response_model=DataResponse[ProjectResponse])
async def show_project(
    project_id: UUID,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[ProjectResponse]:
    project = await ProjectService(session, container, access.workspace_id).get(project_id)
    return DataResponse(data=project_payload(project))


@projects_router.patch("/{project_id}", response_model=DataResponse[ProjectResponse])
async def update_project(
    project_id: UUID,
    payload: ProjectUpdateRequest,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[ProjectResponse]:
    fields = payload.model_fields_set
    project = await ProjectService(session, container, access.workspace_id).update(
        actor=_human(access),
        project_id=project_id,
        name=payload.name,
        description=payload.description,
        set_name="name" in fields,
        set_description="description" in fields,
    )
    return DataResponse(data=project_payload(project))


@projects_router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> Response:
    await ProjectService(session, container, access.workspace_id).delete(
        actor=_human(access),
        project_id=project_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@projects_router.post(
    "/{project_id}/references",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[ListResponse[ReferenceResponse]],
)
async def upload_references(
    project_id: UUID,
    files: Annotated[list[UploadFile], File(description="Референсы PNG, JPEG или WebP")],
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[ListResponse[ReferenceResponse]]:
    max_bytes = container.settings.pipeline.max_reference_bytes
    inputs = [
        ReferenceInput(filename=upload.filename, data=await _read_upload(upload, max_bytes))
        for upload in files
    ]
    assets = await ReferenceService(session, container, access.workspace_id).upload(
        actor=_human(access),
        project_id=project_id,
        inputs=inputs,
    )
    return DataResponse(
        data=ListResponse(
            data=[reference_payload(asset) for asset in assets],
            next_cursor=None,
        )
    )


@projects_router.get(
    "/{project_id}/references",
    response_model=DataResponse[ListResponse[ReferenceResponse]],
)
async def list_references(
    project_id: UUID,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> DataResponse[ListResponse[ReferenceResponse]]:
    rows, next_cursor = await ReferenceService(session, container, access.workspace_id).list(
        project_id=project_id, cursor=cursor, limit=limit
    )
    return DataResponse(
        data=ListResponse(
            data=[reference_payload(row) for row in rows],
            next_cursor=next_cursor,
        )
    )


@projects_router.post(
    "/{project_id}/generations",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DataResponse[GenerationRunResponse],
)
async def start_generation(
    project_id: UUID,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
    prompt: Annotated[str, Form(description="Промт проекта")],
    reference_ids: Annotated[list[UUID] | None, Form()] = None,
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> DataResponse[GenerationRunResponse]:
    max_bytes = container.settings.pipeline.max_reference_bytes
    inputs: list[ReferenceInput] = []
    for upload in files or []:
        inputs.append(
            ReferenceInput(
                filename=upload.filename,
                data=await _read_upload(upload, max_bytes),
            )
        )
    run = await GenerationService(session, container, access.workspace_id).start(
        actor=_human(access),
        project_id=project_id,
        prompt=prompt,
        reference_ids=reference_ids or [],
        inputs=inputs,
    )
    return DataResponse(data=run_payload(run))


@projects_router.get(
    "/{project_id}/generations",
    response_model=DataResponse[ListResponse[GenerationRunResponse]],
)
async def list_generations(
    project_id: UUID,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> DataResponse[ListResponse[GenerationRunResponse]]:
    rows, next_cursor = await GenerationService(session, container, access.workspace_id).list_runs(
        project_id=project_id, cursor=cursor, limit=limit
    )
    return DataResponse(
        data=ListResponse(
            data=[run_payload(row) for row in rows],
            next_cursor=next_cursor,
        )
    )


@projects_router.get(
    "/{project_id}/generations/{run_id}",
    response_model=DataResponse[GenerationRunResponse],
)
async def show_generation(
    project_id: UUID,
    run_id: UUID,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[GenerationRunResponse]:
    run = await GenerationService(session, container, access.workspace_id).get_run(
        project_id=project_id,
        run_id=run_id,
    )
    return DataResponse(data=run_payload(run))


@projects_router.post(
    "/{project_id}/generations/{run_id}/retry",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DataResponse[GenerationRunResponse],
)
async def retry_generation(
    project_id: UUID,
    run_id: UUID,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[GenerationRunResponse]:
    run = await GenerationService(session, container, access.workspace_id).retry(
        actor=_human(access),
        project_id=project_id,
        run_id=run_id,
    )
    return DataResponse(data=run_payload(run))


@projects_router.get("/{project_id}/spec", response_model=DataResponse[SpecResponse])
async def show_spec(
    project_id: UUID,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
    version: Annotated[int | None, Query(ge=1, description="Версия спеки")] = None,
) -> DataResponse[SpecResponse]:
    spec = await SpecService(session, container, access.workspace_id).show(project_id, version)
    return DataResponse(data=spec_payload(spec))


@projects_router.patch("/{project_id}/spec", response_model=DataResponse[SpecResponse])
async def patch_spec(
    project_id: UUID,
    payload: SpecPatchRequest,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[SpecResponse]:
    spec = await SpecService(session, container, access.workspace_id).patch(
        actor=_human(access),
        project_id=project_id,
        version=payload.version,
        patch=payload.patch,
    )
    return DataResponse(data=spec_payload(spec))


@llm_router.post("/check", response_model=DataResponse[LlmCheckResponse])
async def check_llm(
    access: WriteAccess,
    container: ContainerDep,
) -> DataResponse[LlmCheckResponse]:
    return DataResponse(data=await LlmCheckService(container).check())
