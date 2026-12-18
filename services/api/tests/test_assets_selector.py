from typing import Any

import pytest
from app.core.safe_http import SafeHttpResponse
from app.modules.pipeline.assets.client import (
    AssetCandidate,
    MediaAssetsQuotaError,
    MediaAssetsUnavailableError,
)
from app.modules.pipeline.assets.fallback import (
    BUILTIN_ICON_SVGS,
    fallback_asset,
    gradient_for_component,
)
from app.modules.pipeline.assets.selector import (
    AssetComponent,
    fetch_assets_for_components,
    semantic_queries,
)

CATEGORIES: list[tuple[str, str]] = [
    ("Buttons", "Button"),
    ("Inputs", "Input"),
    ("Forms", "Form"),
    ("Cards", "Card"),
    ("Badges", "Badge"),
    ("Navigation", "Navbar"),
    ("Modals", "Modal"),
    ("Dropdowns", "Dropdown"),
    ("Tabs", "Tabs"),
    ("Tables", "Table"),
    ("Tooltips", "Tooltip"),
    ("Avatars", "Avatar"),
]


class FakeFetcher:
    async def __call__(self, method: str, url: str) -> SafeHttpResponse:
        content_type = "image/svg+xml" if url.endswith(".svg") else "image/png"
        return SafeHttpResponse(
            url=url,
            status_code=200,
            headers={"content-type": content_type},
            content=b"",
        )


class FakeClient:
    def __init__(
        self,
        *,
        error: Exception | None = None,
        empty: bool = False,
        url: str = "https://cdn.example.test/asset.svg",
    ) -> None:
        self.error = error
        self.empty = empty
        self.url = url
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
        if self.error is not None:
            raise self.error
        if self.empty:
            return []
        return [
            AssetCandidate(
                id=f"asset-{len(self.queries)}",
                url=self.url,
                kind=kind,
                alt=f"{query} alt",
            )
        ]


@pytest.mark.parametrize(("category", "component"), CATEGORIES)
def test_semantic_queries_cover_all_twelve_categories(category: str, component: str) -> None:
    requests = semantic_queries(component, category)
    assert requests
    for request in requests:
        assert request.component == component
        assert 1 <= len(request.query.split()) <= 3
        assert request.query == request.query.lower()
        assert request.query.isascii()
        assert all(word.isalpha() for word in request.query.split())
        assert request.kind in {"", "icon", "illustration", "background", "decor"}
        assert request.asset_type in {"icon", "illustration", "gradient", "background", "decor"}
        assert request.limit >= 1


@pytest.mark.parametrize(("category", "component"), CATEGORIES)
def test_semantic_queries_are_not_raw_component_names(category: str, component: str) -> None:
    requests = semantic_queries(component, category)
    assert requests
    for request in requests:
        assert request.query != component.lower()


def test_semantic_queries_match_component_semantics() -> None:
    badge = semantic_queries("Badge", "Badges")
    assert [request.kind for request in badge] == ["icon"]
    assert "status" in badge[0].query
    card = semantic_queries("Card", "Cards")
    assert {request.asset_type for request in card} == {"illustration", "decor"}
    hero_button = semantic_queries("HeroButton", "Buttons")
    assert any(request.asset_type == "gradient" for request in hero_button)
    assert any(request.kind == "icon" for request in hero_button)
    normal_button = semantic_queries("Button", "Buttons")
    assert {request.asset_type for request in normal_button} == {"icon"}
    inferred = semantic_queries("Badge", None)
    assert inferred == badge
    fallback = semantic_queries("UnknownWidget", None)
    assert len(fallback) == 1


def test_fallback_uses_tokens_and_builtin_icons() -> None:
    button_gradient = gradient_for_component("HeroButton")
    card_gradient = gradient_for_component("Card")
    assert button_gradient != card_gradient
    for gradient in (button_gradient, card_gradient, gradient_for_component("Other")):
        assert gradient.startswith("linear-gradient(")
        assert "#713CFF" in gradient
        assert "#A855F7" in gradient
    card = fallback_asset(
        component="Card",
        query="abstract card background",
        asset_type="illustration",
        reason="empty_result",
    )
    assert card.source == "fallback"
    assert card.type == "gradient"
    assert card.fallback_reason == "empty_result"
    badge = fallback_asset(
        component="Badge",
        query="status check",
        asset_type="icon",
        reason="mcp_unavailable",
    )
    assert badge.source == "fallback"
    assert badge.type == "icon"
    assert badge.url.startswith("data:image/svg+xml")
    assert "M20 6L9 17l-5-5" in BUILTIN_ICON_SVGS["check"]
    assert set(BUILTIN_ICON_SVGS) == {
        "check",
        "info",
        "user",
        "arrow",
        "close",
        "chevron",
        "star",
        "alert",
    }


@pytest.mark.parametrize(
    ("component", "category", "expected_icon"),
    [
        ("Badge", "Badges", "check"),
        ("Tooltip", "Tooltips", "info"),
        ("Avatar", "Avatars", "user"),
        ("Button", "Buttons", "arrow"),
        ("Modal", "Modals", "close"),
        ("Dropdown", "Dropdowns", "chevron"),
        ("StarRating", None, "star"),
        ("AlertBanner", None, "alert"),
    ],
)
def test_fallback_icon_selection(component: str, category: str | None, expected_icon: str) -> None:
    semantic_queries(component, category)
    result = fallback_asset(
        component=component,
        query=component.lower(),
        asset_type="icon",
        reason="empty_result",
    )
    assert result.id == f"fallback:icon:{expected_icon}"


async def test_fetch_assets_for_components_success() -> None:
    client = FakeClient()
    components: list[Any] = [
        AssetComponent(name="Badge", category="Badges"),
        {"name": "Card", "category": "Cards"},
        "HeroButton",
    ]
    bundle = await fetch_assets_for_components(
        components,
        client,
        fetcher=FakeFetcher(),
    )
    assert set(bundle.components) == {"Badge", "Card", "HeroButton"}
    assert len(bundle.components["Card"]) == 2
    for results in bundle.components.values():
        for result in results:
            assert result.source == "media-assets"
            assert result.fallback_reason is None
    report = bundle.report
    assert report.requested == sum(len(results) for results in bundle.components.values())
    assert report.resolved == report.requested
    assert report.degraded == []
    assert report.mcp_available is True
    queries = [query for query, _kind in client.queries]
    assert "status check" in queries
    assert "soft purple glow" in queries


async def test_fetch_assets_mcp_unavailable_never_blocks() -> None:
    client = FakeClient(error=MediaAssetsUnavailableError("down"))
    bundle = await fetch_assets_for_components(
        ["Badge", "Card"],
        client,
        fetcher=FakeFetcher(),
    )
    all_results = [result for results in bundle.components.values() for result in results]
    assert len(all_results) == 3
    assert all(result.source == "fallback" for result in all_results)
    assert all(result.fallback_reason == "mcp_unavailable" for result in all_results)
    report = bundle.report
    assert report.requested == 3
    assert report.resolved == 0
    assert len(report.degraded) == 3
    assert report.mcp_available is False
    assert {record.component for record in report.degraded} == {"Badge", "Card"}
    assert all(record.reason == "mcp_unavailable" for record in report.degraded)
    assert all(record.fallback.startswith("fallback:") for record in report.degraded)


async def test_fetch_assets_empty_result_marks_degradation() -> None:
    client = FakeClient(empty=True)
    bundle = await fetch_assets_for_components(
        ["Badge"],
        client,
        fetcher=FakeFetcher(),
    )
    result = bundle.components["Badge"][0]
    assert result.source == "fallback"
    assert result.fallback_reason == "empty_result"
    assert bundle.report.degraded[0].reason == "empty_result"
    assert bundle.report.mcp_available is True
    assert bundle.report.resolved == 0


async def test_fetch_assets_quota_and_disabled_client() -> None:
    quota = FakeClient(error=MediaAssetsQuotaError("quota"))
    bundle = await fetch_assets_for_components(
        ["Badge"],
        quota,
        fetcher=FakeFetcher(),
    )
    assert bundle.report.degraded[0].reason == "quota_exceeded"
    assert bundle.report.mcp_available is False
    disabled = await fetch_assets_for_components(
        ["Badge"],
        None,
        fetcher=FakeFetcher(),
    )
    result = disabled.components["Badge"][0]
    assert result.source == "fallback"
    assert result.fallback_reason == "mcp_disabled"
    assert disabled.report.mcp_available is False


async def test_fetch_assets_invalid_url_retries_and_degrades() -> None:
    client = FakeClient(url="https://cdn.example.test/broken.svg")

    class BrokenFetcher:
        async def __call__(self, method: str, url: str) -> SafeHttpResponse:
            return SafeHttpResponse(
                url=url,
                status_code=200,
                headers={"content-type": "text/html"},
                content=b"",
            )

    bundle = await fetch_assets_for_components(
        ["Badge"],
        client,
        fetcher=BrokenFetcher(),
    )
    result = bundle.components["Badge"][0]
    assert result.source == "fallback"
    assert result.fallback_reason == "unsupported_format"
    assert bundle.report.degraded[0].reason == "unsupported_format"
    assert len(client.queries) == 2
