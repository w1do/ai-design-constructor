from typing import Literal
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict

AssetSource = Literal["media-assets", "fallback", "builtin"]
AssetType = Literal["icon", "illustration", "gradient", "background", "decor"]

_ASSET_TYPE_ALIASES: dict[str, AssetType] = {
    "icon": "icon",
    "icons": "icon",
    "illustration": "illustration",
    "illustrations": "illustration",
    "background": "background",
    "backgrounds": "background",
    "bg": "background",
    "gradient": "gradient",
    "gradients": "gradient",
    "decor": "decor",
    "decoration": "decor",
    "decorations": "decor",
}


def normalize_asset_type(value: str) -> AssetType | None:
    """Привести kind из ответа media assets к типу AssetRef."""
    return _ASSET_TYPE_ALIASES.get(value.strip().lower())


BRAND_START = "#713CFF"
BRAND_END = "#A855F7"
DARK_BG = "#0B0D17"
SURFACE = "#121525"

BUILTIN_ICON_SVGS: dict[str, str] = {
    "check": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><path d="M20 6L9 17l-5-5"/></svg>'
    ),
    "info": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><circle cx="12" cy="12" r="10"/>'
        '<path d="M12 16v-4"/><path d="M12 8h.01"/></svg>'
    ),
    "user": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>'
        '<circle cx="12" cy="7" r="4"/></svg>'
    ),
    "arrow": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><path d="M5 12h14"/><path d="M12 5l7 7-7 7"/></svg>'
    ),
    "close": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><path d="M18 6L6 18"/><path d="M6 6l12 12"/></svg>'
    ),
    "chevron": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>'
    ),
    "star": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><path d="M12 2l3.09 6.26L22 9.27l-5 4.87 '
        '1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/></svg>'
    ),
    "alert": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94'
        'a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
        '<path d="M12 9v4"/><path d="M12 17h.01"/></svg>'
    ),
}


class AssetResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    url: str
    source: AssetSource
    type: AssetType
    alt: str
    fallback_reason: str | None = None


_GRADIENT_BY_COMPONENT: tuple[tuple[tuple[str, ...], str], ...] = (
    (("button", "cta", "hero"), f"linear-gradient(135deg, {BRAND_START} 0%, {BRAND_END} 100%)"),
    (
        ("card",),
        f"linear-gradient(145deg, {BRAND_END} 0%, {BRAND_START} 55%, {SURFACE} 100%)",
    ),
    (("modal", "dialog"), f"linear-gradient(160deg, {SURFACE} 0%, {BRAND_START} 100%)"),
    (
        ("navbar", "navigation", "nav", "header"),
        f"linear-gradient(90deg, {DARK_BG} 0%, {BRAND_START} 100%)",
    ),
    (("badge", "tag", "chip"), f"linear-gradient(135deg, {BRAND_START} 0%, {BRAND_END} 100%)"),
    (("input", "form", "field"), f"linear-gradient(120deg, {DARK_BG} 0%, {SURFACE} 100%)"),
    (("tab", "tabs"), f"linear-gradient(90deg, {BRAND_START} 0%, {BRAND_END} 70%, {DARK_BG} 100%)"),
    (("table",), f"linear-gradient(180deg, {SURFACE} 0%, {DARK_BG} 100%)"),
    (
        ("tooltip", "dropdown", "popover"),
        f"linear-gradient(135deg, {SURFACE} 0%, {BRAND_START} 100%)",
    ),
    (("avatar",), f"linear-gradient(135deg, {BRAND_START} 0%, {BRAND_END} 100%)"),
)

_ICON_KEYWORDS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("status", "success", "badge", "check"), "check"),
    (("info", "tooltip", "hint"), "info"),
    (("avatar", "user", "profile"), "user"),
    (("button", "cta", "arrow", "submit"), "arrow"),
    (("modal", "close", "dialog"), "close"),
    (("dropdown", "chevron", "select"), "chevron"),
    (("star", "rating", "favorite"), "star"),
    (("alert", "error", "warning", "form"), "alert"),
)


def _search_text(component: str, query: str = "") -> str:
    return f"{component} {query}".lower()


def gradient_for_component(component: str, query: str = "") -> str:
    text = _search_text(component, query)
    for keywords, gradient in _GRADIENT_BY_COMPONENT:
        if any(keyword in text for keyword in keywords):
            return gradient
    return f"linear-gradient(135deg, {BRAND_START} 0%, {BRAND_END} 100%)"


def icon_name_for_component(component: str, query: str = "") -> str:
    text = _search_text(component, query)
    for keywords, icon_name in _ICON_KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return icon_name
    return "check"


def _svg_data_uri(svg: str) -> str:
    return f"data:image/svg+xml;utf8,{quote(svg, safe='')}"


def fallback_asset(
    *,
    component: str,
    query: str = "",
    asset_type: AssetType = "gradient",
    reason: str = "mcp_unavailable",
) -> AssetResult:
    if asset_type == "icon":
        icon_name = icon_name_for_component(component, query)
        return AssetResult(
            id=f"fallback:icon:{icon_name}",
            url=_svg_data_uri(BUILTIN_ICON_SVGS[icon_name]),
            source="fallback",
            type="icon",
            alt=f"Встроенная иконка {icon_name} для {component}",
            fallback_reason=reason,
        )
    gradient = gradient_for_component(component, query)
    return AssetResult(
        id=f"fallback:gradient:{component.lower().replace(' ', '-')}",
        url=gradient,
        source="fallback",
        type="gradient",
        alt=f"Градиент для {component}",
        fallback_reason=reason,
    )
