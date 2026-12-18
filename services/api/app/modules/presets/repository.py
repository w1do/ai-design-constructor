from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.presets.models import Preset, PresetRevision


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

    async def update_content(self, preset: Preset, content: dict[str, Any]) -> Preset:
        preset.content = content
        await self._session.flush()
        return preset


class PresetRevisionRepository:
    def __init__(self, session: AsyncSession, workspace_id: UUID) -> None:
        self._session = session
        self._workspace_id = workspace_id

    async def list_for_key(self, preset_key: str) -> list[PresetRevision]:
        statement = (
            select(PresetRevision)
            .where(
                PresetRevision.workspace_id == self._workspace_id,
                PresetRevision.preset_key == preset_key,
            )
            .order_by(PresetRevision.revision.desc())
        )
        return list((await self._session.execute(statement)).scalars().all())

    async def get_revision(self, preset_key: str, revision: int) -> PresetRevision | None:
        statement = select(PresetRevision).where(
            PresetRevision.workspace_id == self._workspace_id,
            PresetRevision.preset_key == preset_key,
            PresetRevision.revision == revision,
        )
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def next_revision(self, preset_key: str) -> int:
        statement = select(func.max(PresetRevision.revision)).where(
            PresetRevision.workspace_id == self._workspace_id,
            PresetRevision.preset_key == preset_key,
        )
        current = (await self._session.execute(statement)).scalar_one_or_none()
        return int(current or 0) + 1

    async def deactivate_all(self, preset_key: str) -> None:
        statement = (
            update(PresetRevision)
            .where(
                PresetRevision.workspace_id == self._workspace_id,
                PresetRevision.preset_key == preset_key,
                PresetRevision.is_active.is_(True),
            )
            .values(is_active=False)
        )
        await self._session.execute(statement)

    async def create(
        self,
        *,
        preset_key: str,
        revision: int,
        content: dict[str, Any],
        checklist_report: dict[str, Any] | None,
        reason: str,
    ) -> PresetRevision:
        row = PresetRevision(
            workspace_id=self._workspace_id,
            preset_key=preset_key,
            revision=revision,
            content=content,
            checklist_report=checklist_report,
            reason=reason,
            is_active=True,
        )
        self._session.add(row)
        await self._session.flush()
        return row
