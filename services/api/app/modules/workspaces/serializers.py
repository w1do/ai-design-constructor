from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import MembershipRole
from app.modules.workspaces.branding_service import BrandingService
from app.modules.workspaces.models import Branding, Invitation, Membership, Workspace
from app.modules.workspaces.schemas import (
    BrandingResponse,
    InvitationCreatedResponse,
    InvitationResponse,
    MemberResponse,
    WorkspaceResponse,
)
from app.modules.workspaces.service_views import MemberView


def workspace_payload(
    workspace: Workspace, role: MembershipRole | None = None
) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        slug=workspace.slug,
        role=role,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
    )


def member_payload(view: MemberView) -> MemberResponse:
    membership: Membership = view.membership
    return MemberResponse(
        user_id=membership.user_id,
        email=view.email,
        display_name=view.display_name,
        role=MembershipRole(membership.role),
        joined_at=membership.created_at,
    )


def invitation_payload(invitation: Invitation, now: datetime) -> InvitationResponse:
    return InvitationResponse(
        id=invitation.id,
        email=invitation.email,
        role=MembershipRole(invitation.role),
        expires_at=invitation.expires_at,
        expired=invitation.expires_at <= now,
        created_at=invitation.created_at,
    )


def invitation_created_payload(
    invitation: Invitation,
    *,
    now: datetime,
    token: str,
    accept_url: str,
) -> InvitationCreatedResponse:
    base = invitation_payload(invitation, now)
    return InvitationCreatedResponse(
        **base.model_dump(),
        token=token,
        accept_url=accept_url,
    )


def branding_payload(
    branding: Branding | None,
    *,
    workspace_id: UUID,
    api_prefix: str,
    white_label_available: bool,
) -> BrandingResponse:
    has_logo = branding is not None and branding.logo_data is not None
    return BrandingResponse(
        workspace_id=workspace_id,
        display_name=branding.display_name if branding is not None else None,
        theme=dict(branding.theme) if branding is not None and branding.theme else {},
        logo_url=f"{api_prefix}/workspaces/current/branding/logo" if has_logo else None,
        logo_content_type=branding.logo_content_type if branding is not None else None,
        logo_size_bytes=branding.logo_size_bytes if branding is not None else None,
        logo_updated_at=branding.logo_updated_at if branding is not None else None,
        updated_at=branding.updated_at if branding is not None else None,
        white_label_available=white_label_available,
    )


async def branding_payload_for(
    session: AsyncSession, container: Container, workspace_id: UUID
) -> BrandingResponse:
    service = BrandingService(session, container)
    branding = await service.get(workspace_id)
    available = await service.white_label_available(workspace_id)
    return branding_payload(
        branding,
        workspace_id=workspace_id,
        api_prefix=container.settings.api.prefix,
        white_label_available=available,
    )
