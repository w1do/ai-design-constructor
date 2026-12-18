from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts import AuditEvent
from app.modules.audit.service import AuditService


class AuditPortAdapter:
    async def record(self, session: AsyncSession, event: AuditEvent) -> None:
        await AuditService(session).record(event)
