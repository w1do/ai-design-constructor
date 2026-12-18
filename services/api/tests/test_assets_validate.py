import pytest
from app.core.safe_http import SafeHttpResponse
from app.modules.pipeline.assets.client import (
    AssetCandidate,
    AssetRequest,
    MediaAssetsQuotaError,
    MediaAssetsUnavailableError,
)
from app.modules.pipeline.assets.fallback import AssetType
from app.modules.pipeline.assets.validate import (
    resolve_asset,
    validate_asset_url,
)


class AnyResponse:
    def __init__(
        self,
        status_code: int = 200,
        content_type: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.headers = {"content-type": content_type} if content_type else {}


class FakeFetcher:
    def __init__(self, responses: dict[str, list[AnyResponse | BaseException]]) -> None:
        self.responses = {key: list(value) for key, value in responses.items()}
        self.calls: list[tuple[str, str]] = []

    async def __call__(self, method: str, url: str) -> SafeHttpResponse:
        self.calls.append((method, url))
        queue = self.responses.get(method, [])
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, BaseException):
            raise item
        return SafeHttpResponse(
            url=url,
            status_code=item.status_code,
            headers=item.headers,
            content=b"",
        )


def response(status_code: int = 200, content_type: str | None = None) -> AnyResponse:
    return AnyResponse(status_code, content_type)


class FakeClient:
    def __init__(self, batches: list[list[AssetCandidate] | BaseException]) -> None:
        self.batches = list(batches)
        self.calls: list[dict[str, object]] = []

    async def search(
        self,
        query: str,
        *,
        kind: str = "",
        limit: int = 8,
        style: str = "",
        mask_ready: bool = False,
    ) -> list[AssetCandidate]:
        self.calls.append(
            {
                "query": query,
                "kind": kind,
                "limit": limit,
                "style": style,
                "mask_ready": mask_ready,
            }
        )
        batch = self.batches.pop(0) if len(self.batches) > 1 else self.batches[0]
        if isinstance(batch, BaseException):
            raise batch
        return batch


def candidate(url: str, *, asset_id: str = "asset-1", alt: str = "Alt") -> AssetCandidate:
    return AssetCandidate(id=asset_id, url=url, kind="icon", alt=alt)


def request(component: str = "Badge", asset_type: AssetType = "icon") -> AssetRequest:
    return AssetRequest(
        component=component,
        query="status check",
        kind="icon",
        asset_type=asset_type,
    )


@pytest.mark.parametrize(
    ("content_type", "url"),
    [
        ("image/svg+xml", "https://cdn.example.test/a.svg"),
        ("image/png", "https://cdn.example.test/a.png"),
        ("image/webp; charset=binary", "https://cdn.example.test/a.webp"),
        ("image/jpeg", "https://cdn.example.test/a.jpg"),
        ("image/avif", "https://cdn.example.test/a.avif"),
        ("image/gif", "https://cdn.example.test/a.gif"),
        (None, "https://cdn.example.test/a.svg"),
        ("application/octet-stream", "https://cdn.example.test/a.png"),
    ],
)
async def test_validate_asset_url_accepts_supported_formats(
    content_type: str | None, url: str
) -> None:
    fetcher = FakeFetcher({"HEAD": [response(content_type=content_type)]})
    result = await validate_asset_url(url, fetcher=fetcher)
    assert result.ok is True
    assert result.reason is None


async def test_validate_asset_url_rejects_unsupported_format() -> None:
    html = FakeFetcher({"HEAD": [response(content_type="text/html")]})
    result = await validate_asset_url("https://cdn.example.test/a.svg", fetcher=html)
    assert result.ok is False
    assert result.reason == "unsupported_format"
    binary = FakeFetcher({"HEAD": [response(content_type="application/octet-stream")]})
    result = await validate_asset_url("https://cdn.example.test/a.exe", fetcher=binary)
    assert result.ok is False
    assert result.reason == "unsupported_format"


async def test_validate_asset_url_falls_back_from_head_to_get() -> None:
    fetcher = FakeFetcher(
        {
            "HEAD": [response(status_code=405)],
            "GET": [response(content_type="image/png")],
        }
    )
    result = await validate_asset_url("https://cdn.example.test/a.png", fetcher=fetcher)
    assert result.ok is True
    assert fetcher.calls == [
        ("HEAD", "https://cdn.example.test/a.png"),
        ("GET", "https://cdn.example.test/a.png"),
    ]


async def test_validate_asset_url_rejects_http_error_and_unreachable() -> None:
    missing = FakeFetcher({"HEAD": [response(status_code=404)], "GET": [response(status_code=404)]})
    result = await validate_asset_url("https://cdn.example.test/a.png", fetcher=missing)
    assert result.ok is False
    assert result.reason == "http_404"
    unreachable = FakeFetcher({"HEAD": [OSError("boom")], "GET": [OSError("boom")]})
    result = await validate_asset_url("https://cdn.example.test/a.png", fetcher=unreachable)
    assert result.ok is False
    assert result.reason == "unreachable"


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/secret.svg",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost/asset.png",
        "http://10.0.0.5/asset.png",
        "file:///etc/passwd",
        "http://user:password@cdn.example.test/a.svg",
    ],
)
async def test_validate_asset_url_blocks_ssrf_before_fetch(url: str) -> None:
    fetcher = FakeFetcher({})
    result = await validate_asset_url(url, fetcher=fetcher)
    assert result.ok is False
    assert result.reason == "unsafe_url"
    assert fetcher.calls == []


async def test_validate_asset_url_trusted_hosts_only_allow_private_literal() -> None:
    fetcher = FakeFetcher({"HEAD": [response(content_type="image/png")]})
    allowed = await validate_asset_url(
        "http://10.0.0.5/asset.png",
        trusted_hosts=["10.0.0.5"],
        fetcher=fetcher,
    )
    assert allowed.ok is True
    loopback = await validate_asset_url(
        "http://127.0.0.1/asset.png",
        trusted_hosts=["127.0.0.1"],
        fetcher=FakeFetcher({"HEAD": [response(content_type="image/png")]}),
    )
    assert loopback.ok is False
    assert loopback.reason == "unsafe_url"


async def test_resolve_asset_success() -> None:
    client = FakeClient([[candidate("https://cdn.example.test/check.svg")]])
    fetcher = FakeFetcher({"HEAD": [response(content_type="image/svg+xml")]})
    resolution = await resolve_asset(request(), client, fetcher=fetcher)
    assert resolution.mcp_reachable is True
    assert resolution.result.source == "media-assets"
    assert resolution.result.type == "icon"
    assert resolution.result.id == "asset-1"
    assert resolution.result.url == "https://cdn.example.test/check.svg"
    assert resolution.result.alt == "Alt"
    assert resolution.result.fallback_reason is None
    assert client.calls == [
        {
            "query": "status check",
            "kind": "icon",
            "limit": 8,
            "style": "",
            "mask_ready": False,
        }
    ]


async def test_resolve_asset_retries_next_candidate_or_query_then_succeeds() -> None:
    client = FakeClient(
        [
            [candidate("https://cdn.example.test/missing.svg", asset_id="bad")],
            [
                candidate("https://cdn.example.test/missing.svg", asset_id="bad"),
                candidate("https://cdn.example.test/good.png", asset_id="good"),
            ],
        ]
    )
    fetcher = FakeFetcher(
        {
            "HEAD": [
                response(status_code=404),
                response(content_type="image/png"),
            ],
            "GET": [response(status_code=404)],
        }
    )
    resolution = await resolve_asset(request(), client, fetcher=fetcher)
    assert resolution.result.source == "media-assets"
    assert resolution.result.id == "good"
    assert len(client.calls) == 2
    assert fetcher.calls == [
        ("HEAD", "https://cdn.example.test/missing.svg"),
        ("GET", "https://cdn.example.test/missing.svg"),
        ("HEAD", "https://cdn.example.test/good.png"),
    ]


async def test_resolve_asset_two_bad_candidates_fall_back() -> None:
    client = FakeClient(
        [
            [candidate("https://cdn.example.test/missing.svg")],
            [candidate("https://cdn.example.test/missing-2.svg")],
        ]
    )
    fetcher = FakeFetcher(
        {
            "HEAD": [response(status_code=404), response(status_code=404)],
            "GET": [response(status_code=404), response(status_code=404)],
        }
    )
    resolution = await resolve_asset(request(), client, fetcher=fetcher)
    assert resolution.mcp_reachable is True
    assert resolution.result.source == "fallback"
    assert resolution.result.type == "icon"
    assert resolution.result.url.startswith("data:image/svg+xml")
    assert resolution.result.fallback_reason == "http_404"
    assert len(fetcher.calls) == 4


async def test_resolve_asset_unsupported_format_falls_back() -> None:
    client = FakeClient([[candidate("https://cdn.example.test/a.svg")]])
    fetcher = FakeFetcher({"HEAD": [response(content_type="text/html")]})
    resolution = await resolve_asset(request(), client, fetcher=fetcher)
    assert resolution.result.source == "fallback"
    assert resolution.result.fallback_reason == "unsupported_format"


async def test_resolve_asset_unsafe_url_falls_back_without_fetch() -> None:
    client = FakeClient([[candidate("http://169.254.169.254/latest/meta-data")]])
    fetcher = FakeFetcher({})
    resolution = await resolve_asset(request(), client, fetcher=fetcher)
    assert resolution.result.source == "fallback"
    assert resolution.result.fallback_reason == "unsafe_url"
    assert fetcher.calls == []


async def test_resolve_asset_empty_result_degrades() -> None:
    client = FakeClient([[]])
    resolution = await resolve_asset(request(), client, fetcher=FakeFetcher({}))
    assert resolution.mcp_reachable is True
    assert resolution.result.source == "fallback"
    assert resolution.result.fallback_reason == "empty_result"


async def test_resolve_asset_client_failures_degrade() -> None:
    unavailable = FakeClient([MediaAssetsUnavailableError("down")])
    result = await resolve_asset(request(), unavailable, fetcher=FakeFetcher({}))
    assert result.mcp_reachable is False
    assert result.result.source == "fallback"
    assert result.result.fallback_reason == "mcp_unavailable"
    quota = FakeClient([MediaAssetsQuotaError("quota")])
    result = await resolve_asset(request(), quota, fetcher=FakeFetcher({}))
    assert result.result.source == "fallback"
    assert result.result.fallback_reason == "quota_exceeded"
    disabled = await resolve_asset(request(), None, fetcher=FakeFetcher({}))
    assert disabled.result.source == "fallback"
    assert disabled.result.fallback_reason == "mcp_disabled"


async def test_validate_asset_url_falls_back_from_head_404_to_get() -> None:
    fetcher = FakeFetcher(
        {
            "HEAD": [response(status_code=404)],
            "GET": [response(content_type="image/svg+xml")],
        }
    )
    result = await validate_asset_url("https://cdn.example.test/a.svg", fetcher=fetcher)
    assert result.ok is True
    assert fetcher.calls == [
        ("HEAD", "https://cdn.example.test/a.svg"),
        ("GET", "https://cdn.example.test/a.svg"),
    ]
