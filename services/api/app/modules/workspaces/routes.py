from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status

from app.core.contracts import ActorContext, MembershipRole
from app.core.db import utc_now
from app.core.dependencies import (
    ContainerDep,
    CurrentUserDep,
    SessionDep,
    SettingsDep,
    WorkspaceAccess,
    require_role,
)
from app.core.schemas import DataResponse, ListResponse
from app.modules.workspaces.branding_service import BrandingService
from app.modules.workspaces.invitation_service import InvitationService
from app.modules.workspaces.logo import MAX_LOGO_BYTES
from app.modules.workspaces.membership_service import MembershipService
from app.modules.workspaces.schemas import (
    BrandingResponse,
    BrandingUpdateRequest,
    InvitationAcceptRequest,
    InvitationAcceptResponse,
    InvitationCreatedResponse,
    InvitationCreateRequest,
    InvitationResponse,
    MemberResponse,
    MemberRoleUpdateRequest,
    WorkspaceCreateRequest,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from app.modules.workspaces.serializers import (
    branding_payload,
    branding_payload_for,
    invitation_created_payload,
    invitation_payload,
    member_payload,
    workspace_payload,
)
from app.modules.workspaces.workspace_service import WorkspaceService

workspaces_router = APIRouter(prefix="/workspaces", tags=["workspaces"])
invitations_router = APIRouter(prefix="/invitations", tags=["invitations"])


@workspaces_router.get("", response_model=DataResponse[ListResponse[WorkspaceResponse]])
async def list_workspaces(
    user: CurrentUserDep,
    session: SessionDep,
    container: ContainerDep,
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Сколько workspace вернуть")] = 30,
) -> DataResponse[ListResponse[WorkspaceResponse]]:
    rows, next_cursor = await WorkspaceService(session, container).list_mine(
        user_id=user.id,
        cursor=cursor,
        limit=limit,
    )
    items = [workspace_payload(row.workspace, MembershipRole(row.role)) for row in rows]
    return DataResponse(data=ListResponse(data=items, next_cursor=next_cursor))


@workspaces_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[WorkspaceResponse],
)
async def create_workspace(
    payload: WorkspaceCreateRequest,
    user: CurrentUserDep,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[WorkspaceResponse]:
    workspace = await WorkspaceService(session, container).create(
        actor=ActorContext.human(user.id),
        name=payload.name,
        slug=payload.slug,
    )
    return DataResponse(data=workspace_payload(workspace, MembershipRole.ADMIN))


@workspaces_router.get("/current", response_model=DataResponse[WorkspaceResponse])
async def show_current_workspace(
    access: Annotated[
        WorkspaceAccess,
        Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR, MembershipRole.VIEWER)),
    ],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[WorkspaceResponse]:
    workspace = await WorkspaceService(session, container).get(access.workspace_id)
    return DataResponse(data=workspace_payload(workspace, access.role))


@workspaces_router.patch("/current", response_model=DataResponse[WorkspaceResponse])
async def update_current_workspace(
    payload: WorkspaceUpdateRequest,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[WorkspaceResponse]:
    workspace = await WorkspaceService(session, container).update(
        actor=ActorContext.human(access.user.id),
        workspace_id=access.workspace_id,
        name=payload.name,
    )
    return DataResponse(data=workspace_payload(workspace, access.role))


@workspaces_router.get(
    "/current/members", response_model=DataResponse[ListResponse[MemberResponse]]
)
async def list_members(
    access: Annotated[
        WorkspaceAccess,
        Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR, MembershipRole.VIEWER)),
    ],
    session: SessionDep,
    container: ContainerDep,
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Сколько участников вернуть")] = 30,
) -> DataResponse[ListResponse[MemberResponse]]:
    views, next_cursor = await MembershipService(session, container).list_members(
        workspace_id=access.workspace_id,
        cursor=cursor,
        limit=limit,
    )
    items = [member_payload(view) for view in views]
    return DataResponse(data=ListResponse(data=items, next_cursor=next_cursor))


@workspaces_router.patch("/current/members/{user_id}", response_model=DataResponse[MemberResponse])
async def change_member_role(
    user_id: UUID,
    payload: MemberRoleUpdateRequest,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[MemberResponse]:
    view = await MembershipService(session, container).change_role(
        actor=ActorContext.human(access.user.id),
        workspace_id=access.workspace_id,
        target_user_id=user_id,
        role=payload.role,
    )
    return DataResponse(data=member_payload(view))


@workspaces_router.delete("/current/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    user_id: UUID,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
) -> Response:
    await MembershipService(session, container).remove(
        actor=ActorContext.human(access.user.id),
        workspace_id=access.workspace_id,
        target_user_id=user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@workspaces_router.post(
    "/current/invitations",
    status_code=status.HTTP_201_CREATED,
    response_model=DataResponse[InvitationCreatedResponse],
)
async def create_invitation(
    payload: InvitationCreateRequest,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
    settings: SettingsDep,
) -> DataResponse[InvitationCreatedResponse]:
    invitation, raw_token = await InvitationService(session, container).invite(
        actor=ActorContext.human(access.user.id),
        workspace_id=access.workspace_id,
        email=str(payload.email),
        role=payload.role,
    )
    accept_url = (
        f"{settings.services.frontend_url}/invitations/accept?token={quote(raw_token, safe='')}"
    )
    return DataResponse(
        data=invitation_created_payload(
            invitation,
            now=utc_now(),
            token=raw_token,
            accept_url=accept_url,
        )
    )


@workspaces_router.get(
    "/current/invitations",
    response_model=DataResponse[ListResponse[InvitationResponse]],
)
async def list_invitations(
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
    cursor: Annotated[str | None, Query(description="Курсор следующей страницы")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Сколько приглашений вернуть")] = 30,
) -> DataResponse[ListResponse[InvitationResponse]]:
    rows, next_cursor = await InvitationService(session, container).list_pending(
        workspace_id=access.workspace_id,
        cursor=cursor,
        limit=limit,
    )
    now = utc_now()
    items = [invitation_payload(row, now) for row in rows]
    return DataResponse(data=ListResponse(data=items, next_cursor=next_cursor))


@workspaces_router.get("/current/branding", response_model=DataResponse[BrandingResponse])
async def show_branding(
    access: Annotated[
        WorkspaceAccess,
        Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR, MembershipRole.VIEWER)),
    ],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[BrandingResponse]:
    payload = await branding_payload_for(session, container, access.workspace_id)
    return DataResponse(data=payload)


@workspaces_router.patch("/current/branding", response_model=DataResponse[BrandingResponse])
async def update_branding(
    payload: BrandingUpdateRequest,
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[BrandingResponse]:
    service = BrandingService(session, container)
    fields = payload.model_fields_set
    branding = await service.update(
        actor=ActorContext.human(access.user.id),
        workspace_id=access.workspace_id,
        display_name=payload.display_name,
        theme=payload.theme,
        set_display_name="display_name" in fields,
        set_theme="theme" in fields,
    )
    available = await service.white_label_available(access.workspace_id)
    return DataResponse(
        data=branding_payload(
            branding,
            workspace_id=access.workspace_id,
            api_prefix=container.settings.api.prefix,
            white_label_available=available,
        )
    )


@workspaces_router.put("/current/branding/logo", response_model=DataResponse[BrandingResponse])
async def upload_logo(
    logo: Annotated[UploadFile, File(description="Логотип PNG, WebP или SVG до 1 МБ")],
    access: Annotated[WorkspaceAccess, Depends(require_role(MembershipRole.ADMIN))],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[BrandingResponse]:
    data = await logo.read(MAX_LOGO_BYTES + 1)
    service = BrandingService(session, container)
    branding = await service.set_logo(
        actor=ActorContext.human(access.user.id),
        workspace_id=access.workspace_id,
        data=data,
    )
    available = await service.white_label_available(access.workspace_id)
    return DataResponse(
        data=branding_payload(
            branding,
            workspace_id=access.workspace_id,
            api_prefix=container.settings.api.prefix,
            white_label_available=available,
        )
    )


@workspaces_router.get(
    "/current/branding/logo",
    response_class=Response,
    responses={200: {"content": {"image/png": {}, "image/webp": {}, "image/svg+xml": {}}}},
)
async def show_logo(
    access: Annotated[
        WorkspaceAccess,
        Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR, MembershipRole.VIEWER)),
    ],
    session: SessionDep,
    container: ContainerDep,
) -> Response:
    data, content_type = await BrandingService(session, container).get_logo(access.workspace_id)
    return Response(
        content=data,
        media_type=content_type,
        headers={
            "Content-Security-Policy": "sandbox",
            "Cache-Control": "no-store",
        },
    )


@workspaces_router.get("/current/white-label", response_model=DataResponse[BrandingResponse])
async def show_white_label(
    access: Annotated[
        WorkspaceAccess,
        Depends(require_role(MembershipRole.ADMIN, MembershipRole.EDITOR, MembershipRole.VIEWER)),
    ],
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[BrandingResponse]:
    service = BrandingService(session, container)
    await service.require_white_label(access.workspace_id)
    return DataResponse(data=await branding_payload_for(session, container, access.workspace_id))


@invitations_router.post("/accept", response_model=DataResponse[InvitationAcceptResponse])
async def accept_invitation(
    payload: InvitationAcceptRequest,
    user: CurrentUserDep,
    session: SessionDep,
    container: ContainerDep,
) -> DataResponse[InvitationAcceptResponse]:
    workspace, role = await InvitationService(session, container).accept(
        user_id=user.id,
        user_email=user.email,
        token=payload.token,
    )
    return DataResponse(
        data=InvitationAcceptResponse(
            workspace=workspace_payload(workspace, role),
            role=role,
        )
    )
