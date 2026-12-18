import base64
import contextlib
import hashlib
import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID, uuid4

import httpx
from app.modules.audit.models import AuditLog
from app.modules.identity.models import ApiKey
from app.modules.workspaces.models import Invitation, Membership
from fastapi import FastAPI
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import func, select
from support import (
    Account,
    AccountFactory,
    add_member,
    create_account,
    create_api_key,
    error_code,
    make_client,
    opened_session,
)

ALL_SCOPES = [
    "workspaces.view",
    "workspaces.manage",
    "members.manage",
    "branding.manage",
    "projects.view",
    "projects.manage",
    "presets.view",
    "presets.manage",
    "generation.run",
    "specs.manage",
    "exports.build",
    "llm.check",
    "billing.view",
    "billing.manage",
]
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


@contextlib.asynccontextmanager
async def mcp_session(app: FastAPI, api_key: str) -> AsyncIterator[ClientSession]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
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
    text = str(result.content[0].text)
    body: dict[str, Any] = json.loads(text)
    return bool(result.isError), body


async def tool_names(session: ClientSession) -> set[str]:
    listed: Any = await session.list_tools()
    return {str(tool.name) for tool in listed.tools}


async def prepare(app: FastAPI, scopes: list[str]) -> tuple[Account, str]:
    account = await create_account(app)
    created = await create_api_key(account, scopes=scopes)
    return account, str(created["key"])


async def agent_audit(app: FastAPI, action: str) -> list[AuditLog]:
    async with opened_session(app) as session:
        entries = (
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.action == action,
                        AuditLog.actor == "agent",
                    )
                )
            )
            .scalars()
            .all()
        )
    return list(entries)


async def test_capabilities_lists_available_and_hidden_tools(
    app: FastAPI,
) -> None:
    account, key = await prepare(app, ["workspaces.view"])
    async with mcp_session(app, key) as session:
        assert await tool_names(session) == {
            "capabilities",
            "workspaces_list",
            "workspaces_show",
            "members_list",
            "branding_show",
        }
        is_error, body = await call_tool(session, "capabilities")
    assert is_error is False
    data = body["data"]
    assert data["key"]["workspace_id"] == account.workspace_id
    assert data["key"]["scopes"] == ["workspaces.view"]
    available = {item["name"]: item for item in data["tools"]["available"]}
    hidden = {item["name"]: item for item in data["tools"]["hidden"]}
    assert set(available) == {
        "capabilities",
        "workspaces_list",
        "workspaces_show",
        "members_list",
        "branding_show",
    }
    assert available["capabilities"]["required_scope"] is None
    assert set(hidden) == {
        "workspaces_create",
        "workspaces_update",
        "members_invite",
        "members_change_role",
        "members_remove",
        "branding_update",
        "api_keys_list",
    }
    assert hidden["workspaces_create"]["required_scope"] == "workspaces.manage"
    assert hidden["workspaces_create"]["reason"] == "у ключа нет scope workspaces.manage"
    assert hidden["members_invite"]["required_scope"] == "members.manage"
    assert hidden["branding_update"]["required_scope"] == "branding.manage"
    assert hidden["api_keys_list"]["required_scope"] == "workspaces.manage"
    assert {item["value"] for item in data["scopes"]} == set(ALL_SCOPES)


async def test_full_scope_exposes_all_tools_with_input_descriptions(
    app: FastAPI,
) -> None:
    _, key = await prepare(app, ALL_SCOPES)
    async with mcp_session(app, key) as session:
        names = await tool_names(session)
        listed: Any = await session.list_tools()
        tools = {tool.name: tool for tool in listed.tools}
        is_error, body = await call_tool(session, "capabilities")
    assert names == {
        "capabilities",
        "workspaces_list",
        "workspaces_show",
        "workspaces_create",
        "workspaces_update",
        "members_list",
        "members_invite",
        "members_change_role",
        "members_remove",
        "branding_show",
        "branding_update",
        "api_keys_list",
    }
    assert is_error is False
    assert body["data"]["tools"]["hidden"] == []
    create_schema = tools["workspaces_create"].inputSchema
    properties = create_schema["properties"]
    assert "idempotency_key" in properties
    assert "Ключ идемпотентности" in properties["idempotency_key"]["description"]
    assert "name" in properties
    assert (
        "workspaces_create" in tools["workspaces_create"].description
        or "workspace" in tools["workspaces_create"].description.lower()
    )


async def test_manage_scope_does_not_imply_view_scope(app: FastAPI) -> None:
    _, key = await prepare(app, ["workspaces.manage"])
    async with mcp_session(app, key) as session:
        names = await tool_names(session)
    assert names == {
        "capabilities",
        "workspaces_create",
        "workspaces_update",
        "api_keys_list",
    }


async def test_mcp_requires_valid_api_key(app: FastAPI) -> None:
    async with make_client(app) as client:
        missing = await client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        )
        invalid = await client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            headers={"Authorization": "Bearer uifk_invalid"},
        )
    assert missing.status_code == 401
    assert error_code(missing) == "unauthorized"
    assert missing.headers["WWW-Authenticate"] == "Bearer"
    assert invalid.status_code == 401
    assert error_code(invalid) == "unauthorized"
    assert "traceback" not in invalid.text.lower()

    account, key = await prepare(app, ["workspaces.view"])
    created = await create_api_key(account, scopes=["workspaces.view"])
    revoked = await account.client.delete(
        f"/api/v1/api-keys/{created['id']}", headers=account.headers()
    )
    assert revoked.status_code == 200
    async with make_client(app) as client:
        rejected = await client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            headers={"Authorization": f"Bearer {created['key']}"},
        )
    assert rejected.status_code == 401
    assert error_code(rejected) == "unauthorized"

    async with mcp_session(app, key) as session:
        await call_tool(session, "capabilities")
    async with opened_session(app) as db:
        touched = (await db.execute(select(ApiKey).where(ApiKey.prefix == key[:12]))).scalar_one()
    assert touched.last_used_at is not None


async def test_workspaces_list_and_show(app: FastAPI) -> None:
    account, key = await prepare(app, ["workspaces.view"])
    async with mcp_session(app, key) as session:
        list_error, listed = await call_tool(session, "workspaces_list", {"limit": 10})
        show_error, shown = await call_tool(session, "workspaces_show", {})
    assert list_error is False
    assert listed["next_cursor"] is None
    assert [item["id"] for item in listed["data"]] == [account.workspace_id]
    assert listed["data"][0]["name"] == "Тестовый workspace"
    assert show_error is False
    assert shown["data"]["id"] == account.workspace_id
    assert shown["data"]["slug"] == account.workspace_slug


async def test_workspaces_create_is_idempotent_and_audited(app: FastAPI) -> None:
    account, key = await prepare(app, ["workspaces.manage"])
    arguments = {"name": "Агентский workspace", "idempotency_key": "agent-create-0001"}
    async with mcp_session(app, key) as session:
        first_error, first = await call_tool(session, "workspaces_create", arguments)
        second_error, second = await call_tool(session, "workspaces_create", arguments)
        conflict_error, conflict = await call_tool(
            session,
            "workspaces_create",
            {"name": "Другой", "idempotency_key": "agent-create-0001"},
        )
    assert first_error is False
    assert second_error is False
    assert first["data"]["id"] == second["data"]["id"]
    assert first["data"]["role"] == "admin"
    new_workspace_id = UUID(first["data"]["id"])
    assert conflict_error is True
    assert conflict["error"]["code"] == "idempotency_conflict"

    async with opened_session(app) as db:
        memberships = (
            (
                await db.execute(
                    select(Membership).where(Membership.workspace_id == new_workspace_id)
                )
            )
            .scalars()
            .all()
        )
        agents = (
            await db.execute(
                select(func.count())
                .select_from(AuditLog)
                .where(
                    AuditLog.action == "workspace.created",
                    AuditLog.actor == "agent",
                    AuditLog.workspace_id == new_workspace_id,
                )
            )
        ).scalar_one()
    assert len(memberships) == 1
    assert str(memberships[0].user_id) == account.user_id
    assert memberships[0].role == "admin"
    assert int(agents) == 1


async def test_workspaces_update_renames_current_workspace(app: FastAPI) -> None:
    account, key = await prepare(app, ["workspaces.manage"])
    async with mcp_session(app, key) as session:
        is_error, body = await call_tool(session, "workspaces_update", {"name": "Переименованный"})
    assert is_error is False
    assert body["data"]["name"] == "Переименованный"
    current = await account.client.get("/api/v1/workspaces/current", headers=account.headers())
    assert current.json()["data"]["name"] == "Переименованный"
    entries = await agent_audit(app, "workspace.updated")
    assert len(entries) == 1
    assert entries[0].user_id == UUID(account.user_id)


async def test_members_list_with_pagination(app: FastAPI, account_factory: AccountFactory) -> None:
    account = await account_factory()
    editor = await add_member(app, account, role="editor")
    viewer = await add_member(app, account, role="viewer")
    created = await create_api_key(account, scopes=["workspaces.view"])
    async with mcp_session(app, str(created["key"])) as session:
        all_error, all_body = await call_tool(session, "members_list", {"limit": 10})
        page_error, page = await call_tool(session, "members_list", {"limit": 1})
        cursor = page["next_cursor"]
        more_error, more = await call_tool(session, "members_list", {"limit": 1, "cursor": cursor})
    assert all_error is False
    assert page_error is False
    assert more_error is False
    emails = {item["email"] for item in all_body["data"]}
    assert emails == {account.email, editor.email, viewer.email}
    assert len(page["data"]) == 1
    assert cursor
    assert len(more["data"]) == 1
    assert more["data"][0]["email"] != page["data"][0]["email"]


async def test_members_invite_is_idempotent_and_token_shown_once(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory()
    created = await create_api_key(account, scopes=["members.manage"])
    key = str(created["key"])
    email = f"agent-invite-{uuid4().hex[:8]}@example.com"
    arguments = {
        "email": email,
        "role": "viewer",
        "idempotency_key": "agent-invite-0001",
    }
    async with mcp_session(app, key) as session:
        first_error, first = await call_tool(session, "members_invite", arguments)
        second_error, second = await call_tool(session, "members_invite", arguments)
        conflict_error, conflict = await call_tool(
            session,
            "members_invite",
            {
                "email": f"other-{uuid4().hex[:8]}@example.com",
                "role": "viewer",
                "idempotency_key": "agent-invite-0001",
            },
        )
    assert first_error is False
    assert second_error is False
    token = first["data"]["token"]
    assert token
    assert first["data"]["accept_url"].endswith(token)
    assert first["data"]["id"] == second["data"]["id"]
    assert second["data"]["token"] is None
    assert second["data"]["accept_url"] is None
    assert conflict_error is True
    assert conflict["error"]["code"] == "idempotency_conflict"

    async with opened_session(app) as db:
        invitations = (
            (await db.execute(select(Invitation).where(Invitation.email == email))).scalars().all()
        )
    assert len(invitations) == 1
    assert invitations[0].token_hash == hashlib.sha256(token.encode()).hexdigest()
    entries = await agent_audit(app, "invitation.created")
    assert len(entries) == 1
    assert entries[0].user_id == UUID(account.user_id)
    assert entries[0].details is not None
    assert token not in str(entries[0].details)

    invited = await create_account(app, email=email, create_workspace=False)
    accepted = await invited.client.post(
        "/api/v1/invitations/accept",
        json={"token": token},
        headers=invited.headers(workspace=False),
    )
    assert accepted.status_code == 200
    assert accepted.json()["data"]["role"] == "viewer"


async def test_members_change_role_requires_confirm_and_protects_last_admin(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    member = await add_member(app, owner, role="viewer")
    created = await create_api_key(owner, scopes=["members.manage"])
    key = str(created["key"])
    async with mcp_session(app, key) as session:
        no_confirm_error, no_confirm = await call_tool(
            session,
            "members_change_role",
            {"user_id": member.user_id, "role": "editor"},
        )
    member_state = await member.client.get("/api/v1/workspaces/current", headers=member.headers())
    assert member_state.json()["data"]["role"] == "viewer"
    assert no_confirm_error is True
    assert no_confirm["error"]["code"] == "confirmation_required"
    async with mcp_session(app, key) as session:
        changed_error, changed = await call_tool(
            session,
            "members_change_role",
            {"user_id": member.user_id, "role": "editor", "confirm": True},
        )
        last_admin_error, last_admin = await call_tool(
            session,
            "members_change_role",
            {"user_id": owner.user_id, "role": "viewer", "confirm": True},
        )
        not_found_error, not_found = await call_tool(
            session,
            "members_change_role",
            {"user_id": str(uuid4()), "role": "viewer", "confirm": True},
        )
    assert changed_error is False
    assert changed["data"]["role"] == "editor"
    assert last_admin_error is True
    assert last_admin["error"]["code"] == "last_admin"
    assert not_found_error is True
    assert not_found["error"]["code"] == "not_found"
    entries = await agent_audit(app, "membership.role_changed")
    assert len(entries) == 1


async def test_members_remove_requires_confirm(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    member = await add_member(app, owner, role="viewer")
    created = await create_api_key(owner, scopes=["members.manage"])
    key = str(created["key"])
    async with mcp_session(app, key) as session:
        no_confirm_error, no_confirm = await call_tool(
            session, "members_remove", {"user_id": member.user_id}
        )
    still_member = await member.client.get("/api/v1/workspaces/current", headers=member.headers())
    assert still_member.status_code == 200
    assert no_confirm_error is True
    assert no_confirm["error"]["code"] == "confirmation_required"
    async with mcp_session(app, key) as session:
        removed_error, removed = await call_tool(
            session,
            "members_remove",
            {"user_id": member.user_id, "confirm": True},
        )
        last_admin_error, last_admin = await call_tool(
            session,
            "members_remove",
            {"user_id": owner.user_id, "confirm": True},
        )
    assert removed_error is False
    assert removed["data"]["removed"] is True
    after_remove = await member.client.get("/api/v1/workspaces/current", headers=member.headers())
    assert after_remove.status_code == 404
    assert last_admin_error is True
    assert last_admin["error"]["code"] == "last_admin"
    entries = await agent_audit(app, "membership.removed")
    assert len(entries) == 1


async def test_branding_show_and_update_with_logo(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    created = await create_api_key(owner, scopes=["workspaces.view", "branding.manage"])
    key = str(created["key"])
    async with mcp_session(app, key) as session:
        show_error, shown = await call_tool(session, "branding_show", {})
        update_error, updated = await call_tool(
            session,
            "branding_update",
            {"display_name": "Агентский бренд", "theme": {"primary": "#123abc"}},
        )
        invalid_theme_error, invalid_theme = await call_tool(
            session,
            "branding_update",
            {"theme": {"primary": "red"}},
        )
        logo_error, logo = await call_tool(
            session,
            "branding_update",
            {"logo_base64": base64.b64encode(PNG_BYTES).decode("ascii")},
        )
        bad_logo_error, bad_logo = await call_tool(
            session,
            "branding_update",
            {"logo_base64": "not-valid-base64!!"},
        )
        svg = (
            b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)">'
            b'<script>alert(2)</script><rect width="4" height="4"/></svg>'
        )
        svg_error, svg_upload = await call_tool(
            session,
            "branding_update",
            {"logo_base64": base64.b64encode(svg).decode("ascii")},
        )
    assert show_error is False
    assert shown["data"]["white_label_available"] is False
    assert shown["data"]["theme"] == {}
    assert update_error is False
    assert updated["data"]["display_name"] == "Агентский бренд"
    assert updated["data"]["theme"] == {"primary": "#123abc"}
    assert updated["data"]["white_label_available"] is False
    assert invalid_theme_error is True
    assert invalid_theme["error"]["code"] == "validation_failed"
    assert "errors" in invalid_theme["error"]["details"]
    assert logo_error is False
    assert logo["data"]["logo_url"] is not None
    assert logo["data"]["logo_content_type"] == "image/png"
    assert logo["data"]["logo_size_bytes"] == len(PNG_BYTES)
    assert bad_logo_error is True
    assert bad_logo["error"]["code"] == "validation_failed"
    assert svg_error is False
    assert svg_upload["data"]["logo_content_type"] == "image/svg+xml"

    fetched = await owner.client.get(
        "/api/v1/workspaces/current/branding/logo", headers=owner.headers()
    )
    assert fetched.status_code == 200
    assert b"script" not in fetched.content.lower()
    assert b"onload" not in fetched.content.lower()
    entries = await agent_audit(app, "branding.updated")
    assert len(entries) == 1
    logo_entries = await agent_audit(app, "branding.logo_updated")
    assert len(logo_entries) == 2
    assert logo_entries[0].user_id == UUID(owner.user_id)


async def test_api_keys_list_via_mcp(app: FastAPI, account_factory: AccountFactory) -> None:
    owner = await account_factory()
    first = await create_api_key(owner, scopes=["workspaces.view"], name="Первый")
    second = await create_api_key(owner, scopes=["workspaces.manage"], name="Второй")
    async with mcp_session(app, str(second["key"])) as session:
        is_error, listed = await call_tool(session, "api_keys_list", {"limit": 10})
        paged_error, paged = await call_tool(session, "api_keys_list", {"limit": 1})
        cursor = paged["next_cursor"]
        next_error, next_page = await call_tool(
            session, "api_keys_list", {"limit": 1, "cursor": cursor}
        )
    assert is_error is False
    prefixes = {item["prefix"] for item in listed["data"]}
    assert prefixes == {first["prefix"], second["prefix"]}
    assert all("key" not in item for item in listed["data"])
    assert paged_error is False
    assert cursor
    assert next_error is False
    assert len(paged["data"]) == 1
    assert len(next_page["data"]) == 1


async def test_hidden_tool_call_returns_forbidden(app: FastAPI) -> None:
    _, key = await prepare(app, ["workspaces.view"])
    async with mcp_session(app, key) as session:
        is_error, body = await call_tool(
            session, "members_remove", {"user_id": str(uuid4()), "confirm": True}
        )
    assert is_error is True
    assert body["error"]["code"] == "forbidden"
    assert body["error"]["details"]["required_scope"] == "members.manage"


async def test_mcp_validation_and_unknown_tool_errors(app: FastAPI) -> None:
    _, key = await prepare(app, ALL_SCOPES)
    async with mcp_session(app, key) as session:
        invalid_error, invalid = await call_tool(
            session, "workspaces_create", {"name": "Без ключа идемпотентности"}
        )
        unknown_error, unknown = await call_tool(session, "no_such_tool", {})
    assert invalid_error is True
    assert invalid["error"]["code"] == "validation_failed"
    fields = [item["field"] for item in invalid["error"]["details"]["errors"]]
    assert any("idempotency_key" in field for field in fields)
    assert unknown_error is True
    assert unknown["error"]["code"] == "not_found"


async def test_invite_validation_error_details(app: FastAPI) -> None:
    owner, key = await prepare(app, ["members.manage"])
    async with mcp_session(app, key) as session:
        is_error, body = await call_tool(
            session,
            "members_invite",
            {"email": "bad-email", "role": "viewer", "idempotency_key": "invite-key-0002"},
        )
    assert is_error is True
    assert body["error"]["code"] == "validation_failed"
    assert body["error"]["trace_id"]
    assert owner.workspace_id
