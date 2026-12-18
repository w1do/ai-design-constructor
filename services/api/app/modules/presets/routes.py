from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.core.contracts import ActorContext, MembershipRole
from app.core.dependencies import ContainerDep, SessionDep, WorkspaceAccess, require_role
from app.core.schemas import DataResponse, ListResponse
from app.modules.presets.schemas import (
    PresetApplyRequest,
    PresetApplyResponse,
    PresetCreateRequest,
    PresetResponse,
    PresetRevisionResponse,
    PresetRollbackRequest,
    PresetSummaryResponse,
)
from app.modules.presets.serializers import (
    applied_spec,
    preset_detail,
    preset_revision,
    preset_summary,
)
from app.modules.presets.service import PresetService

presets_router = APIRouter(prefix="/presets", tags=["presets"])
presets_apply_router = APIRouter(prefix="/projects", tags=["presets"])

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


@presets_router.get("", response_model=DataResponse[ListResponse[PresetSummaryResponse]])
async def list_presets(
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
    search: Annotated[
        str | None, Query(max_length=120, description="Поиск по имени и тегам")
    ] = None,
    tags: Annotated[list[str] | None, Query(description="Теги пресетов")] = None,
    project_type: Annotated[str | None, Query(max_length=40)] = None,
    match: Annotated[Literal["any", "all"], Query()] = "any",
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> DataResponse[ListResponse[PresetSummaryResponse]]:
    views, next_cursor = await PresetService(session, container, access.workspace_id).list_presets(
        search=search,
        tags=tags or [],
        project_type=project_type,
        match=match,
        cursor=cursor,
        limit=limit,
    )
    return DataResponse(
        data=ListResponse(
            data=[preset_summary(view) for view in views],
            next_cursor=next_cursor,
        )
    )


@presets_router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=DataResponse[PresetResponse]
)
async def create_preset(
    payload: PresetCreateRequest,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[PresetResponse]:
    view = await PresetService(session, container, access.workspace_id).create(
        actor=_human(access),
        name=payload.name,
        description=payload.description,
        tags=payload.tags,
        content=payload.content,
    )
    return DataResponse(data=preset_detail(view))


@presets_router.get("/{preset_id}", response_model=DataResponse[PresetResponse])
async def show_preset(
    preset_id: str,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[PresetResponse]:
    view = await PresetService(session, container, access.workspace_id).show(preset_id)
    return DataResponse(data=preset_detail(view))


@presets_router.get(
    "/{preset_key}/revisions",
    response_model=DataResponse[ListResponse[PresetRevisionResponse]],
)
async def list_preset_revisions(
    preset_key: str,
    access: ReadAccess,
    session: SessionDep,
    container: ContainerDep,
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> DataResponse[ListResponse[PresetRevisionResponse]]:
    views, next_cursor = await PresetService(
        session, container, access.workspace_id
    ).list_revisions(
        preset_key,
        cursor=cursor,
        limit=limit,
    )
    return DataResponse(
        data=ListResponse(
            data=[preset_revision(view) for view in views],
            next_cursor=next_cursor,
        )
    )


@presets_router.post(
    "/{preset_key}/rollback",
    response_model=DataResponse[PresetResponse],
)
async def rollback_preset(
    preset_key: str,
    payload: PresetRollbackRequest,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[PresetResponse]:
    view = await PresetService(session, container, access.workspace_id).rollback(
        actor=_human(access),
        preset_key=preset_key,
        revision=payload.revision,
    )
    return DataResponse(data=preset_detail(view))


@presets_apply_router.post("/{project_id}/preset", response_model=DataResponse[PresetApplyResponse])
async def apply_preset(
    project_id: UUID,
    payload: PresetApplyRequest,
    access: WriteAccess,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[PresetApplyResponse]:
    record = await PresetService(session, container, access.workspace_id).apply(
        actor=_human(access),
        project_id=project_id,
        preset_ref=payload.preset_id,
    )
    return DataResponse(data=applied_spec(record))
