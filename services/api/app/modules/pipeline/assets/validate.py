import asyncio
from collections.abc import Awaitable, Callable, Collection
from dataclasses import dataclass
from urllib.parse import urlparse

from app.core.safe_http import (
    SafeHttpResponse,
    UnsafeUrlError,
    safe_http_request,
    validate_public_url,
)
from app.modules.pipeline.assets.client import (
    AssetCandidate,
    AssetRequest,
    AssetsSearchClient,
    MediaAssetsError,
)
from app.modules.pipeline.assets.fallback import (
    AssetResult,
    fallback_asset,
    normalize_asset_type,
)

ALLOWED_CONTENT_TYPES = frozenset(
    {
        "image/svg+xml",
        "image/png",
        "image/webp",
        "image/jpeg",
        "image/avif",
        "image/gif",
    }
)
GENERIC_CONTENT_TYPES = frozenset({"application/octet-stream", "binary/octet-stream"})
ALLOWED_EXTENSIONS = frozenset({".svg", ".png", ".webp", ".jpg", ".jpeg", ".avif", ".gif"})

SafeHttpFetcher = Callable[[str, str], Awaitable[SafeHttpResponse]]


@dataclass(frozen=True)
class AssetValidation:
    ok: bool
    reason: str | None = None
    content_type: str | None = None


def _default_fetcher(*, timeout_s: float, trusted_hosts: Collection[str]) -> SafeHttpFetcher:
    async def fetch(method: str, url: str) -> SafeHttpResponse:
        return await safe_http_request(
            method,
            url,
            timeout_seconds=timeout_s,
            trusted_hosts=trusted_hosts,
        )

    return fetch


def _content_type(headers: dict[str, str]) -> str:
    for key, value in headers.items():
        if key.lower() == "content-type":
            return value.split(";", 1)[0].strip().lower()
    return ""


def _check_format(url: str, content_type: str) -> AssetValidation:
    if content_type in ALLOWED_CONTENT_TYPES:
        return AssetValidation(ok=True, content_type=content_type)
    if content_type and content_type not in GENERIC_CONTENT_TYPES:
        return AssetValidation(ok=False, reason="unsupported_format", content_type=content_type)
    suffix = urlparse(url).path.lower()
    for extension in ALLOWED_EXTENSIONS:
        if suffix.endswith(extension):
            return AssetValidation(ok=True, content_type=content_type or None)
    return AssetValidation(ok=False, reason="unsupported_format", content_type=content_type or None)


async def _fetch_with_timeout(
    fetcher: SafeHttpFetcher,
    method: str,
    url: str,
    *,
    timeout_s: float,
) -> SafeHttpResponse:
    return await asyncio.wait_for(fetcher(method, url), timeout=timeout_s)


async def validate_asset_url(
    url: str,
    *,
    timeout_s: float = 5.0,
    trusted_hosts: Collection[str] = (),
    fetcher: SafeHttpFetcher | None = None,
) -> AssetValidation:
    try:
        validate_public_url(url, trusted_hosts=trusted_hosts)
    except UnsafeUrlError:
        return AssetValidation(ok=False, reason="unsafe_url")
    fetch = fetcher or _default_fetcher(timeout_s=timeout_s, trusted_hosts=trusted_hosts)
    response: SafeHttpResponse | None = None
    last_reason = "unreachable"
    for method in ("HEAD", "GET"):
        try:
            response = await _fetch_with_timeout(fetch, method, url, timeout_s=timeout_s)
        except UnsafeUrlError:
            return AssetValidation(ok=False, reason="unsafe_url")
        except (TimeoutError, OSError):
            last_reason = "timeout" if method == "HEAD" else "unreachable"
            continue
        except Exception:
            last_reason = "unreachable"
            continue
        if response.status_code == 200:
            return _check_format(url, _content_type(response.headers))
        if method == "HEAD" and (
            response.status_code in {400, 403, 404, 405, 501} or response.status_code >= 500
        ):
            last_reason = f"http_{response.status_code}"
            continue
        return AssetValidation(ok=False, reason=f"http_{response.status_code}")
    return AssetValidation(ok=False, reason=last_reason)


def _pick_candidate(
    candidates: list[AssetCandidate], failed_urls: set[str]
) -> AssetCandidate | None:
    for candidate in candidates:
        if candidate.url not in failed_urls:
            return candidate
    return None


@dataclass(frozen=True)
class AssetResolution:
    result: AssetResult
    mcp_reachable: bool


async def resolve_asset(
    request: AssetRequest,
    client: AssetsSearchClient | None,
    *,
    max_attempts: int = 2,
    timeout_s: float = 5.0,
    trusted_hosts: Collection[str] = (),
    fetcher: SafeHttpFetcher | None = None,
) -> AssetResolution:
    attempts = max(1, max_attempts)
    failed_urls: set[str] = set()
    last_reason = "mcp_unavailable"
    mcp_reachable = False
    if client is None:
        return AssetResolution(
            result=fallback_asset(
                component=request.component,
                query=request.query,
                asset_type=request.asset_type,
                reason="mcp_disabled",
            ),
            mcp_reachable=False,
        )
    for _ in range(attempts):
        try:
            candidates = await client.search(
                request.query,
                kind=request.kind,
                limit=request.limit,
                style=request.style,
                mask_ready=request.mask_ready,
            )
        except MediaAssetsError as exc:
            last_reason = exc.code
            continue
        except Exception:
            last_reason = "mcp_unavailable"
            continue
        mcp_reachable = True
        if not candidates:
            last_reason = "empty_result"
            continue
        candidate = _pick_candidate(candidates, failed_urls)
        if candidate is None:
            if last_reason == "mcp_unavailable":
                last_reason = "no_candidates"
            continue
        failed_urls.add(candidate.url)
        validation = await validate_asset_url(
            candidate.url,
            timeout_s=timeout_s,
            trusted_hosts=trusted_hosts,
            fetcher=fetcher,
        )
        if validation.ok:
            return AssetResolution(
                result=AssetResult(
                    id=candidate.id,
                    url=candidate.url,
                    source="media-assets",
                    type=normalize_asset_type(candidate.kind) or request.asset_type,
                    alt=candidate.alt or request.query,
                    fallback_reason=None,
                ),
                mcp_reachable=True,
            )
        last_reason = validation.reason or "invalid_asset"
    return AssetResolution(
        result=fallback_asset(
            component=request.component,
            query=request.query,
            asset_type=request.asset_type,
            reason=last_reason,
        ),
        mcp_reachable=mcp_reachable,
    )
