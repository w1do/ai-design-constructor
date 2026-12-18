import contextlib
import copy
import json
import shutil
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest
from app.modules.audit.models import AuditLog
from app.modules.presets import service as preset_service
from app.modules.presets.service import PresetService
from fastapi import FastAPI
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pipeline_support import (
    create_project,
    new_account,
    pipeline_app,
    unused_llm_handler,
)
from sqlalchemy import select
from support import (
    add_member,
    create_api_key,
    error_code,
    opened_session,
)
from uiforge_design_system import PresetCatalog
from uiforge_design_system.presets import DEFAULT_PRESETS_DIR


def preset_content(name: str = "SaaS Light") -> dict[str, Any]:
    catalog = PresetCatalog.load_default()
    spec = catalog.find_by_name(name)
    assert spec is not None
    return spec.model_dump(mode="json")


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


async def test_custom_preset_revisions_rollback_and_project_isolation(tmp_path: Path) -> None:
    async with pipeline_app(tmp_path, unused_llm_handler) as (app, _):
        account = await new_account(app)
        headers = account.headers()
        content_a = preset_content()
        created = await account.client.post(
            "/api/v1/presets",
            json={
                "name": "Мой SaaS",
                "description": "Первая версия",
                "tags": ["saas", "custom"],
                "content": content_a,
            },
            headers=headers,
        )
        assert created.status_code == 201, created.text
        preset = created.json()["data"]
        preset_id = str(preset["id"])

        revisions = await account.client.get(
            f"/api/v1/presets/{preset_id}/revisions", headers=headers
        )
        assert revisions.status_code == 200, revisions.text
        body = revisions.json()["data"]
        assert [item["revision"] for item in body["data"]] == [1]
        assert body["data"][0]["is_active"] is True
        assert body["data"][0]["reason"] == "Создание пресета"
        assert body["data"][0]["content"]["meta"]["name"] == "Мой SaaS"
        assert body["next_cursor"] is None

        project = await create_project(account)
        project_id = project["id"]
        applied = await account.client.post(
            f"/api/v1/projects/{project_id}/preset",
            json={"preset_id": preset_id},
            headers=headers,
        )
        assert applied.status_code == 200, applied.text
        project_spec_before = applied.json()["data"]["content"]

        content_b = copy.deepcopy(content_a)
        content_b["meta"]["description"] = "Вторая версия"
        workspace_id = UUID(account.workspace_id or "")
        async with opened_session(app) as session:
            service = PresetService(session, app.state.container, workspace_id)
            saved = await service.save_revision(
                preset_key=preset_id,
                content=content_b,
                reason="Обновление пресета",
            )
            assert saved.revision == 2
            await session.commit()

        page = await account.client.get(
            f"/api/v1/presets/{preset_id}/revisions",
            params={"limit": 1},
            headers=headers,
        )
        assert page.status_code == 200
        page_body = page.json()["data"]
        assert [item["revision"] for item in page_body["data"]] == [2]
        assert page_body["next_cursor"]
        next_page = await account.client.get(
            f"/api/v1/presets/{preset_id}/revisions",
            params={"limit": 1, "cursor": page_body["next_cursor"]},
            headers=headers,
        )
        assert [item["revision"] for item in next_page.json()["data"]["data"]] == [1]
        bad_cursor = await account.client.get(
            f"/api/v1/presets/{preset_id}/revisions",
            params={"cursor": "broken"},
            headers=headers,
        )
        assert bad_cursor.status_code == 422
        assert error_code(bad_cursor) == "validation_failed"

        rolled_back = await account.client.post(
            f"/api/v1/presets/{preset_id}/rollback",
            json={"revision": 2},
            headers=headers,
        )
        assert rolled_back.status_code == 200, rolled_back.text
        assert rolled_back.json()["data"]["content"]["meta"]["description"] == "Вторая версия"

        all_revisions = await account.client.get(
            f"/api/v1/presets/{preset_id}/revisions", headers=headers
        )
        items = all_revisions.json()["data"]["data"]
        assert [item["revision"] for item in items] == [3, 2, 1]
        assert items[0]["is_active"] is True
        assert items[0]["reason"] == "Откат к ревизии 2"
        assert all(item["is_active"] is False for item in items[1:])

        project_spec_after = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=headers
        )
        assert project_spec_after.status_code == 200
        assert project_spec_after.json()["data"]["content"] == project_spec_before

        missing_revision = await account.client.post(
            f"/api/v1/presets/{preset_id}/rollback",
            json={"revision": 99},
            headers=headers,
        )
        assert missing_revision.status_code == 404
        assert error_code(missing_revision) == "not_found"

        unknown_preset = await account.client.get(
            "/api/v1/presets/00000000-0000-0000-0000-000000000000/revisions",
            headers=headers,
        )
        assert unknown_preset.status_code == 404
        malformed_key = await account.client.get(
            "/api/v1/presets/not-a-preset/revisions", headers=headers
        )
        assert malformed_key.status_code == 422

        viewer = await add_member(app, account, role="viewer")
        viewer_get = await viewer.client.get(
            f"/api/v1/presets/{preset_id}/revisions", headers=viewer.headers()
        )
        assert viewer_get.status_code == 200
        viewer_rollback = await viewer.client.post(
            f"/api/v1/presets/{preset_id}/rollback",
            json={"revision": 1},
            headers=viewer.headers(),
        )
        assert viewer_rollback.status_code == 403

        stranger = await new_account(app)
        foreign_get = await stranger.client.get(
            f"/api/v1/presets/{preset_id}/revisions", headers=stranger.headers()
        )
        assert foreign_get.status_code == 404
        foreign_rollback = await stranger.client.post(
            f"/api/v1/presets/{preset_id}/rollback",
            json={"revision": 1},
            headers=stranger.headers(),
        )
        assert foreign_rollback.status_code == 404

        async with opened_session(app) as session:
            entries = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.workspace_id == workspace_id,
                            AuditLog.action == "preset.rolled_back",
                        )
                    )
                )
                .scalars()
                .all()
            )
        assert entries
        assert entries[0].actor == "admin"
        details = entries[0].details or {}
        assert details["revision"] == 2
        assert details["new_revision"] == 3


async def test_builtin_preset_revisions_rollback_keeps_project_spec(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copied_root = tmp_path / "presets"
    shutil.copytree(DEFAULT_PRESETS_DIR, copied_root)
    monkeypatch.setattr(preset_service, "builtin_presets_root", lambda: copied_root)
    preset_service.default_catalog.cache_clear()
    try:
        async with pipeline_app(tmp_path, unused_llm_handler) as (app, _):
            account = await new_account(app)
            headers = account.headers()
            project = await create_project(account)
            project_id = project["id"]
            applied = await account.client.post(
                f"/api/v1/projects/{project_id}/preset",
                json={"preset_id": "builtin:saas-modern"},
                headers=headers,
            )
            assert applied.status_code == 200, applied.text
            project_spec_before = applied.json()["data"]["content"]
            assert project_spec_before["components"][0]["visual"] is not None

            revisions = await account.client.get(
                "/api/v1/presets/builtin:saas-modern/revisions", headers=headers
            )
            assert revisions.status_code == 200, revisions.text
            items = revisions.json()["data"]["data"]
            assert len(items) >= 2
            assert [item["revision"] for item in items] == sorted(
                (item["revision"] for item in items), reverse=True
            )
            assert items[0]["is_active"] is True
            legacy = next(item for item in items if item["revision"] == 1)
            assert legacy["content"]["components"][0].get("visual") is None

            rolled_back = await account.client.post(
                "/api/v1/presets/builtin:saas-modern/rollback",
                json={"revision": 1},
                headers=headers,
            )
            assert rolled_back.status_code == 200, rolled_back.text
            restored = rolled_back.json()["data"]
            assert restored["content"]["components"][0].get("visual") is None
            assert "active" not in restored["content"]["components"][0]["states"]

            shown = await account.client.get("/api/v1/presets/builtin:saas-modern", headers=headers)
            assert shown.status_code == 200
            assert shown.json()["data"]["content"]["components"][0].get("visual") is None

            after = await account.client.get(
                "/api/v1/presets/builtin:saas-modern/revisions", headers=headers
            )
            after_items = after.json()["data"]["data"]
            assert [item["revision"] for item in after_items] == [
                items[0]["revision"] + 1,
                *(item["revision"] for item in items),
            ]
            assert after_items[0]["is_active"] is True
            assert after_items[0]["content"]["components"][0].get("visual") is None

            project_spec_after = await account.client.get(
                f"/api/v1/projects/{project_id}/spec", headers=headers
            )
            assert project_spec_after.status_code == 200
            assert project_spec_after.json()["data"]["content"] == project_spec_before

            missing = await account.client.post(
                "/api/v1/presets/builtin:saas-modern/rollback",
                json={"revision": 99},
                headers=headers,
            )
            assert missing.status_code == 404
            assert error_code(missing) == "not_found"
    finally:
        preset_service.default_catalog.cache_clear()
    package_file = DEFAULT_PRESETS_DIR / "saas-modern.json"
    package_payload = json.loads(package_file.read_text(encoding="utf-8"))
    assert package_payload["components"][0]["visual"] is not None


async def test_preset_revision_mcp_tools_and_scopes(tmp_path: Path) -> None:
    async with pipeline_app(tmp_path, unused_llm_handler) as (app, _):
        account = await new_account(app)
        headers = account.headers()
        created = await account.client.post(
            "/api/v1/presets",
            json={
                "name": "MCP пресет",
                "tags": ["mcp"],
                "content": preset_content(),
            },
            headers=headers,
        )
        assert created.status_code == 201, created.text
        preset_id = str(created.json()["data"]["id"])
        content_b = preset_content()
        content_b["meta"]["description"] = "Вторая версия"
        async with opened_session(app) as session:
            service = PresetService(session, app.state.container, UUID(account.workspace_id or ""))
            await service.save_revision(
                preset_key=preset_id,
                content=content_b,
                reason="Обновление",
            )
            await session.commit()

        manage_key = await create_api_key(account, scopes=["presets.view", "presets.manage"])
        async with mcp_session(app, str(manage_key["key"])) as session:
            error, listed = await call_tool(
                session, "presets_revisions_list", {"preset_key": preset_id}
            )
            assert error is False
            assert [item["revision"] for item in listed["data"]] == [2, 1]
            assert listed["next_cursor"] is None
            error, rolled_back = await call_tool(
                session,
                "presets_rollback",
                {"preset_key": preset_id, "revision": 2},
            )
            assert error is False
            assert rolled_back["data"]["content"]["meta"]["description"] == "Вторая версия"

        view_key = await create_api_key(account, scopes=["presets.view"])
        async with mcp_session(app, str(view_key["key"])) as session:
            listed_tools: Any = await session.list_tools()
            names = {tool.name for tool in listed_tools.tools}
            assert "presets_revisions_list" in names
            assert "presets_rollback" not in names
            error, forbidden = await call_tool(
                session,
                "presets_rollback",
                {"preset_key": preset_id, "revision": 1},
            )
            assert error is True
            assert forbidden["error"]["code"] == "forbidden"
