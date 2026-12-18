from typing import Any
from urllib.parse import quote
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import ActorContext, MembershipRole
from app.core.db import utc_now
from app.core.errors import AppError, ErrorCode
from app.core.mcp.context import ToolContext
from app.core.mcp.scopes import ApiKeyScope
from app.core.mcp.tools import McpTool, build_tool
from app.modules.workspaces.branding_service import BrandingService
from app.modules.workspaces.invitation_service import InvitationService
from app.modules.workspaces.membership_service import MembershipService
from app.modules.workspaces.schemas import (
    BrandDisplayName,
    InviteEmail,
    ThemeTokens,
    WorkspaceName,
    WorkspaceSlug,
)
from app.modules.workspaces.serializers import (
    branding_payload,
    invitation_created_payload,
    invitation_payload,
    member_payload,
    workspace_payload,
)
from app.modules.workspaces.workspace_service import WorkspaceService


class WorkspacesListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько workspace вернуть")


class WorkspacesShowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WorkspacesCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: WorkspaceName = Field(description="Название workspace")
    slug: WorkspaceSlug | None = Field(
        default=None, description="Слаг workspace; не передан — строится из названия"
    )
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        description="Ключ идемпотентности: повтор с тем же ключом не создаёт дубль",
    )


class WorkspacesUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: WorkspaceName = Field(description="Новое название workspace")


class MembersListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cursor: str | None = Field(default=None, description="Курсор следующей страницы")
    limit: int = Field(default=30, ge=1, le=100, description="Сколько участников вернуть")


class MembersInviteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: InviteEmail = Field(description="Email приглашаемого")
    role: MembershipRole = Field(description="Роль приглашаемого: admin, editor или viewer")
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        description="Ключ идемпотентности: повтор с тем же ключом не создаёт дубль",
    )


class MembersChangeRoleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID = Field(description="Идентификатор участника")
    role: MembershipRole = Field(description="Новая роль: admin, editor или viewer")
    confirm: bool = Field(
        default=False, description="Подтверждение смены роли: без true действие не выполняется"
    )


class MembersRemoveInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID = Field(description="Идентификатор участника")
    confirm: bool = Field(
        default=False, description="Подтверждение удаления: без true действие не выполняется"
    )


class BrandingShowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BrandingUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: BrandDisplayName | None = Field(
        default=None, description="Отображаемое название; null очищает значение"
    )
    theme: ThemeTokens | None = Field(
        default=None, description="Токены цветов темы; null очищает тему"
    )
    logo_base64: str | None = Field(
        default=None,
        max_length=1_500_000,
        description="Логотип PNG, WebP или SVG в base64, до 1 МБ",
    )


def _agent(context: ToolContext) -> ActorContext:
    return ActorContext.agent(
        context.principal.created_by_user_id,
        context.principal.id,
    )


def _workspace_payload(workspace: Any, role: MembershipRole | None) -> dict[str, Any]:
    return workspace_payload(workspace, role).model_dump(mode="json")


def build_tools() -> list[McpTool]:
    async def list_workspaces(context: ToolContext, params: WorkspacesListInput) -> dict[str, Any]:
        workspace = await WorkspaceService(context.session, context.container).get(
            context.principal.workspace_id
        )
        return {
            "data": [_workspace_payload(workspace, None)],
            "next_cursor": None,
        }

    async def show_workspace(context: ToolContext, params: WorkspacesShowInput) -> dict[str, Any]:
        workspace = await WorkspaceService(context.session, context.container).get(
            context.principal.workspace_id
        )
        return {"data": _workspace_payload(workspace, None)}

    async def create_workspace(
        context: ToolContext, params: WorkspacesCreateInput
    ) -> dict[str, Any]:
        service = WorkspaceService(context.session, context.container)
        request = params.model_dump(mode="json", exclude={"idempotency_key"})
        replay = await context.container.idempotency.replay(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="workspaces_create",
            key=params.idempotency_key,
            request=request,
        )
        if replay is not None:
            return replay
        workspace = await service.create(
            actor=_agent(context),
            name=params.name,
            slug=params.slug,
        )
        payload = {"data": _workspace_payload(workspace, MembershipRole.ADMIN)}
        await context.container.idempotency.remember(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="workspaces_create",
            key=params.idempotency_key,
            request=request,
            response=payload,
        )
        return payload

    async def update_workspace(
        context: ToolContext, params: WorkspacesUpdateInput
    ) -> dict[str, Any]:
        workspace = await WorkspaceService(context.session, context.container).update(
            actor=_agent(context),
            workspace_id=context.principal.workspace_id,
            name=params.name,
        )
        return {"data": _workspace_payload(workspace, None)}

    async def list_members(context: ToolContext, params: MembersListInput) -> dict[str, Any]:
        views, next_cursor = await MembershipService(
            context.session, context.container
        ).list_members(
            workspace_id=context.principal.workspace_id,
            cursor=params.cursor,
            limit=params.limit,
        )
        return {
            "data": [member_payload(view).model_dump(mode="json") for view in views],
            "next_cursor": next_cursor,
        }

    async def invite_member(context: ToolContext, params: MembersInviteInput) -> dict[str, Any]:
        service = InvitationService(context.session, context.container)
        request = params.model_dump(mode="json", exclude={"idempotency_key"})
        replay = await context.container.idempotency.replay(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="members_invite",
            key=params.idempotency_key,
            request=request,
        )
        if replay is not None:
            return replay
        invitation, raw_token = await service.invite(
            actor=_agent(context),
            workspace_id=context.principal.workspace_id,
            email=str(params.email),
            role=params.role,
        )
        now = utc_now()
        base = invitation_payload(invitation, now)
        stored = {
            "data": {
                **base.model_dump(mode="json"),
                "token": None,
                "accept_url": None,
            }
        }
        await context.container.idempotency.remember(
            context.session,
            workspace_id=context.principal.workspace_id,
            action="members_invite",
            key=params.idempotency_key,
            request=request,
            response=stored,
        )
        accept_url = (
            f"{context.container.settings.services.frontend_url}/invitations/accept"
            f"?token={quote(raw_token, safe='')}"
        )
        created = invitation_created_payload(
            invitation,
            now=now,
            token=raw_token,
            accept_url=accept_url,
        )
        return {"data": created.model_dump(mode="json")}

    async def change_member_role(
        context: ToolContext, params: MembersChangeRoleInput
    ) -> dict[str, Any]:
        if not params.confirm:
            raise AppError(
                ErrorCode.CONFIRMATION_REQUIRED,
                "Подтвердите смену роли: передайте confirm=true",
                details={"action": "members_change_role", "user_id": str(params.user_id)},
            )
        view = await MembershipService(context.session, context.container).change_role(
            actor=_agent(context),
            workspace_id=context.principal.workspace_id,
            target_user_id=params.user_id,
            role=params.role,
        )
        return {"data": member_payload(view).model_dump(mode="json")}

    async def remove_member(context: ToolContext, params: MembersRemoveInput) -> dict[str, Any]:
        if not params.confirm:
            raise AppError(
                ErrorCode.CONFIRMATION_REQUIRED,
                "Подтвердите удаление участника: передайте confirm=true",
                details={"action": "members_remove", "user_id": str(params.user_id)},
            )
        await MembershipService(context.session, context.container).remove(
            actor=_agent(context),
            workspace_id=context.principal.workspace_id,
            target_user_id=params.user_id,
        )
        return {"data": {"user_id": str(params.user_id), "removed": True}}

    async def show_branding(context: ToolContext, params: BrandingShowInput) -> dict[str, Any]:
        service = BrandingService(context.session, context.container)
        branding = await service.get(context.principal.workspace_id)
        available = await service.white_label_available(context.principal.workspace_id)
        payload = branding_payload(
            branding,
            workspace_id=context.principal.workspace_id,
            api_prefix=context.container.settings.api.prefix,
            white_label_available=available,
        )
        return {"data": payload.model_dump(mode="json")}

    async def update_branding(context: ToolContext, params: BrandingUpdateInput) -> dict[str, Any]:
        service = BrandingService(context.session, context.container)
        fields = params.model_fields_set
        actor = _agent(context)
        branding = None
        if "display_name" in fields or "theme" in fields:
            branding = await service.update(
                actor=actor,
                workspace_id=context.principal.workspace_id,
                display_name=params.display_name,
                theme=params.theme,
                set_display_name="display_name" in fields,
                set_theme="theme" in fields,
            )
        if params.logo_base64 is not None:
            branding = await service.set_logo_base64(
                actor=actor,
                workspace_id=context.principal.workspace_id,
                encoded=params.logo_base64,
            )
        if branding is None:
            branding = await service.get(context.principal.workspace_id)
        available = await service.white_label_available(context.principal.workspace_id)
        payload = branding_payload(
            branding,
            workspace_id=context.principal.workspace_id,
            api_prefix=context.container.settings.api.prefix,
            white_label_available=available,
        )
        return {"data": payload.model_dump(mode="json")}

    return [
        build_tool(
            name="workspaces_list",
            description="Workspace, к которому привязан ключ агента",
            scope=ApiKeyScope.WORKSPACES_VIEW,
            input_model=WorkspacesListInput,
            handler=list_workspaces,
        ),
        build_tool(
            name="workspaces_show",
            description="Карточка workspace ключа агента",
            scope=ApiKeyScope.WORKSPACES_VIEW,
            input_model=WorkspacesShowInput,
            handler=show_workspace,
        ),
        build_tool(
            name="workspaces_create",
            description="Создать новый workspace; владелец ключа становится администратором",
            scope=ApiKeyScope.WORKSPACES_MANAGE,
            input_model=WorkspacesCreateInput,
            handler=create_workspace,
        ),
        build_tool(
            name="workspaces_update",
            description="Переименовать workspace ключа агента",
            scope=ApiKeyScope.WORKSPACES_MANAGE,
            input_model=WorkspacesUpdateInput,
            handler=update_workspace,
        ),
        build_tool(
            name="members_list",
            description="Участники workspace с ролями и email",
            scope=ApiKeyScope.WORKSPACES_VIEW,
            input_model=MembersListInput,
            handler=list_members,
        ),
        build_tool(
            name="members_invite",
            description=(
                "Пригласить пользователя по email с ролью; токен приглашения показывается один раз"
            ),
            scope=ApiKeyScope.MEMBERS_MANAGE,
            input_model=MembersInviteInput,
            handler=invite_member,
        ),
        build_tool(
            name="members_change_role",
            description=(
                "Сменить роль участника workspace; требует confirm=true, "
                "последнего администратора снять нельзя"
            ),
            scope=ApiKeyScope.MEMBERS_MANAGE,
            input_model=MembersChangeRoleInput,
            handler=change_member_role,
        ),
        build_tool(
            name="members_remove",
            description=(
                "Удалить участника из workspace; требует confirm=true, "
                "последнего администратора удалить нельзя"
            ),
            scope=ApiKeyScope.MEMBERS_MANAGE,
            input_model=MembersRemoveInput,
            handler=remove_member,
        ),
        build_tool(
            name="branding_show",
            description=(
                "Брендирование workspace: название, тема, логотип и доступность White Label"
            ),
            scope=ApiKeyScope.WORKSPACES_VIEW,
            input_model=BrandingShowInput,
            handler=show_branding,
        ),
        build_tool(
            name="branding_update",
            description=(
                "Обновить название, тему или логотип workspace; значения сохраняются всегда"
            ),
            scope=ApiKeyScope.BRANDING_MANAGE,
            input_model=BrandingUpdateInput,
            handler=update_branding,
        ),
    ]
