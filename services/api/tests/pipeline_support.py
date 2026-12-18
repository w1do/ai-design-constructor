import asyncio
import contextlib
import copy
from collections.abc import AsyncIterator, Callable
from io import BytesIO
from typing import Any

import httpx
from app.core.contracts import LlmPort
from app.modules.pipeline.llm import LlmClient
from fastapi import FastAPI
from PIL import Image
from support import Account, build_settings, create_account, running_app
from uiforge_design_system import PresetCatalog

PIPELINE_MODULES = ["identity", "workspaces", "audit", "pipeline", "presets", "export"]
LLM_BASE_URL = "https://llm.example.test/v1"


async def fake_resolver(host: str, port: int | None = None) -> list[str]:
    return ["93.184.216.34"]


def png_bytes(
    color: tuple[int, int, int] = (20, 20, 30), size: tuple[int, int] = (16, 16)
) -> bytes:
    buffer = BytesIO()
    image = Image.new("RGB", size, color)
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def chat_completion(
    text: str, *, finish_reason: str | None = None, reasoning: str | None = None
) -> dict[str, Any]:
    message: dict[str, Any] = {"content": text}
    if reasoning is not None:
        message["reasoning_content"] = reasoning
    choice: dict[str, Any] = {"message": message}
    if finish_reason is not None:
        choice["finish_reason"] = finish_reason
    return {"choices": [choice]}


def openspec_payload(
    spec: dict[str, Any] | None = None,
    conflicts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if spec is None:
        catalog = PresetCatalog.load_default()
        preset = catalog.find_by_name("SaaS Modern")
        assert preset is not None
        spec = preset.model_dump(mode="json")
    spec = copy.deepcopy(spec)
    colors = spec["tokens"]["colors"]["dark"]
    components = spec["components"]
    return {
        "visual": {
            "summary": "Тёмный минимализм с фиолетовыми акцентами.",
            "palette": [colors["background"], colors["primary"], colors["text_primary"]],
            "typography": "Контрастные заголовки и спокойный основной текст.",
            "shapes": "Скругления 12–16px, тонкие границы.",
            "density": "comfortable",
            "animations": ["fade-in", "slide-up"],
        },
        "components": [
            {
                "name": component["name"],
                "purpose": component["description"],
                "variants": component["variants"],
                "states": component["states"],
                "accessibility": component["a11y"]["keyboard"],
            }
            for component in components
        ],
        "behavior": [
            {
                "component": component["name"],
                "summary": component["a11y"]["keyboard"],
                "states": component["states"],
            }
            for component in components
        ],
        "accessibility": {
            "min_contrast": spec["accessibility"]["min_contrast"],
            "focus_visible": True,
            "reduced_motion": True,
            "requirements": ["Контраст не ниже 4.5", "Видимый focus-visible"],
        },
        "page_composition": {
            "sections": copy.deepcopy(spec["page_composition"]["sections"]),
            "rules": copy.deepcopy(spec["page_composition"]["rules"]),
        },
        "conflicts": conflicts or [],
        "json_spec": spec,
    }


def unused_llm_handler(request: httpx.Request) -> httpx.Response:
    raise AssertionError("LLM не должна вызываться")


def llm_handler(
    text: str | Callable[[], str], status_code: int = 200
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        content = text() if callable(text) else text
        if status_code != 200:
            return httpx.Response(status_code, json={"error": "fail"})
        return httpx.Response(200, json=chat_completion(content))

    return handler


@contextlib.asynccontextmanager
async def pipeline_app(
    tmp_path: Any,
    handler: Callable[[httpx.Request], httpx.Response],
    extra_ports: dict[type[Any], object] | None = None,
    **settings_overrides: Any,
) -> AsyncIterator[tuple[FastAPI, Any]]:
    llm_api_key = settings_overrides.pop("llm_api_key", "test-key")
    database_url = settings_overrides.pop(
        "database_url", f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    )
    settings = build_settings(
        enabled_modules=PIPELINE_MODULES,
        database_url=database_url,
        llm_api_key=llm_api_key,
        llm_base_url=settings_overrides.pop("llm_base_url", LLM_BASE_URL),
        llm_trusted_hosts=settings_overrides.pop("llm_trusted_hosts", None),
        llm_max_attempts=settings_overrides.pop("llm_max_attempts", 1),
        llm_backoff_seconds=0.0,
        storage_root=str(tmp_path / "storage"),
        worker_interval_seconds=settings_overrides.pop("worker_interval_seconds", 0.05),
        **settings_overrides,
    )
    llm = LlmClient(
        settings.llm,
        transport=httpx.MockTransport(handler),
        resolver=fake_resolver,
    )
    ports: dict[type[Any], object] = {LlmPort: llm}
    if extra_ports:
        ports.update(extra_ports)
    async with running_app(settings, port_overrides=ports) as app:
        yield app, settings


async def new_account(app: FastAPI) -> Account:
    return await create_account(app)


async def create_project(account: Account, name: str = "Проект") -> dict[str, Any]:
    response = await account.client.post(
        "/api/v1/projects",
        json={"name": name},
        headers=account.headers(),
    )
    assert response.status_code == 201, response.text
    data: dict[str, Any] = response.json()["data"]
    return data


async def wait_run(
    account: Account,
    project_id: str,
    run_id: str,
    statuses: set[str],
    timeout_seconds: float = 8.0,
) -> dict[str, Any]:
    deadline = asyncio.get_running_loop().time() + timeout_seconds
    last: dict[str, Any] = {}
    while asyncio.get_running_loop().time() < deadline:
        response = await account.client.get(
            f"/api/v1/projects/{project_id}/generations/{run_id}",
            headers=account.headers(),
        )
        assert response.status_code == 200, response.text
        payload: dict[str, Any] = response.json()["data"]
        last = payload
        if last["status"] in statuses:
            return last
        await asyncio.sleep(0.05)
    raise AssertionError(f"Генерация не дошла до {statuses}: {last}")
