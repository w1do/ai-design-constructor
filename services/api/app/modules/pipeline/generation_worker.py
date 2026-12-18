import asyncio
import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import cast
from uuid import UUID, uuid4

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from uiforge_design_system import (
    Defect,
    DesignSystemSpec,
    OpenSpecParseResult,
    ReferenceAnalysis,
    ReferenceValidationError,
    SpecIssue,
    aggregate_reference_analyses,
    analyze_reference_image,
    defect_prompt_block,
    parse_openspec_response,
    render_openspec_prompt,
    validate_reference_batch,
    validate_spec,
)

from app.core.background import BackgroundJob
from app.core.container import Container
from app.core.contracts import (
    ActorKind,
    AuditEvent,
    CodeAgentPort,
    LlmPort,
    StoragePort,
)
from app.core.db import utc_now
from app.core.errors import AppError, ErrorCode
from app.core.settings import Settings
from app.modules.pipeline.assets import AssetsSearchClient
from app.modules.pipeline.code_agent import CodeAgentError
from app.modules.pipeline.llm import LlmError, LlmPartialResponseError
from app.modules.pipeline.premium import (
    apply_assets,
    fetch_spec_assets,
    run_checklist_cycle,
)
from app.modules.pipeline.repository import (
    ArtifactRepository,
    ProjectRepository,
    QueuedRunRepository,
    ReferenceAssetRepository,
    RunRepository,
    SpecRepository,
)

STAGE_ANALYZE_REQUEST = "analyze_request"
STAGE_BUILD_DESIGN_SYSTEM = "build_design_system"
STAGE_FETCH_ASSETS = "fetch_assets"
STAGE_CHECKLIST = "checklist"
STAGE_GENERATE_COMPONENTS = "generate_components"
PARTIAL_CODES = frozenset({"partial_response", "missing_sections"})
MAX_SPEC_REPAIR_ATTEMPTS = 2


def _analyze_references(data: Sequence[bytes]) -> ReferenceAnalysis:
    validate_reference_batch(data)
    analyses = [analyze_reference_image(item) for item in data]
    return aggregate_reference_analyses(analyses)


def _serialize_issues(issues: Sequence[SpecIssue]) -> str:
    return json.dumps(
        [{"path": issue.path, "code": issue.code, "message": issue.message} for issue in issues],
        ensure_ascii=False,
    )


def _repair_messages(
    base_messages: list[dict[str, str]],
    content: str,
    errors: str,
) -> list[dict[str, str]]:
    messages = list(base_messages)
    if content:
        messages.append({"role": "assistant", "content": content})
    messages.append(
        {
            "role": "user",
            "content": (
                "Ответ не прошёл проверку OpenSpec и JSON-спеки. Исправь ошибки и верни только "
                f"один JSON-объект по формату из системного сообщения. Ошибки: {errors}"
            ),
        }
    )
    return messages


def _artifact_content_type(path: str) -> str:
    if path.endswith(".json"):
        return "application/json"
    if path.endswith(".md"):
        return "text/markdown"
    if path.endswith(".css"):
        return "text/css"
    if path.endswith((".ts", ".tsx", ".mjs", ".js")):
        return "text/plain; charset=utf-8"
    if path.endswith(".astro"):
        return "text/plain; charset=utf-8"
    return "text/plain; charset=utf-8"


class GenerationProcessor:
    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        container: Container,
    ) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._container = container

    async def _fail(
        self,
        workspace_id: UUID,
        run_id: UUID,
        status: str,
        error_code: str,
        error_message: str,
    ) -> None:
        async with self._session_factory() as session, session.begin():
            run = await RunRepository(session, workspace_id).get(run_id)
            if run is None:
                return
            run.status = status
            run.error_code = error_code[:64]
            run.error_message = error_message[:2000]
            run.finished_at = utc_now()
            await session.flush()
            await self._container.audit.record(
                session,
                AuditEvent(
                    workspace_id=workspace_id,
                    actor=ActorKind.SYSTEM,
                    user_id=run.created_by_user_id,
                    action="generation.partial" if status == "partial" else "generation.failed",
                    entity="generation_run",
                    entity_id=str(run.id),
                    details={"project_id": str(run.project_id), "error_code": error_code},
                ),
            )

    async def fail_internal(self, workspace_id: UUID, run_id: UUID) -> None:
        await self._fail(
            workspace_id,
            run_id,
            "failed",
            "internal_error",
            "Внутренняя ошибка генерации",
        )

    async def _set_stage(
        self,
        workspace_id: UUID,
        run_id: UUID,
        stage: str,
        references_analysis: dict[str, object] | None = None,
    ) -> None:
        async with self._session_factory() as session, session.begin():
            run = await RunRepository(session, workspace_id).get(run_id)
            if run is None or run.status != "running":
                return
            run.stage = stage
            if references_analysis is not None:
                run.references_analysis = references_analysis
            await session.flush()

    async def _load_run(
        self, workspace_id: UUID, run_id: UUID
    ) -> tuple[UUID, str, list[UUID], DesignSystemSpec | None]:
        async with self._session_factory() as session, session.begin():
            run = await RunRepository(session, workspace_id).get(run_id)
            if run is None:
                raise AppError(ErrorCode.NOT_FOUND, "Генерация не найдена")
            project_id = run.project_id
            if await ProjectRepository(session, workspace_id).get(project_id) is None:
                raise AppError(ErrorCode.NOT_FOUND, "Проект не найден")
            reference_ids = [UUID(str(item)) for item in (run.reference_ids or [])]
            latest = await SpecRepository(session, workspace_id).latest(project_id)
            preset = None
            if latest is not None:
                validated = validate_spec(latest.content)
                preset = validated.spec
            return project_id, run.prompt or "", reference_ids, preset

    async def _load_references(
        self, workspace_id: UUID, project_id: UUID, reference_ids: list[UUID]
    ) -> list[bytes]:
        if not reference_ids:
            return []
        async with self._session_factory() as session, session.begin():
            assets = await ReferenceAssetRepository(session, workspace_id).get_many(
                project_id, reference_ids
            )
            if len(assets) != len(reference_ids):
                raise AppError(ErrorCode.NOT_FOUND, "Референс не найден")
            keys = [assets[asset_id].storage_key for asset_id in reference_ids]
        storage: StoragePort = self._container.resolve(StoragePort)
        return [await storage.load(workspace_id, key) for key in keys]

    async def process(self, workspace_id: UUID, run_id: UUID) -> None:
        try:
            await self._process(workspace_id, run_id)
        except LlmError as exc:
            status = "partial" if exc.code in PARTIAL_CODES else "failed"
            await self._fail(workspace_id, run_id, status, exc.code, f"{exc.code}: {exc.message}")
        except CodeAgentError as exc:
            await self._fail(workspace_id, run_id, "failed", exc.code, exc.message)
        except ReferenceValidationError as exc:
            await self._fail(workspace_id, run_id, "failed", exc.code, str(exc))
        except AppError as exc:
            await self._fail(workspace_id, run_id, "failed", exc.code.value, exc.message)
        except Exception:
            structlog.get_logger("pipeline.worker").exception(
                "generation_processing_failed",
                run_id=str(run_id),
                workspace_id=str(workspace_id),
            )
            await self.fail_internal(workspace_id, run_id)

    async def _process(self, workspace_id: UUID, run_id: UUID) -> None:
        project_id, prompt, reference_ids, preset = await self._load_run(workspace_id, run_id)
        reference_data = await self._load_references(workspace_id, project_id, reference_ids)
        analysis = None
        analysis_payload: dict[str, object] | None = None
        if reference_data:
            analysis = await asyncio.to_thread(_analyze_references, reference_data)
            analysis_payload = analysis.model_dump(mode="json")
        await self._set_stage(
            workspace_id,
            run_id,
            STAGE_BUILD_DESIGN_SYSTEM,
            analysis_payload,
        )
        project_type_hint = preset.meta.project_type if preset is not None else None
        messages = render_openspec_prompt(
            prompt,
            references_analysis=analysis,
            project_type_hint=project_type_hint,
            preset=preset,
        )
        llm: LlmPort = self._container.resolve(LlmPort)
        base_messages = [{"role": message.role, "content": message.content} for message in messages]
        parsed = await self._request_openspec(llm, workspace_id, run_id, base_messages)
        if parsed is None:
            return
        if parsed.openspec is None or parsed.spec is None:
            await self._fail(
                workspace_id,
                run_id,
                "failed",
                "invalid_spec",
                "Ответ LLM не содержит OpenSpec и JSON-спеку",
            )
            return
        spec_payload = parsed.spec.model_dump(mode="json")
        openspec_payload = parsed.openspec.model_dump(mode="json")
        summary = spec_payload.get("references_summary")
        if isinstance(summary, dict):
            summary["count"] = len(reference_ids)
            summary["analysis"] = analysis_payload
            conflicts = openspec_payload.get("conflicts")
            if isinstance(conflicts, list) and conflicts:
                summary["conflicts"] = conflicts
        validated = validate_spec(spec_payload)
        if validated.spec is None:
            first_code = validated.errors[0].code if validated.errors else "invalid_spec"
            message = "; ".join(
                f"{issue.path}: {issue.message}" if issue.path else issue.message
                for issue in validated.errors[:20]
            )
            await self._fail(workspace_id, run_id, "failed", first_code, message)
            return
        spec = validated.spec
        spec_payload = spec.model_dump(mode="json")
        openspec_payload["json_spec"] = spec_payload
        await self._set_stage(workspace_id, run_id, STAGE_FETCH_ASSETS)
        assets_client = cast(
            AssetsSearchClient | None,
            self._container.ports.get(AssetsSearchClient),
        )
        bundle = await fetch_spec_assets(
            spec,
            assets_client,
            timeout_s=self._settings.media_assets.timeout_s,
            trusted_hosts=self._settings.media_assets.trusted_hosts,
        )
        with_assets = spec
        try:
            candidate = apply_assets(spec, bundle)
            candidate_check = validate_spec(candidate.model_dump(mode="json"))
            if candidate_check.spec is not None:
                with_assets = candidate_check.spec
        except Exception:
            structlog.get_logger("pipeline.worker").warning(
                "assets_apply_failed",
                run_id=str(run_id),
            )
        await self._set_stage(workspace_id, run_id, STAGE_CHECKLIST)

        async def regenerate(
            _current: DesignSystemSpec, defects: list[Defect]
        ) -> DesignSystemSpec | None:
            regenerate_messages = render_openspec_prompt(
                prompt,
                references_analysis=analysis,
                project_type_hint=project_type_hint,
                preset=preset,
            )
            payload_messages = [
                {"role": message.role, "content": message.content}
                for message in regenerate_messages
            ]
            payload_messages[-1]["content"] = (
                payload_messages[-1]["content"] + "\n\n" + defect_prompt_block(defects)
            )
            try:
                regenerate_text = await llm.chat(payload_messages)
            except LlmError:
                structlog.get_logger("pipeline.worker").warning(
                    "checklist_regeneration_failed",
                    run_id=str(run_id),
                )
                return None
            parsed_candidate = parse_openspec_response(regenerate_text)
            if not parsed_candidate.ok or parsed_candidate.spec is None:
                return None
            checked_candidate = validate_spec(parsed_candidate.spec.model_dump(mode="json"))
            if checked_candidate.spec is None:
                return None
            try:
                merged_candidate = apply_assets(checked_candidate.spec, bundle)
                final_check = validate_spec(merged_candidate.model_dump(mode="json"))
            except Exception:
                return None
            return final_check.spec

        best_spec, checklist_report = await run_checklist_cycle(
            with_assets,
            regenerate,
            max_iterations=self._settings.pipeline.checklist_max_iterations,
        )
        spec_payload = best_spec.model_dump(mode="json")
        openspec_payload["json_spec"] = spec_payload
        await self._set_stage(workspace_id, run_id, STAGE_GENERATE_COMPONENTS)
        code_agent: CodeAgentPort = self._container.resolve(CodeAgentPort)
        code_result = await code_agent.generate(
            openspec=openspec_payload,
            spec=spec_payload,
            targets=("react", "astro"),
            checklist_report=checklist_report.model_dump(mode="json"),
            assets_report=bundle.report.model_dump(mode="json"),
        )
        if code_result.issues:
            await self._fail(
                workspace_id,
                run_id,
                "failed",
                "component_build_failed",
                "; ".join(code_result.issues[:20]),
            )
            return
        await self._persist(
            workspace_id,
            run_id,
            project_id,
            spec_payload,
            openspec_payload,
            code_result.files,
            code_result.incomplete,
            code_result.missing_components,
            bundle.report.model_dump(mode="json"),
            checklist_report.model_dump(mode="json"),
        )

    async def _request_openspec(
        self,
        llm: LlmPort,
        workspace_id: UUID,
        run_id: UUID,
        base_messages: list[dict[str, str]],
    ) -> OpenSpecParseResult | None:
        conversation = base_messages
        for attempt in range(MAX_SPEC_REPAIR_ATTEMPTS + 1):
            content = ""
            issues: tuple[SpecIssue, ...] = ()
            try:
                content = await llm.chat(conversation)
            except LlmPartialResponseError as exc:
                content = exc.content
                issues = (SpecIssue(path="", code=exc.code, message=exc.message),)
            else:
                parsed = parse_openspec_response(content)
                if parsed.ok and parsed.openspec is not None and parsed.spec is not None:
                    return parsed
                issues = parsed.errors or (
                    SpecIssue(
                        path="",
                        code="invalid_spec",
                        message="Ответ LLM не содержит OpenSpec и JSON-спеку",
                    ),
                )
            if attempt >= MAX_SPEC_REPAIR_ATTEMPTS:
                first_code = issues[0].code if issues else "invalid_spec"
                codes = {issue.code for issue in issues}
                status = "partial" if codes & PARTIAL_CODES else "failed"
                errors = _serialize_issues(issues)
                await self._fail(
                    workspace_id,
                    run_id,
                    status,
                    first_code,
                    f"{first_code}: {errors}",
                )
                return None
            conversation = _repair_messages(base_messages, content, _serialize_issues(issues))
        return None

    async def _persist(
        self,
        workspace_id: UUID,
        run_id: UUID,
        project_id: UUID,
        spec_payload: dict[str, object],
        openspec_payload: dict[str, object],
        files: Mapping[str, str],
        incomplete: bool,
        missing_components: tuple[str, ...],
        assets_report: dict[str, object],
        checklist_report: dict[str, object],
    ) -> None:
        storage: StoragePort = self._container.resolve(StoragePort)
        file_map = dict(files)
        prepared: list[tuple[str, bytes, str]] = []
        for path in sorted(file_map):
            data = str(file_map[path]).encode("utf-8")
            artifact_id = uuid4()
            storage_key = await storage.save(
                workspace_id,
                f"runs/{run_id}/artifacts/{artifact_id}",
                data,
            )
            prepared.append((path, data, storage_key))
        async with self._session_factory() as session, session.begin():
            run = await RunRepository(session, workspace_id).get(run_id)
            if run is None or run.status != "running":
                return
            latest = await SpecRepository(session, workspace_id).latest(project_id)
            version = latest.version + 1 if latest is not None else 1
            await SpecRepository(session, workspace_id).create(
                project_id=project_id,
                version=version,
                content=dict(spec_payload),
                openspec=dict(openspec_payload),
            )
            artifacts = ArtifactRepository(session, workspace_id)
            for path, data, storage_key in prepared:
                await artifacts.create(
                    run_id=run_id,
                    path=path,
                    content_type=_artifact_content_type(path),
                    size_bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                    storage_key=storage_key,
                )
            run.status = "partial" if incomplete else "succeeded"
            run.stage = STAGE_GENERATE_COMPONENTS
            run.assets_report = assets_report
            run.checklist_report = checklist_report
            run.spec_version = version
            run.error_code = "incomplete_components" if incomplete else None
            run.error_message = (
                f"Не сгенерированы компоненты: {', '.join(missing_components)}"
                if incomplete
                else None
            )
            run.finished_at = utc_now()
            await session.flush()
            await self._container.audit.record(
                session,
                AuditEvent(
                    workspace_id=workspace_id,
                    actor=ActorKind.SYSTEM,
                    user_id=run.created_by_user_id,
                    action="generation.partial" if incomplete else "generation.succeeded",
                    entity="generation_run",
                    entity_id=str(run.id),
                    details={
                        "project_id": str(project_id),
                        "spec_version": version,
                        "artifacts": len(prepared),
                        "missing_components": list(missing_components),
                    },
                ),
            )


class GenerationWorker(BackgroundJob):
    name = "pipeline_generation"

    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        container: Container,
    ) -> None:
        self.interval_seconds = settings.pipeline.worker_interval_seconds
        self._settings = settings
        self._session_factory = session_factory
        self._container = container
        self._processor = GenerationProcessor(settings, session_factory, container)

    async def run(self) -> None:
        async with self._session_factory() as session, session.begin():
            queued = await QueuedRunRepository(session).list_queued(
                self._settings.pipeline.worker_batch_size
            )
        for workspace_id, run_id in queued:
            claimed = False
            async with self._session_factory() as session, session.begin():
                claimed = await RunRepository(session, workspace_id).claim(run_id) is not None
            if claimed:
                await self._processor.process(workspace_id, run_id)
