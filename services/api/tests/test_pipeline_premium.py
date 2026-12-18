import asyncio
import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from app.core.safe_http import SafeHttpResponse
from app.modules.pipeline import premium
from app.modules.pipeline.assets import (
    AssetBundle,
    AssetCandidate,
    AssetResult,
    AssetsReport,
    AssetsSearchClient,
    MediaAssetsUnavailableError,
)
from pipeline_support import (
    chat_completion,
    create_project,
    new_account,
    openspec_payload,
    pipeline_app,
    wait_run,
)
from uiforge_design_system import AssetRef, ComponentVisual, validate_spec


class FakeAssetsClient:
    def __init__(self, *, fail: bool = False, delay: float = 0.0) -> None:
        self.fail = fail
        self.delay = delay
        self.queries: list[tuple[str, str]] = []

    async def search(
        self,
        query: str,
        *,
        kind: str = "",
        limit: int = 8,
        style: str = "",
        mask_ready: bool = False,
    ) -> list[AssetCandidate]:
        self.queries.append((query, kind))
        if self.delay and len(self.queries) == 1:
            await asyncio.sleep(self.delay)
        if self.fail:
            raise MediaAssetsUnavailableError("MCP media assets недоступен")
        return [
            AssetCandidate(
                id=f"asset-{len(self.queries)}",
                url=f"https://cdn.example.test/{kind or 'asset'}.svg",
                kind=kind,
                alt=f"{query} alt",
            )
        ]


def failing_payload() -> dict[str, Any]:
    payload = openspec_payload()
    for component in payload["json_spec"]["components"]:
        component["assets"] = []
        component.pop("visual", None)
        component["states"] = ["hover", "focus", "disabled", "loading", "error"]
    return payload


def passing_payload() -> dict[str, Any]:
    payload = openspec_payload()
    components = payload["json_spec"]["components"]
    for component in components:
        component["states"] = [
            "hover",
            "active",
            "focus",
            "disabled",
            "loading",
            "error",
        ]
        component["visual"] = {
            "icon": {
                "id": "llm-icon",
                "source": "builtin",
                "type": "icon",
                "alt": "Иконка",
            },
            "background": "linear-gradient(135deg, #713CFF, #A855F7)",
            "shadow": "0 8px 24px rgba(0, 0, 0, 0.4)",
            "animation": "fade-in",
        }
    for item in payload["components"]:
        item["states"] = [
            "hover",
            "active",
            "focus",
            "disabled",
            "loading",
            "error",
        ]
    for item in payload["behavior"]:
        item["states"] = [
            "hover",
            "active",
            "focus",
            "disabled",
            "loading",
            "error",
        ]
    return payload


def all_components_sections_payload() -> dict[str, Any]:
    payload = failing_payload()
    components = payload["json_spec"]["components"]
    sections = [
        {
            "id": f"section-{component['name'].lower()}",
            "title": component["name"],
            "component": component["name"],
            "variant": component["variants"][0],
            "order": index,
            "purpose": component["description"],
        }
        for index, component in enumerate(components)
    ]
    payload["json_spec"]["page_composition"]["sections"] = copy.deepcopy(sections)
    payload["page_composition"]["sections"] = sections
    return payload


def fake_http(monkeypatch: pytest.MonkeyPatch) -> None:
    async def safe_http_request(method: str, url: str, **kwargs: Any) -> SafeHttpResponse:
        return SafeHttpResponse(
            url=url,
            status_code=200,
            headers={"content-type": "image/svg+xml"},
            content=b"",
        )

    monkeypatch.setattr("app.modules.pipeline.assets.validate.safe_http_request", safe_http_request)


def json_handler(text: str) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=chat_completion(text))

    return handler


async def start_generation(account: Any, project_id: str) -> dict[str, Any]:
    response = await account.client.post(
        f"/api/v1/projects/{project_id}/generations",
        data={"prompt": "Сделай тёмный SaaS"},
        headers=account.headers(),
    )
    assert response.status_code == 202, response.text
    return dict(response.json()["data"])


async def test_generation_full_run_with_assets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_http(monkeypatch)
    client = FakeAssetsClient()
    text = json.dumps(failing_payload(), ensure_ascii=False)
    async with pipeline_app(
        tmp_path,
        json_handler(text),
        extra_ports={AssetsSearchClient: client},
        pipeline_settings={"checklist_max_iterations": 0},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        run = await start_generation(account, project_id)
        done = await wait_run(account, project_id, run["id"], {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        assert done["stage"] == "generate_components"
        assets_report = done["assets_report"]
        assert assets_report["mcp_available"] is True
        assert assets_report["requested"] > 0
        assert assets_report["resolved"] == assets_report["requested"]
        assert assets_report["degraded"] == []
        checklist_report = done["checklist_report"]
        assert checklist_report["components"]
        assert checklist_report["passed"] is True
        assert checklist_report["score"] == 1.0
        assert all(not item["needs_manual_work"] for item in checklist_report["components"])
        assert all(not item["defects"] for item in checklist_report["components"])
        assert checklist_report["autofixed"]
        assert {"component", "check", "action"} <= set(checklist_report["autofixed"][0])
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        content = spec.json()["data"]["content"]
        by_name = {item["name"]: item for item in content["components"]}
        assert by_name["Button"]["assets"]
        assert by_name["Button"]["assets"][0]["source"] == "media-assets"
        assert by_name["Button"]["visual"]["icon"]["type"] == "icon"
        assert by_name["Navbar"]["visual"]["background"] is not None


async def test_generation_with_all_components_in_page_composition_succeeds(
    tmp_path: Path,
) -> None:
    payload = all_components_sections_payload()
    assert len(payload["json_spec"]["components"]) == 20
    text = json.dumps(payload, ensure_ascii=False)
    async with pipeline_app(
        tmp_path,
        json_handler(text),
        pipeline_settings={"checklist_max_iterations": 0},
        media_assets_settings={"enabled": False},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        run = await start_generation(account, project_id)
        done = await wait_run(account, project_id, run["id"], {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded", done
        assert done["error_code"] is None
        assert done["stage"] == "generate_components"
        assert done["assets_report"]["mcp_available"] is False
        assert done["assets_report"]["degraded"]


async def test_generation_mcp_unavailable_falls_back_with_degradation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_http(monkeypatch)
    text = json.dumps(failing_payload(), ensure_ascii=False)
    async with pipeline_app(
        tmp_path,
        json_handler(text),
        extra_ports={AssetsSearchClient: FakeAssetsClient(fail=True)},
        pipeline_settings={"checklist_max_iterations": 0},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        run = await start_generation(account, project_id)
        done = await wait_run(account, project_id, run["id"], {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        report = done["assets_report"]
        assert report["mcp_available"] is False
        assert report["resolved"] == 0
        assert report["degraded"]
        assert {item["reason"] for item in report["degraded"]} == {"mcp_unavailable"}
        assert all(item["fallback"].startswith("fallback:") for item in report["degraded"])
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        components = spec.json()["data"]["content"]["components"]
        assert all(item["assets"] for item in components)
        assert all(item["assets"][0]["source"] == "fallback" for item in components)
        by_name = {item["name"]: item for item in components}
        assert by_name["Button"]["visual"]["icon"] is not None
        assert by_name["Navbar"]["visual"]["background"] is not None


async def test_generation_with_media_assets_disabled_records_degradation(
    tmp_path: Path,
) -> None:
    text = json.dumps(failing_payload(), ensure_ascii=False)
    async with pipeline_app(
        tmp_path,
        json_handler(text),
        pipeline_settings={"checklist_max_iterations": 0},
        media_assets_settings={"enabled": False},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        run = await start_generation(account, project_id)
        done = await wait_run(account, project_id, run["id"], {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        report = done["assets_report"]
        assert report["mcp_available"] is False
        assert {item["reason"] for item in report["degraded"]} == {"mcp_disabled"}


async def test_checklist_autofix_passes_without_llm_regeneration(tmp_path: Path) -> None:
    calls: list[str] = []
    initial = json.dumps(failing_payload(), ensure_ascii=False)

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        user_content = body["messages"][-1]["content"]
        calls.append(user_content)
        return httpx.Response(200, json=chat_completion(initial))

    async with pipeline_app(
        tmp_path,
        handler,
        pipeline_settings={"checklist_max_iterations": 2},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        run = await start_generation(account, project_id)
        done = await wait_run(account, project_id, run["id"], {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        report = done["checklist_report"]
        assert report["passed"] is True
        assert report["score"] == 1.0
        assert all(not item["needs_manual_work"] for item in report["components"])
        assert report["autofixed"]
        assert any(
            item["component"] == "Button"
            and item["check"] == "states"
            and "active" in item["action"]
            for item in report["autofixed"]
        )
    assert len(calls) == 1
    assert "Дефекты авточек-листа" not in calls[0]


async def test_checklist_iteration_limit_marks_needs_manual_work(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(premium, "autofix_spec_actions", lambda spec: (spec, []))
    calls: list[str] = []
    text = json.dumps(failing_payload(), ensure_ascii=False)

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body["messages"][-1]["content"])
        return httpx.Response(200, json=chat_completion(text))

    async with pipeline_app(
        tmp_path,
        handler,
        pipeline_settings={"checklist_max_iterations": 1},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        run = await start_generation(account, project_id)
        done = await wait_run(account, project_id, run["id"], {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        report = done["checklist_report"]
        assert report["passed"] is False
        assert report["components"]
        for item in report["components"]:
            assert item["needs_manual_work"] is (not item["passed"])
    assert len(calls) == 2


async def test_generation_stage_order_fetches_assets_before_components(
    tmp_path: Path,
) -> None:
    client = FakeAssetsClient(fail=True, delay=0.15)
    text = json.dumps(failing_payload(), ensure_ascii=False)
    async with pipeline_app(
        tmp_path,
        json_handler(text),
        extra_ports={AssetsSearchClient: client},
        pipeline_settings={"checklist_max_iterations": 0},
        worker_interval_seconds=0.05,
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        run = await start_generation(account, project_id)
        seen: list[str] = []
        deadline = asyncio.get_running_loop().time() + 8.0
        done: dict[str, Any] = {}
        while asyncio.get_running_loop().time() < deadline:
            response = await account.client.get(
                f"/api/v1/projects/{project_id}/generations/{run['id']}",
                headers=account.headers(),
            )
            assert response.status_code == 200
            done = response.json()["data"]
            stage = done.get("stage")
            if isinstance(stage, str) and (not seen or seen[-1] != stage):
                seen.append(stage)
            if done["status"] in {"succeeded", "partial", "failed"}:
                break
            await asyncio.sleep(0.01)
        assert done["status"] == "succeeded"
        if not seen or seen[-1] != "generate_components":
            seen.append("generate_components")
        assert "fetch_assets" in seen
        assert seen.index("fetch_assets") < seen.index("generate_components")


async def test_generation_run_response_has_report_fields_for_new_runs(
    tmp_path: Path,
) -> None:
    text = json.dumps(failing_payload(), ensure_ascii=False)
    async with pipeline_app(
        tmp_path,
        json_handler(text),
        pipeline_settings={"checklist_max_iterations": 0},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        started = await account.client.post(
            f"/api/v1/projects/{project_id}/generations",
            data={"prompt": "Сделай SaaS"},
            headers=account.headers(),
        )
        payload = started.json()["data"]
        assert "assets_report" in payload
        assert "checklist_report" in payload
        assert payload["assets_report"] is None
        assert payload["checklist_report"] is None
        done = await wait_run(
            account, project_id, payload["id"], {"succeeded", "partial", "failed"}
        )
        assert done["status"] == "succeeded"
        assert done["assets_report"] is not None
        assert done["checklist_report"] is not None


def test_apply_assets_removes_unverified_llm_assets() -> None:
    payload = failing_payload()
    validated = validate_spec(payload["json_spec"])
    assert validated.spec is not None
    spec = validated.spec
    allowed_url = "https://n8n.w1do.ru/webhook/assets-file?object_key=assets%2Ficons%2Fok.svg"
    allowed_id = "assets/icons/ok.svg"
    fake_ref = AssetRef(
        id="fake-icon",
        url="https://media.uiforge.app/icons/arrow-right.svg",
        source="media-assets",
        type="icon",
        alt="Выдуманная иконка",
    )
    allowed_ref = AssetRef(
        id=allowed_id,
        url=allowed_url,
        source="media-assets",
        type="icon",
        alt="Реальная иконка",
    )
    components = []
    for component in spec.components:
        updates: dict[str, Any] = {}
        if component.name == "Button":
            updates["assets"] = [*component.assets, fake_ref, allowed_ref]
            updates["visual"] = ComponentVisual(
                icon=fake_ref,
                background="https://media.uiforge.app/backgrounds/card.png",
            )
        elif component.name == "Badge":
            updates["assets"] = [*component.assets, fake_ref]
            updates["visual"] = ComponentVisual(icon=allowed_ref)
        else:
            updates["assets"] = []
        components.append(component.model_copy(update=updates))
    spec = spec.model_copy(update={"components": components})
    bundle = AssetBundle(
        components={
            "Button": [
                AssetResult(
                    id=allowed_id,
                    url=allowed_url,
                    source="media-assets",
                    type="icon",
                    alt="Реальная иконка",
                )
            ],
            "Badge": [
                AssetResult(
                    id="fallback:icon:check",
                    url="data:image/svg+xml;utf8,check",
                    source="fallback",
                    type="icon",
                    alt="Фолбэк",
                    fallback_reason="mcp_unavailable",
                )
            ],
        },
        report=AssetsReport(requested=2, resolved=1, mcp_available=True),
    )
    result = premium.apply_assets(spec, bundle)
    by_name = {component.name: component for component in result.components}
    button = by_name["Button"]
    assert [asset.id for asset in button.assets] == [allowed_id]
    assert button.visual is not None
    assert button.visual.icon is None or button.visual.icon.url == allowed_url
    assert button.visual.background is None or button.visual.background != (
        "https://media.uiforge.app/backgrounds/card.png"
    )
    badge = by_name["Badge"]
    assert all(
        asset.url != "https://media.uiforge.app/icons/arrow-right.svg" for asset in badge.assets
    )
    reasons = {(item.component, item.reason) for item in bundle.report.degraded}
    assert ("Button", "unverified_llm_asset") in reasons
    assert ("Badge", "unverified_llm_asset") in reasons
    assert all(
        "media.uiforge.app" not in (asset.url or "")
        for component in result.components
        for asset in component.assets
    )


async def test_generation_drops_unverified_llm_media_assets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_http(monkeypatch)
    payload = failing_payload()
    for component in payload["json_spec"]["components"]:
        if component["name"] == "Button":
            component["assets"] = [
                {
                    "id": "fake-icon",
                    "url": "https://media.uiforge.app/icons/arrow-right.svg",
                    "source": "media-assets",
                    "type": "icon",
                    "alt": "Выдуманная иконка",
                }
            ]
            component["visual"] = {
                "icon": {
                    "id": "fake-visual-icon",
                    "url": "https://media.uiforge.app/icons/arrow-right.svg",
                    "source": "media-assets",
                    "type": "icon",
                    "alt": "Выдуманная иконка",
                },
                "background": "https://media.uiforge.app/backgrounds/card.png",
            }
    text = json.dumps(payload, ensure_ascii=False)
    async with pipeline_app(
        tmp_path,
        json_handler(text),
        extra_ports={AssetsSearchClient: FakeAssetsClient()},
        pipeline_settings={"checklist_max_iterations": 0},
    ) as (app, _):
        account = await new_account(app)
        project = await create_project(account)
        project_id = project["id"]
        run = await start_generation(account, project_id)
        done = await wait_run(account, project_id, run["id"], {"succeeded", "partial", "failed"})
        assert done["status"] == "succeeded"
        reasons = {item["reason"] for item in done["assets_report"]["degraded"]}
        assert "unverified_llm_asset" in reasons
        spec = await account.client.get(
            f"/api/v1/projects/{project_id}/spec", headers=account.headers()
        )
        components = spec.json()["data"]["content"]["components"]
        assert all(
            "media.uiforge.app" not in json.dumps(component, ensure_ascii=False)
            for component in components
        )
        button = next(item for item in components if item["name"] == "Button")
        assert all(asset["id"] != "fake-icon" for asset in button["assets"])
        assert (
            button["visual"]["icon"] is None
            or (button["visual"]["icon"]["url"] or "")
            != "https://media.uiforge.app/icons/arrow-right.svg"
        )
        assert button["visual"]["background"] != "https://media.uiforge.app/backgrounds/card.png"
