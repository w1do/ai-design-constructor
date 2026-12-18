from uuid import uuid4

import httpx
from fastapi import FastAPI
from support import (
    AccountFactory,
    auth_headers,
    error_code,
    login_user,
)


async def test_sql_injection_in_text_fields_is_stored_literally(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory()
    hostile_name = 'x\'); DROP TABLE "user"; --'
    created = await account.client.post(
        "/api/v1/workspaces",
        json={"name": hostile_name},
        headers=account.headers(workspace=False),
    )
    assert created.status_code == 201
    assert created.json()["data"]["name"] == hostile_name
    current = await account.client.get(
        "/api/v1/workspaces/current",
        headers=account.workspace_headers(created.json()["data"]["id"]),
    )
    assert current.status_code == 200
    assert current.json()["data"]["name"] == hostile_name
    login = await account.client.post(
        "/api/v1/auth/login",
        json={"email": account.email, "password": account.password},
    )
    assert login.status_code == 200


async def test_sql_injection_in_filters_and_cursors_is_validation_error(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory()
    payload = "' OR 1=1 --"
    invalid_workspace = await account.client.get(
        "/api/v1/workspaces/current",
        headers=account.headers(workspace=False, extra={"X-Workspace-Id": payload}),
    )
    assert invalid_workspace.status_code == 422
    assert error_code(invalid_workspace) == "validation_failed"

    invalid_cursor_workspaces = await account.client.get(
        "/api/v1/workspaces",
        params={"cursor": payload},
        headers=account.headers(workspace=False),
    )
    assert invalid_cursor_workspaces.status_code == 422
    assert error_code(invalid_cursor_workspaces) == "validation_failed"

    invalid_cursor_keys = await account.client.get(
        "/api/v1/api-keys",
        params={"cursor": payload},
        headers=account.headers(),
    )
    assert invalid_cursor_keys.status_code == 422
    assert error_code(invalid_cursor_keys) == "validation_failed"

    invalid_limit = await account.client.get(
        "/api/v1/workspaces",
        params={"limit": "1; DROP TABLE user"},
        headers=account.headers(workspace=False),
    )
    assert invalid_limit.status_code == 422
    assert error_code(invalid_limit) == "validation_failed"

    invalid_member = await account.client.patch(
        "/api/v1/workspaces/current/members/%27%20OR%201%3D1--",
        json={"role": "viewer"},
        headers=account.headers(),
    )
    assert invalid_member.status_code == 422
    assert error_code(invalid_member) == "validation_failed"

    invalid_key = await account.client.delete(
        "/api/v1/api-keys/1%27%20OR%20%271%27%3D%271",
        headers=account.headers(),
    )
    assert invalid_key.status_code == 422
    assert error_code(invalid_key) == "validation_failed"

    unknown_params_ignored = await account.client.get(
        "/api/v1/workspaces",
        params={"sort": "name; DROP TABLE user", "q": payload},
        headers=account.headers(workspace=False),
    )
    assert unknown_params_ignored.status_code == 200


async def test_sql_injection_in_login_fields_is_rejected(
    app: FastAPI, account_factory: AccountFactory, client: httpx.AsyncClient
) -> None:
    account = await account_factory()
    bad_email = await client.post(
        "/api/v1/auth/login",
        json={"email": "' OR '1'='1", "password": account.password},
    )
    assert bad_email.status_code == 422
    assert error_code(bad_email) == "validation_failed"
    bad_password = await client.post(
        "/api/v1/auth/login",
        json={"email": account.email, "password": "' OR '1'='1"},
    )
    assert bad_password.status_code == 401
    assert error_code(bad_password) == "invalid_credentials"
    tokens, _, _ = await login_user(client, account.email, account.password)
    assert tokens["access_token"]
    me = await client.get("/api/v1/auth/me", headers=auth_headers(str(tokens["access_token"])))
    assert me.status_code == 200


async def test_unknown_member_id_returns_not_found(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory()
    response = await account.client.patch(
        f"/api/v1/workspaces/current/members/{uuid4()}",
        json={"role": "editor"},
        headers=account.headers(),
    )
    assert response.status_code == 404
    assert error_code(response) == "not_found"
