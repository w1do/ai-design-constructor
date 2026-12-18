import json
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest
from app.core.contracts import EntitlementsPort
from app.core.errors import AppError, ErrorCode
from app.core.settings import LlmSettings
from app.modules.audit.models import AuditLog
from app.modules.pipeline.code_agent import CodeAgentError, LlmCodeAgent
from app.modules.pipeline.llm import (
    LlmClient,
    LlmConnectionError,
    LlmEmptyResponseError,
    LlmHttpError,
    LlmNotConfiguredError,
    LlmPartialResponseError,
    LlmTimeoutError,
)
from pipeline_support import (
    LLM_BASE_URL,
    chat_completion,
    create_project,
    fake_resolver,
    llm_handler,
    new_account,
    openspec_payload,
    pipeline_app,
    png_bytes,
    wait_run,
)
from pydantic import SecretStr
from support import add_member, error_code, opened_session
from uiforge_design_system import PresetCatalog


def valid_payload() -> str:
    return json.dumps(openspec_payload(), ensure_ascii=False)


async def test_llm_check_endpoint(tmp_path: Path) -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=chat_completion("pong"))

    async with pipeline_app(tmp_path, handler) as (app, settings):
        account = await new_account(app)
        response = await account.client.post("/api/v1/llm/check", headers=account.headers())
        session_id = settings.llm.session_id
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["ok"] is True
    assert data["model"] == "deepseek-v4.1-flash"
    assert "test-key" not in response.text
    assert captured[0].url.path.endswith("/chat/completions")
    body = json.loads(captured[0].content)
    assert body["model"] == "deepseek-v4.1-flash"
    assert body["max_tokens"] >= 256
    assert captured[0].headers["authorization"] == "Bearer test-key"
    assert captured[0].headers["x-opencode-session"] == session_id
    assert session_id.startswith("uiforge-")


async def test_llm_check_unavailable_and_not_configured(tmp_path: Path) -> None:
    async with pipeline_app(tmp_path, llm_handler("x", status_code=500)) as (app, _):
        account = await new_account(app)
        failed = await account.client.post("/api/v1/llm/check", headers=account.headers())
    assert failed.status_code == 502
    assert error_code(failed) == "llm_unavailable"
    async with pipeline_app(tmp_path, llm_handler("x"), llm_api_key=None) as (app, _):
        account = await new_account(app)
        missing = await account.client.post("/api/v1/llm/check", headers=account.headers())
    assert missing.status_code == 503
    assert error_code(missing) == "llm_not_configured"


async def test_llm_check_uses_trusted_hosts(tmp_path: Path) -> None:
    async with pipeline_app(
        tmp_path,
        llm_handler("pong"),
        llm_base_url="http://240.0.0.8/v1",
        llm_trusted_hosts=["240.0.0.8"],
    ) as (app, _):
        account = await new_account(app)
        trusted = await account.client.post("/api/v1/llm/check", headers=account.headers())
    assert trusted.status_code == 200
    async with pipeline_app(
        tmp_path,
        llm_handler("pong"),
        llm_base_url="http://240.0.0.8/v1",
    ) as (app, _):
        account = await new_account(app)
        blocked = await account.client.post("/api/v1/llm/check", headers=account.headers())
    assert blocked.status_code == 503
    assert error_code(blocked) == "llm_not_configured"


async def test_llm_client_trusted_host_accepts_private_resolution() -> None:
    async def private_resolver(host: str, port: int | None = None) -> list[str]:
        return ["240.0.0.8"]

    def client(trusted_hosts: list[str]) -> LlmClient:
        settings = LlmSettings(
            api_key=SecretStr("test-key"),
            base_url="https://opencode.ai/v1",
            trusted_hosts=trusted_hosts,
            max_attempts=1,
            backoff_seconds=0.0,
        )
        transport = httpx.MockTransport(llm_handler("pong"))
        return LlmClient(settings, transport=transport, resolver=private_resolver)

    await client(["opencode.ai"]).check_connection()
    with pytest.raises(LlmNotConfiguredError):
        await client([]).check_connection()


async def test_llm_client_sends_session_header_to_any_host() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=chat_completion("pong"))

    settings = LlmSettings(
        api_key=SecretStr("test-key"),
        base_url="https://gateway.example.test/v1",
        session_id="uiforge-test-session",
        max_attempts=1,
        backoff_seconds=0.0,
    )
    llm = LlmClient(settings, transport=httpx.MockTransport(handler), resolver=fake_resolver)
    await llm.check_connection()
    assert captured[0].headers["x-opencode-session"] == "uiforge-test-session"


def llm_client(
    handler: httpx.MockTransport,
    *,
    max_attempts: int = 1,
    timeout_seconds: float = 120.0,
) -> LlmClient:
    settings = LlmSettings(
        api_key=SecretStr("test-key"),
        base_url=LLM_BASE_URL,
        max_attempts=max_attempts,
        backoff_seconds=0.0,
        timeout_seconds=timeout_seconds,
    )
    return LlmClient(settings, transport=handler, resolver=fake_resolver)


def sse_line(delta: dict[str, Any], finish_reason: str | None = None) -> str:
    event = {"choices": [{"delta": delta, "finish_reason": finish_reason}]}
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def sse_response(*lines: str) -> httpx.Response:
    body = "".join(lines) + "data: [DONE]\n\n"
    return httpx.Response(
        200,
        headers={"content-type": "text/event-stream"},
        content=body.encode(),
    )


async def test_llm_client_length_finish_is_partial_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=chat_completion("обрезанный ответ", finish_reason="length"))

    llm = llm_client(httpx.MockTransport(handler))
    with pytest.raises(LlmPartialResponseError) as error:
        await llm.chat([{"role": "user", "content": "ping"}])
    assert error.value.code == "partial_response"


async def test_llm_client_empty_content_rejects_reasoning_only() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=chat_completion("", reasoning="скрытое рассуждение модели"))

    llm = llm_client(httpx.MockTransport(handler))
    with pytest.raises(LlmEmptyResponseError) as error:
        await llm.chat([{"role": "user", "content": "ping"}])
    assert error.value.code == "llm_empty_response"
    assert "скрытое рассуждение" not in error.value.message


async def test_llm_client_stream_collects_content_and_ignores_reasoning() -> None:
    marker = "скрытое рассуждение модели"

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] is True
        assert body["reasoning_effort"] == "low"
        return sse_response(
            sse_line({"role": "assistant", "reasoning_content": marker}),
            sse_line({"content": "первая "}),
            sse_line({"content": "вторая"}, finish_reason="stop"),
        )

    llm = llm_client(httpx.MockTransport(handler))
    text = await llm.chat([{"role": "user", "content": "ping"}])
    assert text == "первая вторая"
    assert marker not in text


async def test_llm_client_timeout_is_not_retried() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timeout")

    llm = llm_client(httpx.MockTransport(handler), max_attempts=3)
    with pytest.raises(LlmTimeoutError) as error:
        await llm.chat([{"role": "user", "content": "ping"}])
    assert error.value.code == "llm_timeout"
    assert calls == 1


async def test_llm_client_retries_5xx_then_succeeds() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"error": "overloaded"})
        return sse_response(sse_line({"content": "ok"}, finish_reason="stop"))

    llm = llm_client(httpx.MockTransport(handler), max_attempts=2)
    text = await llm.chat([{"role": "user", "content": "ping"}])
    assert text == "ok"
    assert calls == 2


async def test_llm_client_5xx_exhausted_reports_http_status() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(503, json={"error": "overloaded"})

    llm = llm_client(httpx.MockTransport(handler), max_attempts=2)
    with pytest.raises(LlmHttpError) as error:
        await llm.chat([{"role": "user", "content": "ping"}])
    assert error.value.code == "llm_http_error"
    assert error.value.status_code == 503
    assert "503" in error.value.message
    assert calls == 2


async def test_llm_client_4xx_is_not_retried() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"error": "bad request"})

    llm = llm_client(httpx.MockTransport(handler), max_attempts=3)
    with pytest.raises(LlmHttpError) as error:
        await llm.chat([{"role": "user", "content": "ping"}])
    assert error.value.code == "llm_http_error"
    assert error.value.status_code == 400
    assert calls == 1


async def test_llm_client_connection_error_retries_and_reports_code() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectError("refused")

    llm = llm_client(httpx.MockTransport(handler), max_attempts=2)
    with pytest.raises(LlmConnectionError) as error:
        await llm.chat([{"role": "user", "content": "ping"}])
    assert error.value.code == "llm_connection_error"
    assert "ConnectError" in error.value.message
    assert calls == 2


async def test_generation_length_finish_is_partial_without_spec(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=chat_completion(valid_payload(), finish_reason="length"))

    async with pipeline_app(tmp_path, handler) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "partial"
        assert done["error_code"] == "partial_response"
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        assert spec.status_code == 404


async def test_generation_empty_content_fails_without_reasoning_leak(tmp_path: Path) -> None:
    marker = "секретное рассуждение модели"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=chat_completion("", reasoning=marker))

    async with pipeline_app(tmp_path, handler) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "failed"
        assert done["error_code"] == "llm_empty_response"
        assert marker not in json.dumps(done, ensure_ascii=False)
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        assert spec.status_code == 404


async def test_generation_end_to_end_then_spec_patch(tmp_path: Path) -> None:
    async with pipeline_app(tmp_path, llm_handler(valid_payload())) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай тёмный SaaS для аналитики"},
            files=[("files", ("ref.png", png_bytes(), "image/png"))],
            headers=account.headers(),
        )
        assert started.status_code == 202, started.text
        run = started.json()["data"]
        assert run["status"] == "queued"
        done = await wait_run(account, project_id, run["id"], {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        assert done["stage"] == "generate_components"
        assert done["spec_version"] == 1
        assert done["references_count"] == 1

        spec_response = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        assert spec_response.status_code == 200
        spec = spec_response.json()["data"]
        assert spec["version"] == 1
        assert spec["openspec"] is not None
        assert spec["content"]["references_summary"]["count"] == 1
        assert spec["content"]["references_summary"]["analysis"] is not None

        patched = await account.client.patch(
            f"/api/v1/projects/{project_id}/spec",
            json={
                "version": 1,
                "patch": [{"op": "replace", "path": "/tokens/radii/lg", "value": "15px"}],
            },
            headers=account.headers(),
        )
        assert patched.status_code == 200, patched.text
        patched_data = patched.json()["data"]
        assert patched_data["version"] == 2
        assert patched_data["content"]["tokens"]["radii"]["lg"] == "15px"

        stale = await account.client.patch(
            f"/api/v1/projects/{project_id}/spec",
            json={
                "version": 1,
                "patch": [{"op": "replace", "path": "/tokens/radii/lg", "value": "10px"}],
            },
            headers=account.headers(),
        )
        assert stale.status_code == 409
        assert error_code(stale) == "conflict"
        assert stale.json()["error"]["details"]["current_version"] == 2

        invalid = await account.client.patch(
            f"/api/v1/projects/{project_id}/spec",
            json={
                "version": 2,
                "patch": [{"op": "replace", "path": "/tokens/radii/lg", "value": "not-a-radius"}],
            },
            headers=account.headers(),
        )
        assert invalid.status_code == 422
        assert error_code(invalid) == "validation_failed"
        errors = invalid.json()["error"]["details"]["errors"]
        assert errors
        assert set(errors[0]) == {"path", "code", "message"}
        assert errors[0]["path"] == "tokens.radii.lg"

        still_two = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        assert still_two.json()["data"]["version"] == 2


async def test_generation_llm_error_retries_and_saves_no_spec(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(503, json={"error": "overloaded"})

    async with pipeline_app(tmp_path, handler, llm_max_attempts=2) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай лендинг"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "failed"
        assert done["error_code"] == "llm_http_error"
        assert "llm_http_error" in done["error_message"]
        assert "503" in done["error_message"]
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        assert spec.status_code == 404
    assert calls == 2


async def test_generation_llm_timeout(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timeout")

    async with pipeline_app(tmp_path, handler, llm_max_attempts=2) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай лендинг"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "failed"
        assert done["error_code"] == "llm_timeout"
        assert "llm_timeout" in done["error_message"]
    assert calls == 1


async def test_generation_incomplete_response_is_partial_without_spec(tmp_path: Path) -> None:
    payload = openspec_payload()
    del payload["behavior"]
    del payload["accessibility"]
    text = json.dumps(payload, ensure_ascii=False)
    async with pipeline_app(tmp_path, llm_handler(text)) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "partial"
        assert done["error_code"] == "missing_sections"
        assert "behavior" in done["error_message"]
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        assert spec.status_code == 404


async def test_generation_retry_after_partial(tmp_path: Path) -> None:
    state = {"text": "не JSON"}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=chat_completion(state["text"]))

    async with pipeline_app(tmp_path, handler) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        failed = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert failed["status"] == "partial"
        assert failed["error_code"] == "partial_response"

        state["text"] = valid_payload()
        retried = await account.client.post(
            f"/api/v1/projects/{project_id}/generations/{run_id}/retry",
            headers=account.headers(),
        )
        assert retried.status_code == 202, retried.text
        retry_run = retried.json()["data"]
        assert retry_run["attempt"] == 2
        assert retry_run["parent_run_id"] == run_id
        done = await wait_run(
            account, project_id, retry_run["id"], {"succeeded", "partial", "failed"}
        )
        assert done["status"] == "succeeded"
        assert done["spec_version"] == 1


async def test_fifty_references_success_and_51_rejected(tmp_path: Path) -> None:
    refs = [("files", (f"ref-{index}.png", png_bytes(), "image/png")) for index in range(50)]
    async with pipeline_app(tmp_path, llm_handler(valid_payload())) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            files=refs,
            headers=account.headers(),
        )
        assert started.status_code == 202, started.text
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        assert done["references_count"] == 50
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        assert spec.json()["data"]["content"]["references_summary"]["count"] == 50

        other = await create_project(account, name="Второй")
        too_many = await account.client.post(
            f"/api/v1/projects/{other['id']}/generations",
            data={"prompt": "Сделай SaaS"},
            files=[*refs, ("files", ("extra.png", png_bytes(), "image/png"))],
            headers=account.headers(),
        )
        assert too_many.status_code == 422
        assert error_code(too_many) == "validation_failed"

        bad_magic = await account.client.post(
            f"/api/v1/projects/{other['id']}/references",
            files=[("files", ("fake.png", b"not-an-image", "image/png"))],
            headers=account.headers(),
        )
        assert bad_magic.status_code == 422
        assert error_code(bad_magic) == "validation_failed"


async def test_reference_wins_visual_over_prompt(tmp_path: Path) -> None:
    captured: list[httpx.Request] = []
    reasoning_marker = "скрытые рассуждения"
    conflicts = [
        {
            "field": "visual.colors",
            "reference_value": "тёмная палитра #14141e",
            "prompt_value": "светлый SaaS",
            "resolution": "reference_wins",
            "note": "Визуал берётся из референса",
        }
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        text = json.dumps(openspec_payload(conflicts=conflicts), ensure_ascii=False)
        return httpx.Response(200, json=chat_completion(text, reasoning=reasoning_marker))

    async with pipeline_app(tmp_path, handler) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай светлый SaaS для финансов"},
            files=[("files", ("dark.png", png_bytes(), "image/png"))],
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        content = spec.json()["data"]["content"]
        assert content["meta"]["default_theme"] == "dark"
        assert content["references_summary"]["analysis"]["background"] == "#14141e"
        saved_conflicts = content["references_summary"]["conflicts"]
        assert saved_conflicts[0]["resolution"] == "reference_wins"
        assert any(component["name"] == "Button" for component in content["components"])
        assert reasoning_marker not in spec.text

    assert json.loads(captured[0].content)["max_tokens"] == 40000
    messages = json.loads(captured[0].content)["messages"]
    assert "Референс определяет визуал" in messages[0]["content"]
    assert "Сделай светлый SaaS для финансов" in messages[1]["content"]
    assert "Агрегированный анализ референсов" in messages[1]["content"]
    assert "#14141e" in messages[1]["content"]


async def test_generation_repair_loop_fixes_invalid_response(tmp_path: Path) -> None:
    calls = 0
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        captured.append(request)
        if calls == 1:
            payload = openspec_payload()
            del payload["behavior"]
            del payload["accessibility"]
            text = json.dumps(payload, ensure_ascii=False)
            return httpx.Response(200, json=chat_completion(text))
        return httpx.Response(200, json=chat_completion(valid_payload()))

    async with pipeline_app(
        tmp_path, handler, pipeline_settings={"checklist_max_iterations": 0}
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        assert done["spec_version"] == 1
    assert calls == 2
    repair_messages = json.loads(captured[1].content)["messages"]
    assert len(repair_messages) == 4
    assert repair_messages[2]["role"] == "assistant"
    assert repair_messages[3]["role"] == "user"
    assert "behavior" in repair_messages[3]["content"]
    assert "accessibility" in repair_messages[3]["content"]


async def test_generation_repair_exhaustion_saves_raw_errors(tmp_path: Path) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        payload = openspec_payload()
        payload["json_spec"]["meta"]["version"] = "not-a-version"
        text = json.dumps(payload, ensure_ascii=False)
        return httpx.Response(200, json=chat_completion(text))

    async with pipeline_app(tmp_path, handler) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "failed"
        assert calls == 3
        assert "meta.version" in done["error_message"]
        assert "invalid" in done["error_message"]
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        assert spec.status_code == 404


async def test_generation_rate_limit(tmp_path: Path) -> None:
    async with pipeline_app(tmp_path, llm_handler(valid_payload()), generations_per_minute=1) as (
        app,
        _,
    ):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        first = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        second = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
    assert first.status_code == 202
    assert second.status_code == 429
    assert error_code(second) == "rate_limited"
    assert second.headers["Retry-After"]


def llm_code_agent_client(
    handler: httpx.MockTransport,
) -> LlmCodeAgent:
    settings = LlmSettings(
        api_key=SecretStr("test-key"),
        base_url=LLM_BASE_URL,
        max_attempts=1,
        backoff_seconds=0.0,
    )
    llm = LlmClient(settings, transport=handler, resolver=fake_resolver)
    return LlmCodeAgent(llm)


def generated_component_files(payload: dict[str, Any]) -> dict[str, str]:
    files: dict[str, str] = {}
    for target in payload["targets"]:
        for name in payload["components"]:
            if target == "react":
                files[f"react/components/{name}.tsx"] = (
                    f"export function {name}() {{\n"
                    f'  return <button type="button">{name}</button>;\n'
                    "}"
                )
            else:
                files[f"astro/components/{name}.astro"] = (
                    f"---\nconst label = {json.dumps(name)};\n---\n<button>{{label}}</button>\n"
                )
    return files


async def test_llm_code_agent_generates_components_through_mock_transport() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        body = json.loads(request.content)
        assert body["model"] == "deepseek-v4.1-flash"
        assert request.headers["authorization"] == "Bearer test-key"
        prompt = json.loads(body["messages"][1]["content"])
        files = generated_component_files(prompt)
        return httpx.Response(200, json=chat_completion(json.dumps({"files": files})))

    catalog = PresetCatalog.load_default()
    spec = catalog.find_by_name("SaaS Modern")
    assert spec is not None
    agent = llm_code_agent_client(httpx.MockTransport(handler))
    result = await agent.generate(
        openspec={"visual": {"summary": "Тёмный SaaS"}},
        spec=spec.model_dump(mode="json"),
        targets=("react", "astro"),
    )
    assert captured
    assert captured[0].url.path.endswith("/chat/completions")
    assert result.incomplete is False
    assert result.missing_components == ()
    assert result.issues == ()
    assert set(result.targets) == {"react", "astro"}
    for component in spec.components:
        assert f"react/components/{component.name}.tsx" in result.files
        assert f"astro/components/{component.name}.astro" in result.files
    assert "export function Button" in result.files["react/components/Button.tsx"]
    assert "design-system.json" in result.files


async def test_llm_code_agent_reports_llm_failure_through_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "overloaded"})

    catalog = PresetCatalog.load_default()
    spec = catalog.find_by_name("SaaS Modern")
    assert spec is not None
    agent = llm_code_agent_client(httpx.MockTransport(handler))
    with pytest.raises(LlmHttpError) as error:
        await agent.generate(
            openspec={"visual": {"summary": "Тёмный SaaS"}},
            spec=spec.model_dump(mode="json"),
            targets=("react", "astro"),
        )
    assert error.value.code == "llm_http_error"
    assert error.value.status_code == 503


async def test_llm_code_agent_rejects_non_json_response_through_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=chat_completion("нет JSON"))

    catalog = PresetCatalog.load_default()
    spec = catalog.find_by_name("SaaS Modern")
    assert spec is not None
    agent = llm_code_agent_client(httpx.MockTransport(handler))
    with pytest.raises(CodeAgentError) as error:
        await agent.generate(
            openspec={"visual": {"summary": "Тёмный SaaS"}},
            spec=spec.model_dump(mode="json"),
            targets=("react", "astro"),
        )
    assert "JSON" in error.value.message


class LimitingEntitlements:
    async def can_use_white_label(self, workspace_id: UUID) -> bool:
        return False

    async def check_limit(self, workspace_id: UUID, resource: str) -> None:
        raise AppError(
            ErrorCode.LIMIT_EXCEEDED,
            "Лимит тарифа исчерпан",
            details={"resource": resource, "required_plan": "pro"},
        )


async def test_limits_through_entitlements_port(tmp_path: Path) -> None:
    async with pipeline_app(
        tmp_path,
        llm_handler(valid_payload()),
        extra_ports={EntitlementsPort: LimitingEntitlements()},
    ) as (app, _):
        account = await new_account(app)
        project = await account.client.post(
            "/api/v1/projects", json={"name": "Проект"}, headers=account.headers()
        )
        preset = await account.client.post(
            "/api/v1/presets",
            json={
                "name": "Пресет",
                "tags": ["saas"],
                "content": openspec_payload()["json_spec"],
            },
            headers=account.headers(),
        )
    assert project.status_code == 402
    assert error_code(project) == "limit_exceeded"
    assert project.json()["error"]["details"]["required_plan"] == "pro"
    assert preset.status_code == 402
    assert error_code(preset) == "limit_exceeded"


async def test_tenant_isolation_and_roles(tmp_path: Path) -> None:
    async with pipeline_app(tmp_path, llm_handler(valid_payload())) as (app, _):
        owner = await new_account(app)
        stranger = await new_account(app)
        project = await create_project(owner)
        project_id = project["id"]
        started = await owner.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=owner.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(owner, project_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        spec = await owner.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=owner.headers()
        )
        spec_data = spec.json()["data"]
        exported = await owner.client.post(
            f"/api/v1/projects/{project_id}/exports", headers=owner.headers()
        )
        export_id = exported.json()["data"]["id"]
        catalog = PresetCatalog.load_default()
        base_spec = catalog.find_by_name("SaaS Light")
        assert base_spec is not None
        custom = await owner.client.post(
            "/api/v1/presets",
            json={
                "name": "Пресет владельца",
                "tags": ["custom"],
                "content": base_spec.model_dump(mode="json"),
            },
            headers=owner.headers(),
        )
        custom_id = custom.json()["data"]["id"]

        async with opened_session(app) as session:
            from sqlalchemy import select

            entries = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.workspace_id == UUID(owner.workspace_id or ""),
                            AuditLog.action == "project.created",
                        )
                    )
                )
                .scalars()
                .all()
            )
        assert entries
        assert entries[0].actor == "admin"

        foreign = stranger.headers()
        checks = [
            ("GET", f"/api/v1/projects/{project_id}", None),
            ("PATCH", f"/api/v1/projects/{project_id}", {"name": "Чужой"}),
            ("DELETE", f"/api/v1/projects/{project_id}", None),
            ("GET", f"/api/v1/projects/{project_id}/spec", None),
            (
                "PATCH",
                f"/api/v1/projects/{project_id}/spec",
                {
                    "version": 1,
                    "patch": [{"op": "replace", "path": "/tokens/radii/lg", "value": "13px"}],
                },
            ),
            ("GET", f"/api/v1/projects/{project_id}/generations/{run_id}", None),
            ("POST", f"/api/v1/projects/{project_id}/generations/{run_id}/retry", None),
            ("GET", f"/api/v1/projects/{project_id}/references", None),
            ("POST", f"/api/v1/projects/{project_id}/exports", None),
            ("GET", f"/api/v1/projects/{project_id}/exports/{export_id}", None),
            ("GET", f"/api/v1/projects/{project_id}/exports/{export_id}/download", None),
            ("GET", f"/api/v1/presets/{custom_id}", None),
        ]
        for method, path, payload in checks:
            response = await stranger.client.request(method, path, json=payload, headers=foreign)
            assert response.status_code == 404, (method, path, response.status_code, response.text)
        foreign_upload = await stranger.client.post(
            f"/api/v1/projects/{project_id}/references",
            files=[("files", ("ref.png", png_bytes(), "image/png"))],
            headers=foreign,
        )
        assert foreign_upload.status_code == 404
        foreign_generation = await stranger.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Чужой промт"},
            headers=foreign,
        )
        assert foreign_generation.status_code == 404
        foreign_apply = await stranger.client.post(
            f"/api/v1/projects/{project_id}/preset",
            json={"preset_id": "builtin:saas-modern"},
            headers=foreign,
        )
        assert foreign_apply.status_code == 404
        stranger_project = await create_project(stranger, name="Проект гостя")
        apply_foreign = await stranger.client.post(
            f"/api/v1/projects/{stranger_project['id']}/preset",
            json={"preset_id": custom_id},
            headers=foreign,
        )
        assert apply_foreign.status_code == 404

        viewer = await add_member(app, owner, role="viewer")
        viewer_headers = viewer.headers()
        assert (
            await viewer.client.get(f"/api/v1/projects/{project_id}", headers=viewer_headers)
        ).status_code == 200
        assert (
            await viewer.client.get(f"/api/v1/projects/{project_id}/spec", headers=viewer_headers)
        ).status_code == 200
        assert (
            await viewer.client.get(
                f"/api/v1/projects/{project_id}/exports/{export_id}/download",
                headers=viewer_headers,
            )
        ).status_code == 200
        denied: list[tuple[str, str, dict[str, Any] | None]] = [
            ("POST", "/api/v1/projects", {"name": "Нельзя"}),
            (
                "POST",
                f"/api/v1/projects/{project_id}/generations",
                None,
            ),
            (
                "PATCH",
                f"/api/v1/projects/{project_id}/spec",
                {
                    "version": spec_data["version"],
                    "patch": [{"op": "replace", "path": "/tokens/radii/lg", "value": "13px"}],
                },
            ),
            ("DELETE", f"/api/v1/projects/{project_id}", None),
            (
                "POST",
                "/api/v1/presets",
                {
                    "name": "Нельзя",
                    "tags": ["x"],
                    "content": base_spec.model_dump(mode="json"),
                },
            ),
            ("POST", f"/api/v1/projects/{project_id}/exports", None),
        ]
        for method, path, payload in denied:
            response = await viewer.client.request(
                method, path, json=payload, headers=viewer_headers
            )
            assert response.status_code == 403, (method, path, response.status_code)

        editor = await add_member(app, owner, role="editor")
        editor_project = await editor.client.post(
            "/api/v1/projects",
            json={"name": "Проект редактора"},
            headers=editor.headers(),
        )
        assert editor_project.status_code == 201
        editor_patch = await editor.client.patch(
            f"/api/v1/projects/{project_id}/spec",
            json={
                "version": spec_data["version"],
                "patch": [{"op": "replace", "path": "/tokens/radii/lg", "value": "14px"}],
            },
            headers=editor.headers(),
        )
        assert editor_patch.status_code == 200


async def test_delete_project_removes_reference_artifact_and_export_files(
    tmp_path: Path,
) -> None:
    async with pipeline_app(tmp_path, llm_handler(valid_payload())) as (app, _):
        account = await new_account(app)
        first = await create_project(account, name="Первый")
        second = await create_project(account, name="Второй")
        first_id = first["id"]
        second_id = second["id"]
        first_reference = await account.client.post(
            f"/api/v1/projects/{first_id}/references",
            files=[("files", ("ref.png", png_bytes(), "image/png"))],
            headers=account.headers(),
        )
        assert first_reference.status_code == 201
        second_reference = await account.client.post(
            f"/api/v1/projects/{second_id}/references",
            files=[("files", ("ref.png", png_bytes(), "image/png"))],
            headers=account.headers(),
        )
        assert second_reference.status_code == 201
        started = await account.client.post(
            f"/api/v1/projects/{first_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        run_id = started.json()["data"]["id"]
        done = await wait_run(account, first_id, run_id, {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        built = await account.client.post(
            f"/api/v1/projects/{first_id}/exports", headers=account.headers()
        )
        assert built.status_code == 201, built.text
        storage_root = tmp_path / "storage"
        before = {path for path in storage_root.rglob("*") if path.is_file()}
        assert any(path.as_posix().endswith(".zip") for path in before)
        assert any(f"/runs/{run_id}/artifacts/" in path.as_posix() for path in before)
        deleted = await account.client.delete(
            f"/api/v1/projects/{first_id}", headers=account.headers()
        )
        assert deleted.status_code == 204
        after = {path for path in storage_root.rglob("*") if path.is_file()}
        assert after
        assert all(
            path.is_relative_to(storage_root / "workspaces" / str(account.workspace_id))
            and f"/projects/{second_id}/references/" in path.as_posix()
            for path in after
        )
        deleted_second = await account.client.delete(
            f"/api/v1/projects/{second_id}", headers=account.headers()
        )
        assert deleted_second.status_code == 204
        remaining = [path for path in storage_root.rglob("*") if path.is_file()]
        assert remaining == []


async def test_pipeline_injection_and_storage_paths(tmp_path: Path) -> None:
    async with pipeline_app(tmp_path, llm_handler(valid_payload())) as (app, _):
        account = await new_account(app)
        injected_name = "Проект'; DROP TABLE project; --"
        created = await account.client.post(
            "/api/v1/projects",
            json={"name": injected_name},
            headers=account.headers(),
        )
        assert created.status_code == 201, created.text
        project = created.json()["data"]
        assert project["name"] == injected_name
        listed = await account.client.get("/api/v1/projects", headers=account.headers())
        assert listed.status_code == 200
        assert listed.json()["data"]["data"][0]["name"] == injected_name

        search = await account.client.get(
            "/api/v1/presets",
            params={"search": "' OR 1=1 --", "tags": ["' OR 1=1 --"]},
            headers=account.headers(),
        )
        assert search.status_code == 200
        assert search.json()["data"]["data"] == []

        uploaded = await account.client.post(
            f"/api/v1/projects/{project['id']}/references",
            files=[("files", ("../../evil.png", png_bytes(), "image/png"))],
            headers=account.headers(),
        )
        assert uploaded.status_code == 201, uploaded.text
        assert uploaded.json()["data"]["data"][0]["filename"] == "evil.png"
        storage_root = tmp_path / "storage"
        stored_files = [path for path in storage_root.rglob("*") if path.is_file()]
        assert stored_files
        workspace_root = storage_root / "workspaces" / str(account.workspace_id)
        assert all(path.is_relative_to(workspace_root) for path in stored_files)
        assert not (storage_root / "evil.png").exists()
        assert not (tmp_path / "evil.png").exists()
