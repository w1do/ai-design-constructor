import base64
import binascii
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.contracts import ActorContext, AuditEvent
from app.core.db import utc_now
from app.core.errors import AppError, ErrorCode
from app.modules.workspaces.logo import MAX_LOGO_BYTES, prepare_logo
from app.modules.workspaces.models import Branding
from app.modules.workspaces.repository import BrandingRepository


class BrandingService:
    def __init__(self, session: AsyncSession, container: Container) -> None:
        self._session = session
        self._container = container

    async def get(self, workspace_id: UUID) -> Branding | None:
        return await BrandingRepository(self._session, workspace_id).get()

    async def update(
        self,
        *,
        actor: ActorContext,
        workspace_id: UUID,
        display_name: str | None = None,
        theme: dict[str, str] | None = None,
        set_display_name: bool = False,
        set_theme: bool = False,
    ) -> Branding:
        repository = BrandingRepository(self._session, workspace_id)
        branding = await repository.get_or_create()
        changed: list[str] = []
        if set_display_name:
            branding.display_name = display_name.strip() if display_name else None
            changed.append("display_name")
        if set_theme:
            branding.theme = dict(theme) if theme is not None else None
            changed.append("theme")
        if not changed:
            return branding
        await self._session.flush()
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="branding.updated",
                entity="branding",
                entity_id=str(workspace_id),
                details={"fields": changed},
            ),
        )
        return branding

    async def set_logo(self, *, actor: ActorContext, workspace_id: UUID, data: bytes) -> Branding:
        content_type, sanitized, sha256 = prepare_logo(data)
        branding = await BrandingRepository(self._session, workspace_id).get_or_create()
        branding.logo_content_type = content_type
        branding.logo_data = sanitized
        branding.logo_size_bytes = len(sanitized)
        branding.logo_sha256 = sha256
        branding.logo_updated_at = utc_now()
        await self._session.flush()
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="branding.logo_updated",
                entity="branding",
                entity_id=str(workspace_id),
                details={
                    "content_type": content_type,
                    "size_bytes": branding.logo_size_bytes,
                    "sha256": sha256,
                },
            ),
        )
        return branding

    async def set_logo_base64(
        self, *, actor: ActorContext, workspace_id: UUID, encoded: str
    ) -> Branding:
        try:
            data = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise AppError(
                ErrorCode.VALIDATION_FAILED, "Логотип передан не в корректном base64"
            ) from exc
        if len(data) > MAX_LOGO_BYTES:
            raise AppError(
                ErrorCode.PAYLOAD_TOO_LARGE,
                "Логотип больше 1 МБ",
                details={"max_bytes": MAX_LOGO_BYTES},
            )
        return await self.set_logo(actor=actor, workspace_id=workspace_id, data=data)

    async def get_logo(self, workspace_id: UUID) -> tuple[bytes, str]:
        branding = await self.get(workspace_id)
        if branding is None or branding.logo_data is None or branding.logo_content_type is None:
            raise AppError(ErrorCode.NOT_FOUND, "Логотип не загружен")
        return bytes(branding.logo_data), branding.logo_content_type

    async def white_label_available(self, workspace_id: UUID) -> bool:
        return await self._container.entitlements.can_use_white_label(workspace_id)

    async def require_white_label(self, workspace_id: UUID) -> None:
        if not await self.white_label_available(workspace_id):
            raise AppError(
                ErrorCode.PLAN_REQUIRED,
                "White Label доступен на тарифе Studio",
                details={"required_plan": "studio"},
            )
