import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest
from app.core.safe_http import SafeHttpResponse
from app.core.settings import MediaAssetsSettings, Settings
from app.modules.pipeline.assets.client import (
    MediaAssetsClient,
    MediaAssetsDisabledError,
    MediaAssetsQuotaError,
    MediaAssetsUnavailableError,
)
from app.modules.pipeline.assets.selector import fetch_assets_for_components
from pydantic import SecretStr, ValidationError


@dataclass
class FakeToolResult:
    content: list[Any] = field(default_factory=list)
    structuredContent: Any = None
    isError: bool = False


class FakeSession:
    def __init__(self, results: list[Any]) -> None:
        self.results = results
        self.calls: list[tuple[str, dict[str, Any] | None]] = []
        self.initialized = False

    async def initialize(self) -> None:
        self.initialized = True

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        self.calls.append((name, arguments))
        item = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(item, BaseException):
            raise item
        return item


def opener_for(session: FakeSession) -> Any:
    @asynccontextmanager
    async def opener() -> AsyncIterator[FakeSession]:
        yield session

    return opener


def settings(**overrides: Any) -> MediaAssetsSettings:
    values: dict[str, Any] = {
        "mcp_url": "https://mcp.example.test/mcp",
        "mcp_token": SecretStr("mcp-secret-token"),
        "timeout_s": 2.0,
        "max_requests_per_kit": 5,
    }
    values.update(overrides)
    return MediaAssetsSettings(**values)


async def test_search_parses_structured_content() -> None:
    session = FakeSession(
        [
            FakeToolResult(
                structuredContent={
                    "items": [
                        {
                            "id": "icon-check",
                            "url": "https://cdn.example.test/check.svg",
                            "kind": "icon",
                            "object_key": "assets/icons/check.svg",
                            "metadata": {
                                "alt": "Галочка",
                                "title": "Check",
                                "object_key": "assets/icons/check.svg",
                            },
                        }
                    ]
                }
            )
        ]
    )
    client = MediaAssetsClient(settings(), session_opener=opener_for(session))
    candidates = await client.search("status check", kind="icon")
    assert session.initialized is True
    assert session.calls == [
        ("assets_search", {"query": "status check", "limit": 8, "kind": "icon"})
    ]
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.id == "icon-check"
    assert candidate.url == "https://cdn.example.test/check.svg"
    assert candidate.kind == "icon"
    assert candidate.alt == "Галочка"
    assert candidate.object_key == "assets/icons/check.svg"


async def test_search_parses_json_text_content() -> None:
    payload = {
        "data": {
            "results": [
                {
                    "objectKey": "assets/hero.svg",
                    "publicUrl": "https://cdn.example.test/hero.svg",
                    "metadata": {"description": "Hero illustration", "type": "illustration"},
                }
            ]
        }
    }
    session = FakeSession(
        [
            FakeToolResult(
                content=[SimpleNamespace(type="text", text=json.dumps(payload))],
            )
        ]
    )
    client = MediaAssetsClient(settings(), session_opener=opener_for(session))
    candidates = await client.search("cards hero", kind="illustration")
    assert len(candidates) == 1
    assert candidates[0].id == "assets/hero.svg"
    assert candidates[0].url == "https://cdn.example.test/hero.svg"
    assert candidates[0].kind == "illustration"
    assert candidates[0].alt == "Hero illustration"


async def test_search_tolerates_malformed_payload_and_skips_items_without_url() -> None:
    session = FakeSession(
        [
            FakeToolResult(content=[SimpleNamespace(type="text", text="not-json")]),
            FakeToolResult(
                structuredContent={
                    "items": [
                        {"id": "no-url", "metadata": {"alt": "broken"}},
                        {"url": "https://cdn.example.test/ok.png"},
                    ]
                }
            ),
        ]
    )
    client = MediaAssetsClient(settings(), session_opener=opener_for(session))
    assert await client.search("empty payload") == []
    candidates = await client.search("one valid")
    assert [candidate.url for candidate in candidates] == ["https://cdn.example.test/ok.png"]
    assert candidates[0].id == "https://cdn.example.test/ok.png"
    assert candidates[0].alt == "one valid"


async def test_search_tool_error_is_unavailable() -> None:
    session = FakeSession([FakeToolResult(isError=True, content=[SimpleNamespace(text="{}")])])
    client = MediaAssetsClient(settings(), session_opener=opener_for(session))
    with pytest.raises(MediaAssetsUnavailableError):
        await client.search("broken tool")


async def test_search_connection_error_and_timeout_are_unavailable() -> None:
    session = FakeSession([TimeoutError("timeout")])
    client = MediaAssetsClient(settings(), session_opener=opener_for(session))
    with pytest.raises(MediaAssetsUnavailableError):
        await client.search("timeout query")
    failing = FakeSession([RuntimeError("connection refused")])
    client = MediaAssetsClient(settings(), session_opener=opener_for(failing))
    with pytest.raises(MediaAssetsUnavailableError):
        await client.search("connection error")


async def test_search_respects_timeout() -> None:
    class SlowSession(FakeSession):
        async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
            await asyncio.sleep(1)
            return FakeToolResult()

    session = SlowSession([])
    client = MediaAssetsClient(settings(timeout_s=0.5), session_opener=opener_for(session))
    with pytest.raises(MediaAssetsUnavailableError):
        await client.search("slow query")


async def test_search_disabled_or_unconfigured() -> None:
    session = FakeSession([])
    disabled = MediaAssetsClient(settings(enabled=False), session_opener=opener_for(session))
    with pytest.raises(MediaAssetsDisabledError):
        await disabled.search("anything")
    unconfigured = MediaAssetsClient(settings(mcp_url=""), session_opener=opener_for(session))
    with pytest.raises(MediaAssetsDisabledError):
        await unconfigured.search("anything")
    assert session.calls == []


async def test_search_quota_and_cache() -> None:
    result = FakeToolResult(
        structuredContent={"items": [{"url": "https://cdn.example.test/icon.svg", "kind": "icon"}]}
    )
    session = FakeSession([result])
    client = MediaAssetsClient(settings(max_requests_per_kit=2), session_opener=opener_for(session))
    first = await client.search("status check", kind="icon")
    cached = await client.search("status check", kind="icon")
    assert cached == first
    assert client.requests_used == 1
    await client.search("status check")
    assert client.requests_used == 2
    with pytest.raises(MediaAssetsQuotaError):
        await client.search("another query")
    assert len(session.calls) == 2
    client.reset_kit_quota()
    assert client.requests_used == 0
    await client.search("another query")
    assert client.requests_used == 1


async def test_search_cache_separates_request_parameters() -> None:
    result = FakeToolResult(
        structuredContent={"items": [{"url": "https://cdn.example.test/icon.svg", "kind": "icon"}]}
    )
    session = FakeSession([result])
    client = MediaAssetsClient(
        settings(max_requests_per_kit=10),
        session_opener=opener_for(session),
    )
    await client.search("check", kind="icon")
    await client.search("check", kind="icon", limit=4)
    await client.search("check", kind="icon", style="line")
    await client.search("check", kind="icon", mask_ready=True)
    await client.search("check", kind="icon")
    assert client.requests_used == 4
    assert len(session.calls) == 4


def test_media_assets_settings_validation_and_secret_masking() -> None:
    parsed = MediaAssetsSettings(
        mcp_url=" https://mcp.example.test/mcp ",
        mcp_token="",
        trusted_hosts=[" CDN.Example.Test ", "cdn.example.test"],
    )
    assert parsed.mcp_url == "https://mcp.example.test/mcp"
    assert parsed.mcp_token is None
    assert parsed.trusted_hosts == ["cdn.example.test"]
    assert MediaAssetsSettings().max_requests_per_kit == 40
    assert MediaAssetsSettings().timeout_s == 20.0
    with pytest.raises(ValidationError):
        MediaAssetsSettings(mcp_url="ftp://mcp.example.test")
    with pytest.raises(ValidationError):
        MediaAssetsSettings(timeout_s=0.1)
    settings_with_secret = Settings(
        _env_file=None,
        media_assets=MediaAssetsSettings(
            mcp_url="https://mcp.example.test/mcp",
            mcp_token=SecretStr("very-secret-mcp-token"),
        ),
    )
    dumped = json.dumps(settings_with_secret.safe_dump())
    assert "very-secret-mcp-token" not in dumped
    assert "very-secret-mcp-token" not in repr(settings_with_secret)


REAL_GROUPED_PAYLOAD = [
    {
        "count": 3,
        "results": [
            {
                "key": "icons/letras/SVG/Gift Box.svg",
                "object_key": "assets/icons/letras/SVG/Gift Box.svg",
                "url": (
                    "https://n8n.w1do.ru/webhook/assets-file?"
                    "object_key=assets%2Ficons%2Fletras%2FSVG%2FGift%20Box.svg"
                ),
                "name": "Gift Box",
                "kind": "icon",
                "style": "duotone-violet",
                "set": "letras",
                "mask_ready": False,
                "score": 0.733,
            }
        ],
    }
]


async def test_search_parses_real_grouped_json_text() -> None:
    session = FakeSession(
        [
            FakeToolResult(
                content=[SimpleNamespace(type="text", text=json.dumps(REAL_GROUPED_PAYLOAD))],
            )
        ]
    )
    client = MediaAssetsClient(settings(), session_opener=opener_for(session))
    candidates = await client.search("gift box", kind="icon", limit=3)
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.id == "assets/icons/letras/SVG/Gift Box.svg"
    assert candidate.object_key == "assets/icons/letras/SVG/Gift Box.svg"
    assert candidate.url.startswith("https://n8n.w1do.ru/webhook/assets-file?")
    assert candidate.kind == "icon"
    assert candidate.alt == "Gift Box"


async def test_real_grouped_format_resolves_media_assets() -> None:
    session = FakeSession(
        [
            FakeToolResult(
                content=[SimpleNamespace(type="text", text=json.dumps(REAL_GROUPED_PAYLOAD))],
            )
        ]
    )
    client = MediaAssetsClient(settings(), session_opener=opener_for(session))

    class Fetcher:
        async def __call__(self, method: str, url: str) -> SafeHttpResponse:
            return SafeHttpResponse(
                url=url,
                status_code=200,
                headers={"content-type": "image/svg+xml"},
                content=b"",
            )

    bundle = await fetch_assets_for_components(
        ["Badge"],
        client,
        fetcher=Fetcher(),
        trusted_hosts=["n8n.w1do.ru"],
    )
    assert bundle.report.resolved > 0
    assert bundle.report.degraded == []
    assert bundle.components["Badge"][0].source == "media-assets"
    assert bundle.components["Badge"][0].url.startswith("https://n8n.w1do.ru/")


async def test_search_reinitializes_session_once_on_session_not_found() -> None:
    class CountingSession(FakeSession):
        def __init__(self, results: list[Any]) -> None:
            super().__init__(results)
            self.initializations = 0

        async def initialize(self) -> None:
            self.initializations += 1
            self.initialized = True

    success = FakeToolResult(
        content=[
            SimpleNamespace(
                type="text",
                text=json.dumps(
                    [
                        {
                            "count": 1,
                            "results": [
                                {
                                    "object_key": "assets/icons/ok.svg",
                                    "url": "https://cdn.example.test/ok.svg",
                                    "name": "Ok",
                                    "kind": "icon",
                                }
                            ],
                        }
                    ]
                ),
            )
        ]
    )
    session = CountingSession(
        [
            FakeToolResult(
                isError=True,
                content=[SimpleNamespace(type="text", text="Session not found")],
            ),
            success,
        ]
    )
    client = MediaAssetsClient(settings(), session_opener=opener_for(session))
    candidates = await client.search("ok icon", kind="icon")
    assert session.initializations == 2
    assert [candidate.url for candidate in candidates] == ["https://cdn.example.test/ok.svg"]
