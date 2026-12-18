from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.presets.models import Preset


class PresetRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def list_all(self) -> list[Preset]:
        statement = (
            select(Preset)
            .where(Preset.workspace_id == self._workspace_id)
            .order_by(Preset.created_at.desc(), Preset.id.desc())
        )
        return list((await self._session.execute(statement)).scalars().all())

    async def get(self, preset_id: UUID) -> Preset | None:
        statement = select(Preset).where(
            Preset.workspace_id == self._workspace_id,
            Preset.id == preset_id,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def create(
        self,
        *,
        name: str,
        description: str | None,
        tags: list[str],
        content: dict[str, object],
    ) -> Preset:
        preset = Preset(
            workspace_id=self._workspace_id,
            name=name,
            description=description,
            tags=tags,
            content=content,
        )
        self._session.add(preset)
        await self._session.flush()
        return preset
