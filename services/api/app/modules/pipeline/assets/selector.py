from collections.abc import Collection, Mapping, Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.modules.pipeline.assets.client import (
    AssetRequest,
    AssetsSearchClient,
)
from app.modules.pipeline.assets.fallback import AssetResult, AssetType
from app.modules.pipeline.assets.report import AssetsReport, DegradationRecord
from app.modules.pipeline.assets.validate import SafeHttpFetcher, resolve_asset

Category = str

_CATEGORY_ALIASES: dict[str, str] = {
    "button": "buttons",
    "buttons": "buttons",
    "btn": "buttons",
    "input": "inputs",
    "inputs": "inputs",
    "form": "forms",
    "forms": "forms",
    "card": "cards",
    "cards": "cards",
    "badge": "badges",
    "badges": "badges",
    "navigation": "navigation",
    "nav": "navigation",
    "navbar": "navigation",
    "modal": "modals",
    "modals": "modals",
    "dialog": "modals",
    "dropdown": "dropdowns",
    "dropdowns": "dropdowns",
    "select": "dropdowns",
    "tab": "tabs",
    "tabs": "tabs",
    "table": "tables",
    "tables": "tables",
    "tooltip": "tooltips",
    "tooltips": "tooltips",
    "avatar": "avatars",
    "avatars": "avatars",
}


class AssetComponent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    category: str | None = None


class AssetBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    components: dict[str, list[AssetResult]] = Field(default_factory=dict)
    report: AssetsReport = Field(default_factory=AssetsReport)


def _normalize_category(category: str | None, component: str) -> str | None:
    if category is not None:
        key = category.strip().lower()
        if key in _CATEGORY_ALIASES:
            return _CATEGORY_ALIASES[key]
    name = component.strip().lower()
    for alias, canonical in _CATEGORY_ALIASES.items():
        if alias in name:
            return canonical
    return None


def _request(
    component: str,
    query: str,
    *,
    kind: str,
    asset_type: AssetType,
) -> AssetRequest:
    return AssetRequest(
        component=component,
        query=query,
        kind=kind,
        asset_type=asset_type,
        limit=8,
    )


def semantic_queries(component: str, category: str | None) -> list[AssetRequest]:
    canonical = _normalize_category(category, component)
    lower = component.lower()
    requests: list[AssetRequest] = []
    if canonical == "buttons":
        if "hero" in lower or "gradient" in lower:
            requests.append(
                _request(
                    component,
                    "purple gradient glow",
                    kind="background",
                    asset_type="gradient",
                )
            )
        requests.append(_request(component, "button arrow", kind="icon", asset_type="icon"))
    elif canonical == "inputs":
        requests.append(_request(component, "text input field", kind="icon", asset_type="icon"))
    elif canonical == "forms":
        requests.append(
            _request(
                component,
                "secure form",
                kind="illustration",
                asset_type="illustration",
            )
        )
        requests.append(_request(component, "form check", kind="icon", asset_type="icon"))
    elif canonical == "cards":
        requests.append(
            _request(
                component,
                "abstract card background",
                kind="illustration",
                asset_type="illustration",
            )
        )
        requests.append(_request(component, "soft purple glow", kind="decor", asset_type="decor"))
    elif canonical == "badges":
        requests.append(_request(component, "status check", kind="icon", asset_type="icon"))
    elif canonical == "navigation":
        requests.append(_request(component, "navigation menu", kind="icon", asset_type="icon"))
        requests.append(
            _request(
                component,
                "dark header gradient",
                kind="background",
                asset_type="gradient",
            )
        )
    elif canonical == "modals":
        requests.append(
            _request(
                component,
                "dialog glow gradient",
                kind="background",
                asset_type="gradient",
            )
        )
        requests.append(_request(component, "modal close", kind="icon", asset_type="icon"))
    elif canonical == "dropdowns":
        requests.append(_request(component, "chevron dropdown", kind="icon", asset_type="icon"))
    elif canonical == "tabs":
        requests.append(_request(component, "tab bar", kind="icon", asset_type="icon"))
        requests.append(
            _request(
                component,
                "tab highlight gradient",
                kind="background",
                asset_type="gradient",
            )
        )
    elif canonical == "tables":
        requests.append(
            _request(
                component,
                "data table analytics",
                kind="illustration",
                asset_type="illustration",
            )
        )
    elif canonical == "tooltips":
        requests.append(_request(component, "info tooltip", kind="icon", asset_type="icon"))
    elif canonical == "avatars":
        requests.append(
            _request(
                component,
                "user avatar portrait",
                kind="illustration",
                asset_type="illustration",
            )
        )
    else:
        requests.append(_request(component, "ui component", kind="icon", asset_type="icon"))
    return requests


def _normalize_components(
    components: Sequence[AssetComponent | Mapping[str, Any] | str],
) -> list[AssetComponent]:
    normalized: list[AssetComponent] = []
    for item in components:
        if isinstance(item, str):
            normalized.append(AssetComponent(name=item))
        elif isinstance(item, Mapping):
            normalized.append(AssetComponent.model_validate(dict(item)))
        else:
            normalized.append(item)
    return normalized


async def fetch_assets_for_components(
    components: Sequence[AssetComponent | Mapping[str, Any] | str],
    client: AssetsSearchClient | None,
    *,
    max_attempts: int = 2,
    timeout_s: float | None = None,
    trusted_hosts: Collection[str] | None = None,
    fetcher: SafeHttpFetcher | None = None,
) -> AssetBundle:
    client_settings = getattr(client, "settings", None)
    effective_timeout = (
        timeout_s if timeout_s is not None else getattr(client_settings, "timeout_s", 20.0)
    )
    effective_trusted = (
        trusted_hosts
        if trusted_hosts is not None
        else getattr(client_settings, "trusted_hosts", ())
    )
    report = AssetsReport()
    bundle: dict[str, list[AssetResult]] = {}
    mcp_available = False
    for component in _normalize_components(components):
        for request in semantic_queries(component.name, component.category):
            resolution = await resolve_asset(
                request,
                client,
                max_attempts=max_attempts,
                timeout_s=float(effective_timeout),
                trusted_hosts=effective_trusted,
                fetcher=fetcher,
            )
            result = resolution.result
            bundle.setdefault(component.name, []).append(result)
            report.requested += 1
            if resolution.mcp_reachable:
                mcp_available = True
            if result.source == "media-assets":
                report.resolved += 1
            else:
                report.degraded.append(
                    DegradationRecord(
                        component=component.name,
                        kind=request.asset_type,
                        reason=result.fallback_reason or "unknown",
                        fallback=result.id,
                    )
                )
    report.mcp_available = mcp_available
    return AssetBundle(components=bundle, report=report)
