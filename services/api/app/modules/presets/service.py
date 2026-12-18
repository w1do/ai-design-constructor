import base64
import json
import re
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from uiforge_design_system import PresetCatalog, SpecIssue, validate_spec

from app.core.container import Container
from app.core.contracts import ActorContext, AuditEvent, DesignSystemsPort, SpecRecord
from app.core.errors import AppError, ErrorCode
from app.modules.presets.models import Preset
from app.modules.presets.repository import PresetRepository

TAG_PATTERN = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
BUILTIN_PREFIX = "builtin:"


@dataclass(frozen=True)
class PresetView:
    id: str
    source: str
    name: str
    description: str | None
    project_type: str
    tags: list[str]
    content: dict[str, Any]
    created_at: datetime | None


@lru_cache
def default_catalog() -> PresetCatalog:
    return PresetCatalog.load_default()


def builtin_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "preset"


def issues_payload(issues: tuple[SpecIssue, ...]) -> list[dict[str, str]]:
    return [{"path": issue.path, "code": issue.code, "message": issue.message} for issue in issues]


def _builtin_views() -> list[PresetView]:
    views: list[PresetView] = []
    for spec in default_catalog().presets:
        meta = spec.meta
        views.append(
            PresetView(
                id=f"{BUILTIN_PREFIX}{builtin_slug(meta.name)}",
                source="builtin",
                name=meta.name,
                description=meta.description or None,
                project_type=meta.project_type,
                tags=list(meta.tags),
                content=spec.model_dump(mode="json"),
                created_at=None,
            )
        )
    return views


def _custom_view(preset: Preset) -> PresetView:
    content = dict(preset.content)
    meta = content.get("meta", {})
    project_type = str(meta.get("project_type", "other")) if isinstance(meta, dict) else "other"
    return PresetView(
        id=str(preset.id),
        source="workspace",
        name=preset.name,
        description=preset.description,
        project_type=project_type,
        tags=list(preset.tags),
        content=content,
        created_at=preset.created_at,
    )


def _encode_cursor(view: PresetView) -> str:
    raw = json.dumps({"name": view.name.lower(), "id": view.id}, separators=(",", ":")).encode(
        "utf-8"
    )
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        padding = "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(cursor + padding))
        return str(payload["name"]), str(payload["id"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise AppError(ErrorCode.VALIDATION_FAILED, "Некорректный курсор пагинации") from exc


class PresetService:
    def __init__(self, session: AsyncSession, container: Container, workspace_id: UUID) -> None:
        self._session = session
        self._container = container
        self._workspace_id = workspace_id
        self._presets = PresetRepository(session, workspace_id)

    async def _all_views(self) -> list[PresetView]:
        custom = [_custom_view(preset) for preset in await self._presets.list_all()]
        return [*_builtin_views(), *custom]

    async def list_presets(
        self,
        *,
        search: str | None,
        tags: list[str],
        project_type: str | None,
        match: str,
        cursor: str | None,
        limit: int,
    ) -> tuple[list[PresetView], str | None]:
        views = await self._all_views()
        query = (search or "").strip().lower()
        normalized_tags = {tag.strip().lower() for tag in tags if tag.strip()}
        filtered: list[PresetView] = []
        for view in views:
            if project_type is not None and view.project_type != project_type:
                continue
            item_tags = {tag.lower() for tag in view.tags}
            if normalized_tags:
                if match == "all" and not normalized_tags.issubset(item_tags):
                    continue
                if match == "any" and not normalized_tags.intersection(item_tags):
                    continue
            if (
                query
                and query not in view.name.lower()
                and not any(query in tag for tag in item_tags)
            ):
                continue
            filtered.append(view)
        filtered.sort(key=lambda view: (view.name.lower(), view.id))
        if cursor is not None:
            position = _decode_cursor(cursor)
            filtered = [view for view in filtered if (view.name.lower(), view.id) > position]
        page = filtered[:limit]
        next_cursor = None
        if len(filtered) > limit and page:
            next_cursor = _encode_cursor(page[-1])
        return page, next_cursor

    async def _resolve(self, preset_ref: str) -> PresetView:
        if preset_ref.startswith(BUILTIN_PREFIX):
            for view in _builtin_views():
                if view.id == preset_ref:
                    return view
            raise AppError(ErrorCode.NOT_FOUND, "Пресет не найден")
        try:
            preset_id = UUID(preset_ref)
        except ValueError as exc:
            raise AppError(
                ErrorCode.VALIDATION_FAILED, "Некорректный идентификатор пресета"
            ) from exc
        preset = await self._presets.get(preset_id)
        if preset is None:
            raise AppError(ErrorCode.NOT_FOUND, "Пресет не найден")
        return _custom_view(preset)

    async def show(self, preset_ref: str) -> PresetView:
        return await self._resolve(preset_ref)

    def _clean_tags(self, tags: list[str]) -> list[str]:
        cleaned: list[str] = []
        for tag in tags:
            candidate = tag.strip().lower()
            if not TAG_PATTERN.match(candidate):
                raise AppError(
                    ErrorCode.VALIDATION_FAILED,
                    "Некорректный тег пресета",
                    details={
                        "errors": [
                            {
                                "field": "tags",
                                "code": "invalid_format",
                                "message": f"Тег должен быть латиницей: {candidate!r}",
                            }
                        ]
                    },
                )
            if candidate not in cleaned:
                cleaned.append(candidate)
        if len(cleaned) > 20:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Слишком много тегов пресета",
                details={
                    "errors": [
                        {
                            "field": "tags",
                            "code": "too_long",
                            "message": "Не больше 20 тегов",
                        }
                    ]
                },
            )
        return cleaned

    def _clean_content(self, name: str, content: dict[str, Any]) -> dict[str, Any]:
        validated = validate_spec(content)
        if validated.spec is None:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Спека пресета не прошла валидацию",
                details={"errors": issues_payload(validated.errors)},
            )
        payload = validated.spec.model_dump(mode="json")
        payload["meta"]["name"] = name
        revalidated = validate_spec(payload)
        if revalidated.spec is None:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                "Спека пресета не прошла валидацию",
                details={"errors": issues_payload(revalidated.errors)},
            )
        return revalidated.spec.model_dump(mode="json")

    async def create(
        self,
        *,
        actor: ActorContext,
        name: str,
        description: str | None,
        tags: list[str],
        content: dict[str, Any],
    ) -> PresetView:
        clean_name = name.strip()
        if not clean_name:
            raise AppError(ErrorCode.VALIDATION_FAILED, "Название пресета не может быть пустым")
        clean_tags = self._clean_tags(tags)
        clean_content = self._clean_content(clean_name, content)
        clean_description = description.strip() if description else None
        if clean_description is None:
            meta_description = clean_content["meta"].get("description")
            clean_description = meta_description or None
        await self._container.entitlements.check_limit(self._workspace_id, "presets")
        preset = await self._presets.create(
            name=clean_name,
            description=clean_description,
            tags=clean_tags,
            content=clean_content,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="preset.created",
                entity="preset",
                entity_id=str(preset.id),
                details={"name": clean_name, "tags": clean_tags},
            ),
        )
        return _custom_view(preset)

    async def apply(self, *, actor: ActorContext, project_id: UUID, preset_ref: str) -> SpecRecord:
        view = await self._resolve(preset_ref)
        port: DesignSystemsPort = self._container.resolve(DesignSystemsPort)
        record = await port.apply_spec(
            self._session,
            workspace_id=self._workspace_id,
            project_id=project_id,
            content=view.content,
            openspec=None,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="preset.applied",
                entity="project",
                entity_id=str(project_id),
                details={
                    "preset_id": view.id,
                    "preset_name": view.name,
                    "version": record.version,
                },
            ),
        )
        return record
