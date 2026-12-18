import hashlib
from uuid import uuid4

import httpx
import jwt
from app.modules.identity.models import RefreshToken, User
from fastapi import FastAPI
from sqlalchemy import select
from support import (
    DEFAULT_PASSWORD,
    TEST_SECRET_KEY,
    AccountFactory,
    auth_headers,
    build_settings,
    error_code,
    login_user,
    make_client,
    opened_session,
    register_user,
    running_app,
)


async def test_register_and_login_set_cookies(app: FastAPI, client: httpx.AsyncClient) -> None:
    email = f"auth-{uuid4().hex[:8]}@example.com"
    registered = await register_user(client, email, display_name="Аня")
    assert registered.status_code == 201
    assert registered.json() == {"data": {"status": "registered"}}

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": DEFAULT_PASSWORD},
    )
    assert login.status_code == 200
    body = login.json()["data"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900
    assert body["access_token"]
    assert body["csrf_token"]

    set_cookies = login.headers.get_list("set-cookie")
    refresh_cookie = [item for item in set_cookies if item.startswith("uiforge_refresh=")]
    csrf_cookie = [item for item in set_cookies if item.startswith("uiforge_csrf=")]
    assert len(refresh_cookie) == 1
    assert "httponly" in refresh_cookie[0].lower()
    assert "path=/api/v1/auth" in refresh_cookie[0].lower()
    assert len(csrf_cookie) == 1
    assert "httponly" not in csrf_cookie[0].lower()

    me = await client.get(
        "/api/v1/auth/me",
        headers=auth_headers(body["access_token"]),
    )
    assert me.status_code == 200
    assert me.json()["data"]["email"] == email
    assert me.json()["data"]["display_name"] == "Аня"


async def test_login_marks_cookies_secure_when_enabled() -> None:
    async with running_app(build_settings(cookie_secure=True)) as app:
        async with make_client(app) as client:
            email = f"secure-{uuid4().hex[:8]}@example.com"
            await register_user(client, email)
            login = await client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": DEFAULT_PASSWORD},
            )
            assert login.status_code == 200
            for header in login.headers.get_list("set-cookie"):
                assert "secure" in header.lower()


async def test_login_failures_do_not_reveal_email_existence(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    email = f"exists-{uuid4().hex[:8]}@example.com"
    await register_user(client, email)
    wrong_password = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrong-password-123"},
    )
    unknown_email = await client.post(
        "/api/v1/auth/login",
        json={"email": f"missing-{uuid4().hex[:8]}@example.com", "password": "wrong-password-123"},
    )
    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert error_code(wrong_password) == "invalid_credentials"
    assert error_code(unknown_email) == "invalid_credentials"
    assert wrong_password.json()["error"]["message"] == unknown_email.json()["error"]["message"]


async def test_duplicate_registration_returns_same_response_and_keeps_one_user(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    email = f"dup-{uuid4().hex[:8]}@example.com"
    first = await register_user(client, email)
    second = await register_user(client, email)
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json() == second.json()
    async with opened_session(app) as session:
        users = (await session.execute(select(User).where(User.email == email))).scalars().all()
    assert len(users) == 1


async def test_register_validates_password_and_email(
    client: httpx.AsyncClient,
) -> None:
    weak = await client.post(
        "/api/v1/auth/register",
        json={"email": f"weak-{uuid4().hex[:8]}@example.com", "password": "short"},
    )
    assert weak.status_code == 422
    assert error_code(weak) == "validation_failed"
    bad_email = await client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": DEFAULT_PASSWORD},
    )
    assert bad_email.status_code == 422
    assert error_code(bad_email) == "validation_failed"
    assert "errors" in bad_email.json()["error"]["details"]


async def test_me_rejects_missing_and_invalid_tokens(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    missing = await client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert error_code(missing) == "unauthorized"
    bad = await client.get("/api/v1/auth/me", headers=auth_headers("not-a-jwt"))
    assert bad.status_code == 401
    assert error_code(bad) == "unauthorized"
    expired_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "type": "access",
            "jti": "expired",
            "iat": 1,
            "exp": 2,
            "iss": "uiforge",
            "aud": "uiforge-api",
        },
        TEST_SECRET_KEY,
        algorithm="HS256",
    )
    expired = await client.get("/api/v1/auth/me", headers=auth_headers(str(expired_token)))
    assert expired.status_code == 401
    body = expired.json()
    assert body["error"]["trace_id"]
    assert expired.headers["X-Trace-Id"] == body["error"]["trace_id"]
    assert "traceback" not in expired.text.lower()


async def test_refresh_rotates_token_and_requires_csrf(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory(create_workspace=False)
    assert account.refresh_token

    without_csrf = await account.client.post("/api/v1/auth/refresh")
    assert without_csrf.status_code == 403
    assert error_code(without_csrf) == "csrf_failed"

    wrong_csrf = await account.client.post(
        "/api/v1/auth/refresh", headers={"X-CSRF-Token": "wrong"}
    )
    assert wrong_csrf.status_code == 403
    assert error_code(wrong_csrf) == "csrf_failed"

    rotated = await account.client.post(
        "/api/v1/auth/refresh", headers={"X-CSRF-Token": account.csrf_token}
    )
    assert rotated.status_code == 200
    data = rotated.json()["data"]
    new_refresh_token = rotated.cookies.get("uiforge_refresh")
    assert new_refresh_token
    assert new_refresh_token != account.refresh_token
    assert data["csrf_token"] != account.csrf_token
    assert data["access_token"] != account.access_token

    async with opened_session(app) as session:
        old_row = (
            await session.execute(
                select(RefreshToken).where(
                    RefreshToken.token_hash
                    == hashlib.sha256(account.refresh_token.encode()).hexdigest()
                )
            )
        ).scalar_one()
    assert old_row.revoked_at is not None
    assert old_row.replaced_by_id is not None


async def test_refresh_reuse_revokes_all_user_tokens(
    app: FastAPI, account_factory: AccountFactory
) -> None:
    account = await account_factory(create_workspace=False)
    old_refresh = account.refresh_token
    rotated = await account.client.post(
        "/api/v1/auth/refresh", headers={"X-CSRF-Token": account.csrf_token}
    )
    assert rotated.status_code == 200
    current_refresh = rotated.cookies.get("uiforge_refresh")
    current_csrf = rotated.json()["data"]["csrf_token"]
    assert current_refresh and current_refresh != old_refresh

    async with make_client(app) as attacker:
        reused = await attacker.post(
            "/api/v1/auth/refresh",
            headers={
                "Cookie": f"uiforge_refresh={old_refresh}; uiforge_csrf=attacker-csrf",
                "X-CSRF-Token": "attacker-csrf",
            },
        )
    assert reused.status_code == 401
    assert error_code(reused) == "invalid_refresh_token"

    after_reuse = await account.client.post(
        "/api/v1/auth/refresh", headers={"X-CSRF-Token": current_csrf}
    )
    assert after_reuse.status_code == 401
    assert error_code(after_reuse) == "invalid_refresh_token"


async def test_refresh_without_cookie_returns_401(app: FastAPI, client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": "uiforge_csrf=csrf-pair", "X-CSRF-Token": "csrf-pair"},
    )
    assert response.status_code == 401
    assert error_code(response) == "invalid_refresh_token"


async def test_logout_revokes_refresh_token(app: FastAPI, account_factory: AccountFactory) -> None:
    account = await account_factory(create_workspace=False)
    old_refresh = account.refresh_token
    logout = await account.client.post(
        "/api/v1/auth/logout", headers={"X-CSRF-Token": account.csrf_token}
    )
    assert logout.status_code == 200
    assert logout.json()["data"]["status"] == "logged_out"

    async with make_client(app) as another:
        refresh = await another.post(
            "/api/v1/auth/refresh",
            headers={
                "Cookie": f"uiforge_refresh={old_refresh}; uiforge_csrf=csrf-pair",
                "X-CSRF-Token": "csrf-pair",
            },
        )
    assert refresh.status_code == 401
    assert error_code(refresh) == "invalid_refresh_token"


async def test_auth_rate_limit_blocks_bruteforce() -> None:
    async with running_app(build_settings(auth_attempts_per_minute=4)) as app:
        async with make_client(app) as client:
            email = f"limit-{uuid4().hex[:8]}@example.com"
            await register_user(client, email)
            statuses: list[int] = []
            for _ in range(5):
                response = await client.post(
                    "/api/v1/auth/login",
                    json={"email": email, "password": "wrong-password-123"},
                )
                statuses.append(response.status_code)
                if response.status_code == 429:
                    assert response.headers["Retry-After"]
                    assert error_code(response) == "rate_limited"
                    break
            assert 429 in statuses
            assert statuses[-1] == 429
            blocked_correct = await client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": DEFAULT_PASSWORD},
            )
            assert blocked_correct.status_code == 429


async def test_login_normalizes_email_case(app: FastAPI) -> None:
    async with make_client(app) as client:
        email = f"Case-{uuid4().hex[:8]}@Example.com"
        await register_user(client, email)
        tokens, _, _ = await login_user(client, email.upper())
        assert tokens["access_token"]
        async with opened_session(app) as session:
            user = (
                await session.execute(select(User).where(User.email == email.lower()))
            ).scalar_one_or_none()
        assert user is not None
