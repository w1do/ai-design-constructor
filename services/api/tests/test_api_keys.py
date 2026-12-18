import hashlib
from uuid import UUID, uuid4

from app.modules.audit.models import AuditLog
from app.modules.identity.models import ApiKey
from fastapi import FastAPI
from sqlalchemy import select
from support import (
    AccountFactory,
    auth_headers,
    create_api_key,
    create_workspace,
    error_code,
    opened_session,
)


async def test_create_api_key_shows_secret_once_and_stores_hash(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory()
    response = await account.client.post(
        "/api/v1/api-keys",
        json={"name": "CI агент", "scopes": ["workspaces.view", "members.manage"]},
        headers=account.headers(),
    )
    assert response.status_code == 201
    data = response.json()["data"]
    raw_key = data["key"]
    assert raw_key.startswith("uifk_")
    assert data["prefix"] == raw_key[:12]
    assert data["scopes"] == ["workspaces.view", "members.manage"]
    assert data["last_used_at"] is None
    assert data["revoked_at"] is None

    listed = await account.client.get("/api/v1/api-keys", headers=account.headers())
    assert listed.status_code == 200
    items = listed.json()["data"]["data"]
    assert len(items) == 1
    assert "key" not in items[0]
    assert items[0]["prefix"] == data["prefix"]
    assert listed.json()["data"]["next_cursor"] is None

    async with opened_session(app) as session:
        stored = (
            await session.execute(select(ApiKey).where(ApiKey.id == UUID(data["id"])))
        ).scalar_one()
        entries = (
            (await session.execute(select(AuditLog).where(AuditLog.action == "api_key.created")))
            .scalars()
            .all()
        )
    assert stored.key_hash == hashlib.sha256(raw_key.encode()).hexdigest()
    assert stored.key_hash != raw_key
    assert stored.workspace_id == UUID(account.workspace_id or "")
    assert len(entries) == 1
    assert entries[0].actor == "admin"
    assert entries[0].details is not None
    assert raw_key not in str(entries[0].details)
    assert entries[0].details["prefix"] == data["prefix"]


async def test_api_key_validation_and_permissions(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    bad_scope = await account.client.post(
        "/api/v1/api-keys",
        json={"name": "key", "scopes": ["workspaces.delete"]},
        headers=account.headers(),
    )
    assert bad_scope.status_code == 422
    assert error_code(bad_scope) == "validation_failed"
    empty_scopes = await account.client.post(
        "/api/v1/api-keys",
        json={"name": "key", "scopes": []},
        headers=account.headers(),
    )
    assert empty_scopes.status_code == 422
    empty_name = await account.client.post(
        "/api/v1/api-keys",
        json={"name": " ", "scopes": ["workspaces.view"]},
        headers=account.headers(),
    )
    assert empty_name.status_code == 422
    assert error_code(empty_name) == "validation_failed"

    created = await create_api_key(account, scopes=["workspaces.view"])
    as_bearer = await account.client.get("/api/v1/auth/me", headers=auth_headers(created["key"]))
    assert as_bearer.status_code == 401
    assert error_code(as_bearer) == "unauthorized"


async def test_api_key_list_pagination_and_cursor(
    account_factory: AccountFactory,
) -> None:
    account = await account_factory()
    first = await create_api_key(account, scopes=["workspaces.view"], name="Первый")
    second = await create_api_key(account, scopes=["workspaces.view"], name="Второй")
    page = await account.client.get(
        "/api/v1/api-keys", params={"limit": 1}, headers=account.headers()
    )
    assert page.status_code == 200
    assert len(page.json()["data"]["data"]) == 1
    cursor = page.json()["data"]["next_cursor"]
    assert cursor
    next_page = await account.client.get(
        "/api/v1/api-keys",
        params={"limit": 1, "cursor": cursor},
        headers=account.headers(),
    )
    second_id = next_page.json()["data"]["data"][0]["id"]
    assert second_id in {first["id"], second["id"]}
    assert next_page.json()["data"]["next_cursor"] is None
    bad_cursor = await account.client.get(
        "/api/v1/api-keys",
        params={"cursor": "%%%not-base64"},
        headers=account.headers(),
    )
    assert bad_cursor.status_code == 422
    assert error_code(bad_cursor) == "validation_failed"


async def test_revoke_api_key_and_cross_workspace_isolation(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory()
    other_workspace_id = await create_workspace(account, "Другой")
    created = await create_api_key(account, scopes=["workspaces.view"])
    key_id = created["id"]

    other_list = await account.client.get(
        "/api/v1/api-keys", headers=account.workspace_headers(other_workspace_id)
    )
    assert other_list.status_code == 200
    assert other_list.json()["data"]["data"] == []
    cross_revoke = await account.client.delete(
        f"/api/v1/api-keys/{key_id}",
        headers=account.workspace_headers(other_workspace_id),
    )
    assert cross_revoke.status_code == 404
    assert error_code(cross_revoke) == "not_found"

    revoked = await account.client.delete(f"/api/v1/api-keys/{key_id}", headers=account.headers())
    assert revoked.status_code == 200
    assert revoked.json()["data"]["revoked_at"] is not None
    again = await account.client.delete(f"/api/v1/api-keys/{key_id}", headers=account.headers())
    assert again.status_code == 200
    assert again.json()["data"]["revoked_at"] == revoked.json()["data"]["revoked_at"]

    unknown = await account.client.delete(f"/api/v1/api-keys/{uuid4()}", headers=account.headers())
    assert unknown.status_code == 404
    malformed = await account.client.delete(
        "/api/v1/api-keys/not-a-uuid", headers=account.headers()
    )
    assert malformed.status_code == 422
    assert error_code(malformed) == "validation_failed"

    async with opened_session(app) as session:
        entries = (
            (await session.execute(select(AuditLog).where(AuditLog.action == "api_key.revoked")))
            .scalars()
            .all()
        )
    assert len(entries) == 1
    assert entries[0].actor == "admin"
    assert entries[0].details is not None
    assert "key" not in entries[0].details
