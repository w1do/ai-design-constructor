import asyncio
import json
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Protocol

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from pydantic import BaseModel, ConfigDict, Field

from app.core.settings import MediaAssetsSettings
from app.modules.pipeline.assets.fallback import AssetType, normalize_asset_type


class MediaAssetsError(Exception):
    code = "mcp_unavailable"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code


class MediaAssetsDisabledError(MediaAssetsError):
    code = "disabled"


class MediaAssetsUnavailableError(MediaAssetsError):
    code = "mcp_unavailable"


class MediaAssetsQuotaError(MediaAssetsError):
    code = "quota_exceeded"


class MediaAssetsResponseError(MediaAssetsError):
    code = "invalid_response"


class AssetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component: str
    query: str
    kind: str = ""
    asset_type: AssetType = "illustration"
    style: str = ""
    limit: int = Field(default=8, ge=1, le=50)
    mask_ready: bool = False


@dataclass(frozen=True)
class AssetCandidate:
    id: str
    url: str
    kind: str
    alt: str
    object_key: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class McpSessionLike(Protocol):
    async def initialize(self) -> Any: ...

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any: ...


SessionOpener = Callable[[], AbstractAsyncContextManager[McpSessionLike]]


class AssetsSearchClient(Protocol):
    async def search(
        self,
        query: str,
        *,
        kind: str = "",
        limit: int = 8,
        style: str = "",
        mask_ready: bool = False,
    ) -> list[AssetCandidate]: ...


@asynccontextmanager
async def _open_mcp_session(settings: MediaAssetsSettings) -> AsyncIterator[McpSessionLike]:
    headers: dict[str, str] = {}
    if settings.mcp_token is not None:
        headers["Authorization"] = f"Bearer {settings.mcp_token.get_secret_value()}"
    async with streamablehttp_client(
        settings.mcp_url,
        headers=headers or None,
        timeout=settings.timeout_s,
        sse_read_timeout=settings.timeout_s,
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            yield session


def _field(obj: Any, name: str) -> Any:
    if isinstance(obj, Mapping):
        if name in obj:
            return obj[name]
        return obj.get(name.replace("_", "")) or obj.get(name)
    return getattr(obj, name, None)


def _result_is_error(result: Any) -> bool:
    value = _field(result, "isError")
    if value is None:
        value = _field(result, "is_error")
    return bool(value)


def _parse_json_text(text: str) -> Any:
    stripped = text.strip()
    if not stripped:
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return None


def _content_payload(result: Any) -> Any:
    content = _field(result, "content")
    if content is None:
        return None
    if isinstance(content, (str, bytes)):
        items: list[Any] = [content]
    elif isinstance(content, Mapping):
        items = [content]
    elif isinstance(content, list | tuple):
        items = list(content)
    else:
        items = [content]
    for item in items:
        text: Any
        if isinstance(item, str):
            text = item
        elif isinstance(item, bytes):
            text = item.decode("utf-8", errors="replace")
        elif isinstance(item, Mapping):
            text = item.get("text")
        else:
            text = getattr(item, "text", None)
        if isinstance(text, str):
            payload = _parse_json_text(text)
            if payload is not None:
                return payload
    return None


def _result_payload(result: Any) -> Any:
    structured = _field(result, "structuredContent")
    if structured is None:
        structured = _field(result, "structured_content")
    if structured is not None:
        return structured
    return _content_payload(result)


_GROUP_KEYS = ("items", "results", "assets", "data", "result")


def _find_items(payload: Any, *, depth: int = 0) -> list[dict[str, Any]]:
    if depth > 6 or payload is None:
        return []
    if isinstance(payload, list | tuple):
        items: list[dict[str, Any]] = []
        for entry in payload:
            if isinstance(entry, Mapping) and any(
                key in entry and isinstance(entry[key], list | tuple | Mapping)
                for key in _GROUP_KEYS
            ):
                items.extend(_find_items(entry, depth=depth + 1))
            elif isinstance(entry, Mapping):
                items.append(dict(entry))
            elif isinstance(entry, list | tuple):
                items.extend(_find_items(entry, depth=depth + 1))
        return items
    if isinstance(payload, Mapping):
        for key in _GROUP_KEYS:
            if key in payload:
                found = _find_items(payload[key], depth=depth + 1)
                if found:
                    return found
    return []


def _metadata_of(item: Mapping[str, Any]) -> dict[str, Any]:
    for key in ("metadata", "meta"):
        metadata = item.get(key)
        if isinstance(metadata, Mapping):
            return dict(metadata)
    return {}


def _first_text(*values: Any) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _raw_result_text(result: Any) -> str:
    content = _field(result, "content")
    if isinstance(content, str):
        return content
    items: list[Any]
    if isinstance(content, (list, tuple)):
        items = list(content)
    elif content is None:
        items = []
    else:
        items = [content]
    fragments: list[str] = []
    for item in items:
        if isinstance(item, str):
            fragments.append(item)
        elif isinstance(item, Mapping):
            text = item.get("text")
            if isinstance(text, str):
                fragments.append(text)
        else:
            text = getattr(item, "text", None)
            if isinstance(text, str):
                fragments.append(text)
    return " ".join(fragments)


def _is_session_missing(value: Any) -> bool:
    if isinstance(value, BaseException):
        return "session not found" in str(value).lower()
    if _result_is_error(value):
        return "session not found" in _raw_result_text(value).lower()
    return False


def parse_tool_result(result: Any, *, query: str, requested_kind: str = "") -> list[AssetCandidate]:
    if _result_is_error(result):
        raise MediaAssetsUnavailableError("MCP media assets вернул ошибку инструмента")
    payload = _result_payload(result)
    items = _find_items(payload)
    candidates: list[AssetCandidate] = []
    for item in items:
        metadata = _metadata_of(item)
        url = _first_text(
            item.get("url"),
            item.get("public_url"),
            item.get("publicUrl"),
            metadata.get("url"),
            metadata.get("public_url"),
        )
        object_key = _first_text(
            item.get("object_key"),
            item.get("objectKey"),
            metadata.get("object_key"),
            metadata.get("objectKey"),
        )
        if not url:
            continue
        candidate_id = _first_text(
            item.get("id"),
            "id" in metadata and str(metadata.get("id")),
            object_key,
            url,
        )
        raw_kind = _first_text(
            item.get("kind"),
            item.get("type"),
            metadata.get("kind"),
            metadata.get("type"),
            requested_kind,
            "illustration",
        )
        kind = normalize_asset_type(raw_kind) or raw_kind
        alt = _first_text(
            item.get("alt"),
            item.get("name"),
            item.get("title"),
            metadata.get("alt"),
            metadata.get("title"),
            metadata.get("name"),
            metadata.get("description"),
            item.get("caption"),
            query,
        )
        candidates.append(
            AssetCandidate(
                id=candidate_id or url,
                url=url,
                kind=kind,
                alt=alt,
                object_key=object_key,
                metadata=metadata,
            )
        )
    return candidates


class MediaAssetsClient:
    def __init__(
        self,
        settings: MediaAssetsSettings,
        *,
        session_opener: SessionOpener | None = None,
    ) -> None:
        self._settings = settings
        self._session_opener = session_opener or partial(_open_mcp_session, settings)
        self._cache: dict[tuple[str, str, int, str, bool], list[AssetCandidate]] = {}
        self._requests_used = 0
        self._lock = asyncio.Lock()

    @property
    def settings(self) -> MediaAssetsSettings:
        return self._settings

    @property
    def requests_used(self) -> int:
        return self._requests_used

    def reset_kit_quota(self) -> None:
        self._requests_used = 0

    def clear_cache(self) -> None:
        self._cache.clear()

    async def _call_tool(self, arguments: dict[str, Any]) -> Any:
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                async with self._session_opener() as session:
                    await session.initialize()
                    result = await session.call_tool("assets_search", arguments)
            except Exception as exc:
                if attempt == 0 and _is_session_missing(exc):
                    last_error = exc
                    continue
                raise
            if attempt == 0 and _is_session_missing(result):
                continue
            return result
        if last_error is not None:
            raise last_error
        return result

    async def search(
        self,
        query: str,
        *,
        kind: str = "",
        limit: int = 8,
        style: str = "",
        mask_ready: bool = False,
    ) -> list[AssetCandidate]:
        if not self._settings.enabled or not self._settings.mcp_url:
            raise MediaAssetsDisabledError("MCP media assets выключен или не настроен")
        cleaned_query = query.strip()
        if not cleaned_query:
            raise MediaAssetsResponseError("Пустой запрос к MCP media assets", code="empty_query")
        safe_limit = max(1, min(50, limit))
        cache_key = (cleaned_query, kind, safe_limit, style, mask_ready)
        cached = self._cache.get(cache_key)
        if cached is not None:
            return list(cached)
        arguments: dict[str, Any] = {"query": cleaned_query, "limit": safe_limit}
        if kind:
            arguments["kind"] = kind
        if style:
            arguments["style"] = style
        if mask_ready:
            arguments["mask_ready"] = True
        async with self._lock:
            cached = self._cache.get(cache_key)
            if cached is not None:
                return list(cached)
            if self._requests_used >= self._settings.max_requests_per_kit:
                raise MediaAssetsQuotaError("Исчерпана квота запросов к MCP media assets на кит")
            self._requests_used += 1
        try:
            result = await asyncio.wait_for(
                self._call_tool(arguments),
                timeout=self._settings.timeout_s,
            )
        except MediaAssetsError:
            raise
        except TimeoutError as exc:
            raise MediaAssetsUnavailableError(
                "MCP media assets не ответил за отведённое время"
            ) from exc
        except Exception as exc:
            raise MediaAssetsUnavailableError("MCP media assets недоступен") from exc
        candidates = parse_tool_result(
            result,
            query=cleaned_query,
            requested_kind=kind,
        )
        self._cache[cache_key] = list(candidates)
        return candidates
