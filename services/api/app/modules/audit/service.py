from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts import AuditEvent
from app.modules.audit.models import AuditLog
from app.modules.audit.repository import AuditRepository


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = AuditRepository(session)

    async def record(self, event: AuditEvent) -> None:
        entry = AuditLog(
            workspace_id=event.workspace_id,
            actor=event.actor.value,
            user_id=event.user_id,
            action=event.action,
            entity=event.entity,
            entity_id=event.entity_id,
            details=dict(event.details) if event.details is not None else None,
        )
        await self._repository.add(entry)
