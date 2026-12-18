import httpx
from fastapi import FastAPI
from support import (
    DEFAULT_PASSWORD,
    build_settings,
    error_code,
    make_client,
    register_user,
    running_app,
)


async def test_health_and_ready(app: FastAPI, client: httpx.AsyncClient) -> None:
    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    ready = await client.get("/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready"}


async def test_security_headers_present(app: FastAPI, client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert "max-age=" in response.headers["Strict-Transport-Security"]
    assert response.headers["X-Trace-Id"]


async def test_openapi_available_under_api_prefix(app: FastAPI, client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "UI Forge API"
    paths = schema["paths"]
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/workspaces/current" in paths
    assert "/api/v1/workspaces/current/branding/logo" in paths
    assert "/api/v1/api-keys" in paths


async def test_unknown_route_returns_error_envelope(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/v1/unknown")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["error"]["trace_id"] == response.headers["X-Trace-Id"]
    assert set(body["error"]) == {"code", "message", "details", "trace_id"}


async def test_unhandled_error_returns_safe_json(app: FastAPI) -> None:
    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret-internal-message")

    async with make_client(app) as client:
        response = await client.get("/boom")
    assert response.status_code == 500
    assert error_code(response) == "internal_error"
    assert "secret-internal-message" not in response.text
    assert "traceback" not in response.text.lower()
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.json()["error"]["trace_id"] == response.headers["X-Trace-Id"]


async def test_method_not_allowed_is_structured(client: httpx.AsyncClient) -> None:
    response = await client.delete("/api/v1/auth/login")
    assert response.status_code == 405
    assert error_code(response) == "method_not_allowed"


async def test_cors_uses_configured_origins(app: FastAPI) -> None:
    async with make_client(app) as client:
        preflight = await client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == "http://localhost:3000"
        foreign = await client.get("/health", headers={"Origin": "http://evil.test"})
        assert "access-control-allow-origin" not in foreign.headers


async def test_frontend_origin_preflight_csrf_and_cookie_flags() -> None:
    settings = build_settings(
        cors_origins=["http://localhost:3000"],
        cookie_secure=True,
        cookie_samesite="none",
    )
    origin = {"Origin": "http://localhost:3000"}
    required_headers = {
        "authorization",
        "content-type",
        "x-workspace-id",
        "x-csrf-token",
        "idempotency-key",
    }
    async with running_app(settings) as app:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="https://testserver",
        ) as client:
            preflight = await client.options(
                "/api/v1/auth/login",
                headers={
                    **origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": (
                        "Authorization, Content-Type, X-Workspace-Id, X-CSRF-Token, Idempotency-Key"
                    ),
                },
            )
            assert preflight.status_code == 200
            assert preflight.headers["access-control-allow-origin"] == "http://localhost:3000"
            assert preflight.headers["access-control-allow-credentials"] == "true"
            allowed = {
                header.strip().lower()
                for header in preflight.headers["access-control-allow-headers"].split(",")
            }
            assert required_headers <= allowed
            assert {"GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"} <= {
                method.strip()
                for method in preflight.headers["access-control-allow-methods"].split(",")
            }

            email = "frontend-origin@example.com"
            assert (await register_user(client, email)).status_code == 201
            login = await client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": DEFAULT_PASSWORD},
                headers=origin,
            )
            assert login.status_code == 200
            assert login.headers["access-control-allow-origin"] == "http://localhost:3000"
            assert login.headers["access-control-allow-credentials"] == "true"
            cookies = login.headers.get_list("set-cookie")
            refresh_cookie = next(
                header for header in cookies if header.startswith("uiforge_refresh=")
            )
            assert "samesite=none" in refresh_cookie.lower()
            assert "secure" in refresh_cookie.lower()
            csrf_token = str(login.json()["data"]["csrf_token"])
            without_csrf = await client.post("/api/v1/auth/refresh", headers=origin)
            assert without_csrf.status_code == 403
            assert error_code(without_csrf) == "csrf_failed"
            refreshed = await client.post(
                "/api/v1/auth/refresh",
                headers={**origin, "X-CSRF-Token": csrf_token},
            )
            assert refreshed.status_code == 200
            assert refreshed.headers["access-control-allow-origin"] == "http://localhost:3000"

            foreign = await client.options(
                "/api/v1/auth/login",
                headers={
                    "Origin": "http://evil.test",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "x-csrf-token",
                },
            )
            assert "access-control-allow-origin" not in foreign.headers


async def test_request_body_limit_returns_413() -> None:
    async with running_app(build_settings(max_body_bytes=4096)) as app:
        async with make_client(app) as client:
            response = await client.post(
                "/api/v1/auth/login",
                content=b"{" + b" " * 5000 + b"}",
                headers={"Content-Type": "application/json"},
            )
            assert response.status_code == 413
            assert error_code(response) == "payload_too_large"


async def test_api_rate_limit_returns_429() -> None:
    async with running_app(build_settings(api_per_minute=2)) as app:
        async with make_client(app) as client:
            first = await client.get("/api/v1/auth/me")
            second = await client.get("/api/v1/auth/me")
            third = await client.get("/api/v1/auth/me")
            health = await client.get("/health")
            assert first.status_code == 401
            assert second.status_code == 401
            assert third.status_code == 429
            assert error_code(third) == "rate_limited"
            assert third.headers["Retry-After"]
            assert health.status_code == 200


async def test_trace_id_is_returned_on_errors(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/auth/me")
    trace_id = response.headers["X-Trace-Id"]
    assert trace_id
    assert response.json()["error"]["trace_id"] == trace_id
