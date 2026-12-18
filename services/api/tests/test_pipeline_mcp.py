import asyncio
import base64
import contextlib
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
from app.modules.audit.models import AuditLog
from fastapi import FastAPI
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pipeline_support import (
    llm_handler,
    new_account,
    openspec_payload,
    pipeline_app,
    png_bytes,
)
from sqlalchemy import select
from support import create_api_key, opened_session
from uiforge_design_system import PresetCatalog

NEW_SCOPES = [
    "projects.view",
    "projects.manage",
    "presets.view",
    "presets.manage",
    "generation.run",
    "specs.manage",
    "exports.build",
    "llm.check",
]


@contextlib.asynccontextmanager
async def mcp_session(app: FastAPI, api_key: str) -> AsyncIterator[ClientSession]:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=httpx.Timeout(30.0),
    ) as http_client:
        async with streamable_http_client("http://testserver/mcp", http_client=http_client) as (
            read_stream,
            write_stream,
            _,
        ):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session


async def call_tool(
    session: ClientSession, name: str, arguments: dict[str, Any] | None = None
) -> tuple[bool, dict[str, Any]]:
    result: Any = await session.call_tool(name, arguments or {})
    body: dict[str, Any] = json.loads(str(result.content[0].text))
    return bool(result.isError), body


async def test_pipeline_mcp_tools_end_to_end(tmp_path: Path) -> None:
    text = json.dumps(openspec_payload(), ensure_ascii=False)
    async with pipeline_app(tmp_path, llm_handler(text)) as (app, _):
        account = await new_account(app)
        created_key = await create_api_key(account, scopes=NEW_SCOPES)
        key = str(created_key["key"])
        preset_spec = PresetCatalog.load_default().find_by_name("SaaS Light")
        assert preset_spec is not None
        async with mcp_session(app, key) as session:
            error, check = await call_tool(session, "llm_check")
            assert error is False
            assert check["data"]["ok"] is True

            create_args = {"name": "MCP проект", "idempotency_key": "mcp-project-0001"}
            error, created = await call_tool(session, "projects_create", create_args)
            assert error is False
            project_id = created["data"]["id"]
            error, replayed = await call_tool(session, "projects_create", create_args)
            assert error is False
            assert replayed["data"]["id"] == project_id
            conflict_error, conflict = await call_tool(
                session,
                "projects_create",
                {"name": "Другой", "idempotency_key": "mcp-project-0001"},
            )
            assert conflict_error is True
            assert conflict["error"]["code"] == "idempotency_conflict"

            error, listed = await call_tool(session, "projects_list")
            assert error is False
            assert [item["id"] for item in listed["data"]] == [project_id]
            error, shown = await call_tool(session, "projects_show", {"project_id": project_id})
            assert error is False
            assert shown["data"]["name"] == "MCP проект"
            error, updated = await call_tool(
                session,
                "projects_update",
                {"project_id": project_id, "description": "Описание"},
            )
            assert error is False
            assert updated["data"]["description"] == "Описание"

            error, uploaded = await call_tool(
                session,
                "projects_reference_upload",
                {
                    "project_id": project_id,
                    "files": [
                        {
                            "filename": "ref.png",
                            "content_base64": base64.b64encode(png_bytes()).decode("ascii"),
                        }
                    ],
                    "idempotency_key": "mcp-ref-0001",
                },
            )
            assert error is False
            reference_id = uploaded["data"][0]["id"]
            error, references = await call_tool(
                session, "projects_references_list", {"project_id": project_id}
            )
            assert error is False
            assert [item["id"] for item in references["data"]] == [reference_id]

            start_args = {
                "project_id": project_id,
                "prompt": "Тёмный SaaS",
                "reference_ids": [reference_id],
                "idempotency_key": "mcp-generation-0001",
            }
            error, started = await call_tool(session, "generation_start", start_args)
            assert error is False
            run_id = started["data"]["id"]
            error, replayed_run = await call_tool(session, "generation_start", start_args)
            assert error is False
            assert replayed_run["data"]["id"] == run_id

            deadline = asyncio.get_running_loop().time() + 8
            last: dict[str, Any] = {}
            while asyncio.get_running_loop().time() < deadline:
                error, status = await call_tool(
                    session,
                    "generation_status",
                    {"project_id": project_id, "run_id": run_id},
                )
                assert error is False
                last = status["data"]
                if last["status"] in {"succeeded", "partial", "failed"}:
                    break
                await asyncio.sleep(0.05)
            assert last["status"] == "succeeded"
            assert last["spec_version"] == 1

            error, generations = await call_tool(
                session, "generations_list", {"project_id": project_id}
            )
            assert error is False
            assert generations["data"][0]["id"] == run_id

            error, spec = await call_tool(session, "specs_show", {"project_id": project_id})
            assert error is False
            assert spec["data"]["version"] == 1
            error, patched = await call_tool(
                session,
                "specs_patch",
                {
                    "project_id": project_id,
                    "version": 1,
                    "patch": [{"op": "replace", "path": "/tokens/radii/lg", "value": "14px"}],
                },
            )
            assert error is False
            assert patched["data"]["version"] == 2

            error, presets = await call_tool(
                session, "presets_list", {"tags": ["saas"], "limit": 100}
            )
            assert error is False
            ids = {item["id"] for item in presets["data"]}
            assert "builtin:saas-modern" in ids
            assert "builtin:saas-light" in ids
            error, shown_preset = await call_tool(
                session, "presets_show", {"preset_id": "builtin:saas-modern"}
            )
            assert error is False
            assert shown_preset["data"]["content"]["meta"]["name"] == "SaaS Modern"
            error, custom = await call_tool(
                session,
                "presets_create",
                {
                    "name": "MCP пресет",
                    "tags": ["mcp"],
                    "content": preset_spec.model_dump(mode="json"),
                    "idempotency_key": "mcp-preset-0001",
                },
            )
            assert error is False
            custom_id = custom["data"]["id"]
            error, applied = await call_tool(
                session,
                "presets_apply",
                {"project_id": project_id, "preset_id": custom_id},
            )
            assert error is False
            assert applied["data"]["version"] == 3

            error, exported = await call_tool(
                session,
                "export_build",
                {"project_id": project_id, "idempotency_key": "mcp-export-0001"},
            )
            assert error is False
            export_id = exported["data"]["id"]
            assert exported["data"]["incomplete"] is False
            error, download_info = await call_tool(
                session,
                "export_download_info",
                {"project_id": project_id, "export_id": export_id},
            )
            assert error is False
            assert download_info["data"]["download_url"].endswith("/download")

            error, retried = await call_tool(
                session,
                "generation_retry",
                {"project_id": project_id, "run_id": run_id},
            )
            assert error is False
            assert retried["data"]["attempt"] == 2
            assert retried["data"]["parent_run_id"] == run_id
            deadline = asyncio.get_running_loop().time() + 8
            retry_id = retried["data"]["id"]
            while asyncio.get_running_loop().time() < deadline:
                error, status = await call_tool(
                    session,
                    "generation_status",
                    {"project_id": project_id, "run_id": retry_id},
                )
                assert error is False
                if status["data"]["status"] in {"succeeded", "partial", "failed"}:
                    assert status["data"]["status"] == "succeeded"
                    break
                await asyncio.sleep(0.05)

            error, refused = await call_tool(
                session, "projects_delete", {"project_id": project_id, "confirm": False}
            )
            assert error is True
            assert refused["error"]["code"] == "confirmation_required"
            error, deleted = await call_tool(
                session, "projects_delete", {"project_id": project_id, "confirm": True}
            )
            assert error is False
            assert deleted["data"]["deleted"] is True
            error, missing = await call_tool(session, "projects_show", {"project_id": project_id})
            assert error is True
            assert missing["error"]["code"] == "not_found"

        async with opened_session(app) as db:
            entries = (
                (
                    await db.execute(
                        select(AuditLog).where(
                            AuditLog.workspace_id == UUID(str(account.workspace_id)),
                            AuditLog.action == "project.created",
                            AuditLog.actor == "agent",
                        )
                    )
                )
                .scalars()
                .all()
            )
        assert entries


async def test_pipeline_mcp_scopes_hide_tools(tmp_path: Path) -> None:
    text = json.dumps(openspec_payload(), ensure_ascii=False)
    async with pipeline_app(tmp_path, llm_handler(text)) as (app, _):
        account = await new_account(app)
        created = await create_api_key(account, scopes=["projects.view"])
        key = str(created["key"])
        async with mcp_session(app, key) as session:
            listed: Any = await session.list_tools()
            names = {tool.name for tool in listed.tools}
            assert names == {
                "capabilities",
                "projects_list",
                "projects_show",
                "projects_references_list",
                "generation_status",
                "generations_list",
                "specs_show",
                "export_download_info",
            }
            error, body = await call_tool(session, "projects_create", {"name": "x"})
            assert error is True
            assert body["error"]["code"] == "forbidden"
            assert body["error"]["details"]["required_scope"] == "projects.manage"
