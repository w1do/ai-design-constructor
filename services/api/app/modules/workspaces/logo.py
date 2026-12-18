import hashlib
import re
from typing import Any
from xml.etree.ElementTree import Element, ParseError, register_namespace, tostring

import defusedxml.ElementTree as safe_etree
from defusedxml.common import DefusedXmlException

from app.core.errors import AppError, ErrorCode

MAX_LOGO_BYTES = 1024 * 1024
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
XLINK_NAMESPACE = "http://www.w3.org/1999/xlink"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
DISALLOWED_ELEMENTS = {
    "script",
    "style",
    "foreignobject",
    "iframe",
    "object",
    "embed",
    "handler",
    "listener",
    "animate",
    "animatemotion",
    "animatetransform",
    "set",
    "discard",
    "audio",
    "video",
}
DISALLOWED_ATTRIBUTES = {"src", "base", "action", "formaction"}
UNSAFE_STYLE_URL = re.compile(r"url\s*\(\s*['\"]?\s*(?!#)", re.IGNORECASE)


def local_name(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _clean_attributes(element: Element) -> None:
    for name in list(element.attrib):
        attribute_value = element.attrib[name]
        attribute_local = local_name(name).lower()
        lowered = attribute_value.strip().lower()
        remove = False
        if attribute_local.startswith("on"):
            remove = True
        elif attribute_local in DISALLOWED_ATTRIBUTES:
            remove = True
        elif attribute_local == "href":
            remove = not attribute_value.strip().startswith("#")
        elif "javascript:" in lowered or "vbscript:" in lowered or "data:text/html" in lowered:
            remove = True
        elif attribute_local == "style" and (
            UNSAFE_STYLE_URL.search(attribute_value)
            or "expression(" in lowered
            or "@import" in lowered
        ):
            remove = True
        if remove:
            del element.attrib[name]


def _clean_element(element: Element) -> None:
    _clean_attributes(element)
    for child in list(element):
        if not isinstance(child.tag, str):
            element.remove(child)
            continue
        if local_name(child.tag).lower() in DISALLOWED_ELEMENTS:
            element.remove(child)
            continue
        _clean_element(child)


def sanitize_svg(data: bytes) -> bytes:
    try:
        root = safe_etree.fromstring(data)
    except (ParseError, DefusedXmlException, ValueError) as exc:
        raise AppError(ErrorCode.VALIDATION_FAILED, "Некорректный SVG-файл") from exc
    if local_name(root.tag).lower() != "svg":
        raise AppError(ErrorCode.VALIDATION_FAILED, "Корневой элемент SVG должен быть <svg>")
    _clean_element(root)
    register_namespace("", SVG_NAMESPACE)
    register_namespace("xlink", XLINK_NAMESPACE)
    return bytes(tostring(root, encoding="utf-8", xml_declaration=False))


def prepare_logo(data: bytes) -> tuple[str, bytes, str]:
    if not data:
        raise AppError(ErrorCode.VALIDATION_FAILED, "Файл логотипа пуст")
    if len(data) > MAX_LOGO_BYTES:
        raise AppError(
            ErrorCode.PAYLOAD_TOO_LARGE,
            "Логотип больше 1 МБ",
            details={"max_bytes": MAX_LOGO_BYTES},
        )
    if data.startswith(PNG_SIGNATURE):
        return "image/png", data, hashlib.sha256(data).hexdigest()
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", data, hashlib.sha256(data).hexdigest()
    stripped = data.lstrip(b"\xef\xbb\xbf \t\r\n")
    if stripped.startswith(b"<"):
        sanitized = sanitize_svg(data)
        return "image/svg+xml", sanitized, hashlib.sha256(sanitized).hexdigest()
    raise AppError(
        ErrorCode.VALIDATION_FAILED,
        "Поддерживаются только логотипы PNG, WebP и SVG",
    )
