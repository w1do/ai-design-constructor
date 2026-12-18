import hashlib
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from uiforge_design_system import ReferenceValidationError, validate_reference_batch

from app.core.container import Container
from app.core.contracts import ActorContext, AuditEvent, StoragePort
from app.core.errors import AppError, ErrorCode
from app.core.pagination import CursorPosition, decode_cursor, encode_cursor
from app.modules.pipeline.models import ReferenceAsset
from app.modules.pipeline.repository import ProjectRepository, ReferenceAssetRepository

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"


@dataclass(frozen=True)
class ReferenceInput:
    filename: str | None
    data: bytes


def reference_content_type(data: bytes) -> str:
    if data.startswith(PNG_MAGIC):
        return "image/png"
    if data.startswith(JPEG_MAGIC):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    raise AppError(ErrorCode.VALIDATION_FAILED, "Поддерживаются только PNG, JPEG и WebP")


def reference_extension(content_type: str) -> str:
    return {
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/webp": "webp",
    }[content_type]


def safe_filename(filename: str | None, extension: str) -> str:
    raw = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = "".join(char for char in raw if char.isprintable() and char not in {'"', "\x00"})
    cleaned = cleaned.strip()[:255]
    if not cleaned:
        cleaned = f"reference.{extension}"
    return cleaned


class ReferenceService:
    def __init__(self, session: AsyncSession, container: Container, workspace_id: UUID) -> None:
        self._session = session
        self._container = container
        self._workspace_id = workspace_id
        self._projects = ProjectRepository(session, workspace_id)
        self._references = ReferenceAssetRepository(session, workspace_id)

    def validate_inputs(self, inputs: list[ReferenceInput]) -> list[str]:
        limit = self._container.settings.pipeline.max_references
        if len(inputs) > limit:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                f"Принять можно не больше {limit} референсов",
                details={
                    "code": "too_many_references",
                    "errors": [
                        {
                            "field": "files",
                            "code": "too_many_references",
                            "message": f"Принять можно не больше {limit} референсов",
                        }
                    ],
                },
            )
        max_bytes = self._container.settings.pipeline.max_reference_bytes
        types: list[str] = []
        for item in inputs:
            if len(item.data) > max_bytes:
                raise AppError(
                    ErrorCode.PAYLOAD_TOO_LARGE,
                    "Файл референса больше допустимого размера",
                    details={"max_bytes": max_bytes},
                )
        try:
            validate_reference_batch([item.data for item in inputs])
        except ReferenceValidationError as exc:
            code = (
                ErrorCode.PAYLOAD_TOO_LARGE
                if exc.code == "file_too_large"
                else ErrorCode.VALIDATION_FAILED
            )
            raise AppError(
                code,
                str(exc),
                details={
                    "code": exc.code,
                    "errors": [{"field": "files", "code": exc.code, "message": str(exc)}],
                },
            ) from exc
        for item in inputs:
            types.append(reference_content_type(item.data))
        return types

    async def upload(
        self,
        *,
        actor: ActorContext,
        project_id: UUID,
        inputs: list[ReferenceInput],
    ) -> list[ReferenceAsset]:
        if await self._projects.get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        existing = await self._references.count_for_project(project_id)
        limit = self._container.settings.pipeline.max_references
        if existing + len(inputs) > limit:
            raise AppError(
                ErrorCode.VALIDATION_FAILED,
                f"В проекте не может быть больше {limit} референсов",
                details={
                    "code": "too_many_references",
                    "errors": [
                        {
                            "field": "files",
                            "code": "too_many_references",
                            "message": f"В проекте не может быть больше {limit} референсов",
                        }
                    ],
                },
            )
        content_types = self.validate_inputs(inputs)
        storage: StoragePort = self._container.resolve(StoragePort)
        stored: list[ReferenceAsset] = []
        for item, content_type in zip(inputs, content_types, strict=True):
            extension = reference_extension(content_type)
            asset_id = uuid4()
            key = f"projects/{project_id}/references/{asset_id}.{extension}"
            storage_key = await storage.save(self._workspace_id, key, item.data)
            asset = await self._references.create(
                project_id=project_id,
                filename=safe_filename(item.filename, extension),
                content_type=content_type,
                size_bytes=len(item.data),
                sha256=hashlib.sha256(item.data).hexdigest(),
                storage_key=storage_key,
            )
            stored.append(asset)
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="reference.uploaded",
                entity="project",
                entity_id=str(project_id),
                details={"count": len(stored)},
            ),
        )
        return stored

    async def list(
        self, *, project_id: UUID, cursor: str | None, limit: int
    ) -> tuple[list[ReferenceAsset], str | None]:
        if await self._projects.get(project_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
        position = decode_cursor(cursor)
        rows = await self._references.list_page(project_id, position, limit + 1)
        page = rows[:limit]
        next_cursor = None
        if len(rows) > limit and page:
            last = page[-1]
            next_cursor = encode_cursor(CursorPosition(created_at=last.created_at, id=last.id))
        return page, next_cursor
