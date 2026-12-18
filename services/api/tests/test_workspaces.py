import hashlib
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from app.core.db import utc_now
from app.modules.audit.models import AuditLog
from app.modules.workspaces.models import Invitation
from fastapi import FastAPI
from sqlalchemy import select
from support import (
    AccountFactory,
    add_member,
    create_account,
    create_workspace,
    error_code,
    invite_member,
    opened_session,
)


async def test_create_switch_and_update_workspace(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory(workspace_name="Первое", workspace_slug="first-ws")
    assert account.workspace_id
    assert account.workspace_slug == "first-ws"

    current = await account.client.get("/api/v1/workspaces/current", headers=account.headers())
    assert current.status_code == 200
    assert current.json()["data"]["name"] == "Первое"
    assert current.json()["data"]["role"] == "admin"

    listed = await account.client.get(
        "/api/v1/workspaces", headers=account.headers(workspace=False)
    )
    assert listed.status_code == 200
    items = listed.json()["data"]["data"]
    assert [item["id"] for item in items] == [account.workspace_id]
    assert items[0]["role"] == "admin"

    second_id = await create_workspace(account, "Второе")
    switched = await account.client.get(
        "/api/v1/workspaces/current", headers=account.workspace_headers(second_id)
    )
    assert switched.status_code == 200
    assert switched.json()["data"]["id"] == second_id
    assert switched.json()["data"]["name"] == "Второе"

    renamed = await account.client.patch(
        "/api/v1/workspaces/current",
        json={"name": "Второе обновлённое"},
        headers=account.workspace_headers(second_id),
    )
    assert renamed.status_code == 200
    assert renamed.json()["data"]["name"] == "Второе обновлённое"
    assert renamed.json()["data"]["role"] == "admin"

    async with opened_session(app) as session:
        entries = (
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.workspace_id == UUID(second_id),
                        AuditLog.action == "workspace.updated",
                    )
                )
            )
            .scalars()
            .all()
        )
    assert len(entries) == 1
    assert entries[0].actor == "admin"
    assert entries[0].user_id is not None
    assert entries[0].entity == "workspace"


async def test_workspace_creation_validates_slug_and_uniqueness(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory(workspace_slug="taken-slug")
    duplicate = await account.client.post(
        "/api/v1/workspaces",
        json={"name": "Дубль", "slug": "taken-slug"},
        headers=account.headers(workspace=False),
    )
    assert duplicate.status_code == 409
    assert error_code(duplicate) == "conflict"
    invalid = await account.client.post(
        "/api/v1/workspaces",
        json={"name": "Плохой", "slug": "Bad Slug!"},
        headers=account.headers(workspace=False),
    )
    assert invalid.status_code == 422
    assert error_code(invalid) == "validation_failed"
    empty_name = await account.client.post(
        "/api/v1/workspaces",
        json={"name": "   "},
        headers=account.headers(workspace=False),
    )
    assert empty_name.status_code == 422
    assert error_code(empty_name) == "validation_failed"


async def test_workspace_header_required_and_validated(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    missing = await account.client.get(
        "/api/v1/workspaces/current", headers=account.headers(workspace=False)
    )
    assert missing.status_code == 400
    assert error_code(missing) == "workspace_required"

    malformed = await account.client.get(
        "/api/v1/workspaces/current",
        headers=account.headers(workspace=False, extra={"X-Workspace-Id": "not-a-uuid"}),
    )
    assert malformed.status_code == 422
    assert error_code(malformed) == "validation_failed"

    unknown = await account.client.get(
        "/api/v1/workspaces/current",
        headers=account.workspace_headers(str(uuid4())),
    )
    assert unknown.status_code == 404
    assert error_code(unknown) == "not_found"


async def test_workspaces_list_pagination(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    for index in range(3):
        await create_workspace(account, f"Workspace {index}")
    collected: list[str] = []
    cursor: str | None = None
    pages = 0
    while True:
        params: dict[str, str | int] = {"limit": 2}
        if cursor:
            params["cursor"] = cursor
        response = await account.client.get(
            "/api/v1/workspaces",
            params=params,
            headers=account.headers(workspace=False),
        )
        assert response.status_code == 200
        body = response.json()["data"]
        collected.extend(item["id"] for item in body["data"])
        cursor = body["next_cursor"]
        pages += 1
        if cursor is None:
            break
        assert pages < 10
    assert len(collected) == 4
    assert len(set(collected)) == 4
    assert pages == 2

    invalid_cursor = await account.client.get(
        "/api/v1/workspaces",
        params={"cursor": "' OR 1=1 --"},
        headers=account.headers(workspace=False),
    )
    assert invalid_cursor.status_code == 422
    assert error_code(invalid_cursor) == "validation_failed"


async def test_workspace_isolation_between_users(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    alice = await account_factory(workspace_name="Alice WS")
    bob = await account_factory(workspace_name="Bob WS")
    alice_id = str(alice.workspace_id)
    bob_id = str(bob.workspace_id)
    assert alice_id != bob_id

    probes: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", "/api/v1/workspaces/current", None),
        ("PATCH", "/api/v1/workspaces/current", {"name": "Захват"}),
        ("GET", "/api/v1/workspaces/current/members", None),
        (
            "POST",
            "/api/v1/workspaces/current/invitations",
            {"email": "x@example.com", "role": "viewer"},
        ),
        ("GET", "/api/v1/workspaces/current/invitations", None),
        ("GET", "/api/v1/workspaces/current/branding", None),
        ("PATCH", "/api/v1/workspaces/current/branding", {"display_name": "Захват"}),
        ("GET", "/api/v1/workspaces/current/branding/logo", None),
        ("GET", "/api/v1/workspaces/current/white-label", None),
        ("GET", "/api/v1/api-keys", None),
        ("POST", "/api/v1/api-keys", {"name": "key", "scopes": ["workspaces.view"]}),
    ]
    for method, path, payload in probes:
        response = await alice.client.request(
            method, path, json=payload, headers=alice.workspace_headers(bob_id)
        )
        assert response.status_code == 404, (method, path, response.text)
        assert error_code(response) == "not_found"

    cross_role = await alice.client.patch(
        f"/api/v1/workspaces/current/members/{bob.user_id}",
        json={"role": "viewer"},
        headers=alice.headers(),
    )
    assert cross_role.status_code == 404
    cross_remove = await alice.client.delete(
        f"/api/v1/workspaces/current/members/{bob.user_id}",
        headers=alice.headers(),
    )
    assert cross_remove.status_code == 404

    bob_list = await bob.client.get("/api/v1/workspaces", headers=bob.headers(workspace=False))
    assert [item["id"] for item in bob_list.json()["data"]["data"]] == [bob_id]
    bob_current = await bob.client.get("/api/v1/workspaces/current", headers=bob.headers())
    assert bob_current.status_code == 200
    assert bob_current.json()["data"]["name"] == "Bob WS"


async def test_viewer_cannot_write_and_editor_cannot_admin(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    viewer = await add_member(app, owner, role="viewer")
    editor = await add_member(app, owner, role="editor")
    viewer_headers = viewer.headers()

    assert (
        await viewer.client.get("/api/v1/workspaces/current", headers=viewer_headers)
    ).status_code == 200
    assert (
        await viewer.client.get("/api/v1/workspaces/current/members", headers=viewer_headers)
    ).status_code == 200
    assert (
        await viewer.client.get("/api/v1/workspaces/current/branding", headers=viewer_headers)
    ).status_code == 200
    viewer_current = await viewer.client.get("/api/v1/workspaces/current", headers=viewer_headers)
    assert viewer_current.json()["data"]["role"] == "viewer"

    denied_for_viewer: list[tuple[str, str, dict[str, Any] | None]] = [
        ("PATCH", "/api/v1/workspaces/current", {"name": "Нельзя"}),
        (
            "POST",
            "/api/v1/workspaces/current/invitations",
            {"email": "v@example.com", "role": "viewer"},
        ),
        ("GET", "/api/v1/workspaces/current/invitations", None),
        ("PATCH", f"/api/v1/workspaces/current/members/{owner.user_id}", {"role": "viewer"}),
        ("DELETE", f"/api/v1/workspaces/current/members/{owner.user_id}", None),
        ("PATCH", "/api/v1/workspaces/current/branding", {"display_name": "Нельзя"}),
        ("POST", "/api/v1/api-keys", {"name": "key", "scopes": ["workspaces.view"]}),
        ("GET", "/api/v1/api-keys", None),
    ]
    for method, path, payload in denied_for_viewer:
        response = await viewer.client.request(method, path, json=payload, headers=viewer_headers)
        assert response.status_code == 403, (method, path, response.text)
        assert error_code(response) == "forbidden"

    editor_headers = editor.headers()
    editor_current = await editor.client.get("/api/v1/workspaces/current", headers=editor_headers)
    assert editor_current.json()["data"]["role"] == "editor"
    denied_for_editor: list[tuple[str, str, dict[str, Any] | None]] = [
        ("PATCH", "/api/v1/workspaces/current", {"name": "Нельзя"}),
        (
            "POST",
            "/api/v1/workspaces/current/invitations",
            {"email": "e@example.com", "role": "viewer"},
        ),
        ("PATCH", "/api/v1/workspaces/current/branding", {"display_name": "Нельзя"}),
        ("POST", "/api/v1/api-keys", {"name": "key", "scopes": ["workspaces.view"]}),
    ]
    for method, path, payload in denied_for_editor:
        response = await editor.client.request(method, path, json=payload, headers=editor_headers)
        assert response.status_code == 403, (method, path, response.text)
        assert error_code(response) == "forbidden"

    owner_update = await owner.client.patch(
        "/api/v1/workspaces/current",
        json={"name": "Меняет админ"},
        headers=owner.headers(),
    )
    assert owner_update.status_code == 200


async def test_invitation_flow_stores_hash_and_grants_role(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    email = f"invited-{uuid4().hex[:8]}@example.com"
    invitation = await invite_member(owner, email.upper(), "editor")
    token = str(invitation["token"])
    assert invitation["email"] == email
    assert invitation["role"] == "editor"
    assert invitation["expired"] is False
    assert token in invitation["accept_url"]
    assert "http://frontend.test" in invitation["accept_url"]

    async with opened_session(app) as session:
        stored = (
            await session.execute(select(Invitation).where(Invitation.email == email))
        ).scalar_one()
    assert stored.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert stored.token_hash != token
    assert token not in stored.token_hash

    pending = await owner.client.get(
        "/api/v1/workspaces/current/invitations", headers=owner.headers()
    )
    assert pending.status_code == 200
    pending_items = pending.json()["data"]["data"]
    assert len(pending_items) == 1
    assert pending_items[0]["id"] == invitation["id"]
    assert "token" not in pending_items[0]

    invited = await create_account(app, email=email, create_workspace=False)
    before_accept = await invited.client.get(
        "/api/v1/workspaces/current",
        headers=invited.workspace_headers(owner.workspace_id or ""),
    )
    assert before_accept.status_code == 404

    accepted = await invited.client.post(
        "/api/v1/invitations/accept",
        json={"token": token},
        headers=invited.headers(workspace=False),
    )
    assert accepted.status_code == 200
    accept_data = accepted.json()["data"]
    assert accept_data["workspace"]["id"] == owner.workspace_id
    assert accept_data["role"] == "editor"

    invited.workspace_id = owner.workspace_id
    after_accept = await invited.client.get("/api/v1/workspaces/current", headers=invited.headers())
    assert after_accept.status_code == 200
    assert after_accept.json()["data"]["role"] == "editor"

    members = await owner.client.get("/api/v1/workspaces/current/members", headers=owner.headers())
    roles = {item["email"]: item["role"] for item in members.json()["data"]["data"]}
    assert roles[email] == "editor"
    assert roles[owner.email] == "admin"

    repeated = await invited.client.post(
        "/api/v1/invitations/accept",
        json={"token": token},
        headers=invited.headers(workspace=False),
    )
    assert repeated.status_code == 400
    assert error_code(repeated) == "invitation_invalid"

    already_member = await owner.client.post(
        "/api/v1/workspaces/current/invitations",
        json={"email": email, "role": "viewer"},
        headers=owner.headers(),
    )
    assert already_member.status_code == 409
    assert error_code(already_member) == "already_member"


async def test_invitation_for_another_email_is_forbidden(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    invitation = await invite_member(owner, f"target-{uuid4().hex[:8]}@example.com", "viewer")
    stranger = await create_account(app, create_workspace=False)
    response = await stranger.client.post(
        "/api/v1/invitations/accept",
        json={"token": invitation["token"]},
        headers=stranger.headers(workspace=False),
    )
    assert response.status_code == 403
    assert error_code(response) == "forbidden"


async def test_expired_invitation_is_rejected(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    email = f"late-{uuid4().hex[:8]}@example.com"
    invitation = await invite_member(owner, email, "viewer")
    async with opened_session(app) as session:
        stored = (
            await session.execute(select(Invitation).where(Invitation.email == email))
        ).scalar_one()
        stored.expires_at = utc_now() - timedelta(hours=1)
        await session.commit()
    late = await create_account(app, email=email, create_workspace=False)
    response = await late.client.post(
        "/api/v1/invitations/accept",
        json={"token": invitation["token"]},
        headers=late.headers(workspace=False),
    )
    assert response.status_code == 410
    assert error_code(response) == "invitation_expired"


async def test_reinvite_revokes_previous_token(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    email = f"again-{uuid4().hex[:8]}@example.com"
    first = await invite_member(owner, email, "viewer")
    second = await invite_member(owner, email, "editor")
    invited = await create_account(app, email=email, create_workspace=False)
    old_attempt = await invited.client.post(
        "/api/v1/invitations/accept",
        json={"token": first["token"]},
        headers=invited.headers(workspace=False),
    )
    assert old_attempt.status_code == 400
    assert error_code(old_attempt) == "invitation_invalid"
    accepted = await invited.client.post(
        "/api/v1/invitations/accept",
        json={"token": second["token"]},
        headers=invited.headers(workspace=False),
    )
    assert accepted.status_code == 200
    assert accepted.json()["data"]["role"] == "editor"
    async with opened_session(app) as session:
        rows = (
            (await session.execute(select(Invitation).where(Invitation.email == email)))
            .scalars()
            .all()
        )
    assert len(rows) == 2
    revoked = [row for row in rows if row.revoked_at is not None]
    assert len(revoked) == 1


async def test_last_admin_is_protected(app: FastAPI, account_factory: AccountFactory) -> None:
    owner = await account_factory()
    admin = await add_member(app, owner, role="admin")

    demote_last = await owner.client.patch(
        f"/api/v1/workspaces/current/members/{owner.user_id}",
        json={"role": "viewer"},
        headers=owner.headers(),
    )
    assert demote_last.status_code == 200
    assert demote_last.json()["data"]["role"] == "viewer"

    admin_headers = admin.headers()
    self_demote = await admin.client.patch(
        f"/api/v1/workspaces/current/members/{admin.user_id}",
        json={"role": "viewer"},
        headers=admin_headers,
    )
    assert self_demote.status_code == 409
    assert error_code(self_demote) == "last_admin"
    self_remove = await admin.client.delete(
        f"/api/v1/workspaces/current/members/{admin.user_id}",
        headers=admin_headers,
    )
    assert self_remove.status_code == 409
    assert error_code(self_remove) == "last_admin"

    promote = await admin.client.patch(
        f"/api/v1/workspaces/current/members/{owner.user_id}",
        json={"role": "admin"},
        headers=admin_headers,
    )
    assert promote.status_code == 200
    owner_headers = owner.headers()
    owner_demote_owner = await owner.client.patch(
        f"/api/v1/workspaces/current/members/{owner.user_id}",
        json={"role": "editor"},
        headers=owner_headers,
    )
    assert owner_demote_owner.status_code == 200
    owner_remove_self = await owner.client.delete(
        f"/api/v1/workspaces/current/members/{owner.user_id}",
        headers=owner_headers,
    )
    assert owner_remove_self.status_code == 403
    assert error_code(owner_remove_self) == "forbidden"


async def test_member_role_change_and_removal(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    owner = await account_factory()
    member = await add_member(app, owner, role="viewer")
    promote = await owner.client.patch(
        f"/api/v1/workspaces/current/members/{member.user_id}",
        json={"role": "editor"},
        headers=owner.headers(),
    )
    assert promote.status_code == 200
    assert promote.json()["data"]["role"] == "editor"
    assert promote.json()["data"]["email"] == member.email

    member_status = await member.client.get("/api/v1/workspaces/current", headers=member.headers())
    assert member_status.json()["data"]["role"] == "editor"

    removed = await owner.client.delete(
        f"/api/v1/workspaces/current/members/{member.user_id}",
        headers=owner.headers(),
    )
    assert removed.status_code == 204
    after = await member.client.get("/api/v1/workspaces/current", headers=member.headers())
    assert after.status_code == 404

    async with opened_session(app) as session:
        entries = (
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.workspace_id == UUID(owner.workspace_id or ""),
                        AuditLog.action.in_(["membership.role_changed", "membership.removed"]),
                    )
                )
            )
            .scalars()
            .all()
        )
    actions = [entry.action for entry in entries]
    assert "membership.role_changed" in actions
    assert "membership.removed" in actions
    assert all(entry.actor == "admin" for entry in entries)
    assert all(entry.user_id == UUID(owner.user_id) for entry in entries)


async def test_member_role_change_unknown_member_returns_404(
    account_factory: AccountFactory,
) -> None:
    owner = await account_factory()
    response = await owner.client.patch(
        f"/api/v1/workspaces/current/members/{uuid4()}",
        json={"role": "viewer"},
        headers=owner.headers(),
    )
    assert response.status_code == 404
    assert error_code(response) == "not_found"
