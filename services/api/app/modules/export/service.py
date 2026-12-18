import hashlib
import io
import zipfile
from collections.abc import Mapping
from pathlib import PurePosixPath
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from uiforge_design_system import validate_spec

from app.core.container import Container
from app.core.contracts import (
    ActorContext,
    AuditEvent,
    CodeAgentPort,
    DesignSystemsPort,
    StoragePort,
)
from app.core.errors import AppError, ErrorCode
from app.modules.export.models import ExportPackage
from app.modules.export.repository import ExportRepository
from app.modules.pipeline.repository import RunRepository


def safe_archive(files: Mapping[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for raw in sorted(files):
            if (
                not raw
                or raw.startswith("/")
                or "\\" in raw
                or "\x00" in raw
                or any(part in {"", ".", ".."} for part in PurePosixPath(raw).parts)
            ):
                raise AppError(
                    ErrorCode.BUILD_FAILED,
                    "Недопустимый путь в экспорт-пакете",
                )
            pure = PurePosixPath(raw)
            if str(pure) != raw:
                raise AppError(
                    ErrorCode.BUILD_FAILED,
                    "Недопустимый путь в экспорт-пакете",
                )
            info = zipfile.ZipInfo(filename=str(pure), date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[raw])
    return buffer.getvalue()


class ExportService:
    def __init__(self, session: AsyncSession, container: Container, workspace_id: UUID) -> None:
        self._session = session
        self._container = container
        self._workspace_id = workspace_id
        self._exports = ExportRepository(session, workspace_id)

    async def build(self, *, actor: ActorContext, project_id: UUID) -> ExportPackage:
        port: DesignSystemsPort = self._container.resolve(DesignSystemsPort)
        spec_record = await port.latest_spec(self._session, self._workspace_id, project_id)
        if spec_record is None:
            raise AppError(ErrorCode.NOT_FOUND, "Спека проекта не найдена")
        validated = validate_spec(spec_record.content)
        if validated.spec is None:
            raise AppError(
                ErrorCode.BUILD_FAILED,
                "Сохранённая спека не проходит валидацию",
                details={
                    "issues": [f"{issue.path}: {issue.message}" for issue in validated.errors]
                },
            )
        code_agent: CodeAgentPort = self._container.resolve(CodeAgentPort)
        latest_run = await RunRepository(self._session, self._workspace_id).latest_with_reports(
            project_id
        )
        reports: dict[str, dict[str, object]] = {}
        if latest_run is not None:
            if latest_run.checklist_report is not None:
                reports["checklist_report"] = dict(latest_run.checklist_report)
            if latest_run.assets_report is not None:
                reports["assets_report"] = dict(latest_run.assets_report)
        result = await code_agent.generate(
            openspec=spec_record.openspec,
            spec=spec_record.content,
            targets=("react", "astro"),
            **reports,
        )
        if result.issues:
            raise AppError(
                ErrorCode.BUILD_FAILED,
                "Сборка экспорт-пакета не прошла проверку",
                details={"issues": list(result.issues)},
            )
        archive = safe_archive(dict(result.files))
        export_id = uuid4()
        storage: StoragePort = self._container.resolve(StoragePort)
        storage_key = await storage.save(
            self._workspace_id,
            f"projects/{project_id}/exports/{export_id}.zip",
            archive,
        )
        package = await self._exports.create(
            export_id=export_id,
            project_id=project_id,
            spec_id=spec_record.id,
            spec_version=spec_record.version,
            manifest=dict(result.manifest),
            incomplete=result.incomplete,
            missing_components=list(result.missing_components),
            issues=list(result.issues),
            size_bytes=len(archive),
            sha256=hashlib.sha256(archive).hexdigest(),
            storage_key=storage_key,
            created_by_user_id=actor.user_id,
        )
        await self._container.audit.record(
            self._session,
            AuditEvent(
                workspace_id=self._workspace_id,
                actor=actor.kind,
                user_id=actor.user_id,
                action="export.built",
                entity="export_package",
                entity_id=str(package.id),
                details={
                    "project_id": str(project_id),
                    "spec_version": package.spec_version,
                    "incomplete": package.incomplete,
                    "missing_components": package.missing_components,
                },
            ),
        )
        return package

    async def get(self, *, project_id: UUID, export_id: UUID) -> ExportPackage:
        package = await self._exports.get(project_id, export_id)
        if package is None:
            raise AppError(ErrorCode.NOT_FOUND, "Экспорт не найден")
        return package

    async def download(self, *, project_id: UUID, export_id: UUID) -> tuple[bytes, str]:
        package = await self.get(project_id=project_id, export_id=export_id)
        storage: StoragePort = self._container.resolve(StoragePort)
        data = await storage.load(self._workspace_id, package.storage_key)
        return data, f"export-{package.id}.zip"
