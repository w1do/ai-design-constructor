import math
import re
from typing import Annotated

from pydantic import AfterValidator

HEX_PATTERN = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
OKLCH_PATTERN = re.compile(
    r"^oklch\(\s*(?P<l>\d+(?:\.\d+)?%?|\.\d+%?)\s+"
    r"(?P<c>\d+(?:\.\d+)?|\.\d+)\s+"
    r"(?P<h>-?\d+(?:\.\d+)?|\.\d+)(?:deg)?\s*\)$"
)


def _clamp_channel(value: float) -> float:
    return min(1.0, max(0.0, value))


def _linear_to_srgb(value: float) -> int:
    gamma = 0.0031308
    encoded = 12.92 * value if value <= gamma else 1.055 * (value ** (1 / 2.4)) - 0.055
    return round(_clamp_channel(encoded) * 255)


def _oklch_to_rgb(lightness: float, chroma: float, hue: float) -> tuple[int, int, int]:
    radians = math.radians(hue)
    a = chroma * math.cos(radians)
    b = chroma * math.sin(radians)
    l_root = lightness + 0.3963377774 * a + 0.2158037573 * b
    m_root = lightness - 0.1055613458 * a - 0.0638541728 * b
    s_root = lightness - 0.0894841775 * a - 1.2914855480 * b
    l_cube = l_root**3
    m_cube = m_root**3
    s_cube = s_root**3
    red = 4.0767416621 * l_cube - 3.3077115913 * m_cube + 0.2309699292 * s_cube
    green = -1.2684380046 * l_cube + 2.6097574011 * m_cube - 0.3413193965 * s_cube
    blue = -0.0041960863 * l_cube - 0.7034186147 * m_cube + 1.7076147010 * s_cube
    return (
        _linear_to_srgb(_clamp_channel(red)),
        _linear_to_srgb(_clamp_channel(green)),
        _linear_to_srgb(_clamp_channel(blue)),
    )


def parse_color(value: str) -> tuple[int, int, int]:
    if HEX_PATTERN.match(value):
        digits = value[1:]
        if len(digits) == 3:
            digits = "".join(character * 2 for character in digits)
        return (
            int(digits[0:2], 16),
            int(digits[2:4], 16),
            int(digits[4:6], 16),
        )
    match = OKLCH_PATTERN.match(value)
    if match is None:
        raise ValueError("Цвет должен быть в формате #RGB, #RRGGBB или oklch(L C H)")
    raw_lightness = match.group("l")
    lightness = (
        float(raw_lightness[:-1]) / 100 if raw_lightness.endswith("%") else float(raw_lightness)
    )
    chroma = float(match.group("c"))
    hue = float(match.group("h"))
    if not 0 <= lightness <= 1:
        raise ValueError("Светлота oklch должна быть в диапазоне 0..1 или 0..100%")
    if not 0 <= chroma <= 0.4:
        raise ValueError("Насыщенность oklch должна быть в диапазоне 0..0.4")
    if not -360 <= hue <= 360:
        raise ValueError("Оттенок oklch должен быть в диапазоне -360..360")
    return _oklch_to_rgb(lightness, chroma, hue)


def validate_color(value: str) -> str:
    stripped = value.strip()
    parse_color(stripped)
    if HEX_PATTERN.match(stripped):
        return stripped.lower()
    return stripped


Color = Annotated[str, AfterValidator(validate_color)]


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    channels = []
    for channel in rgb:
        normalized = channel / 255
        channels.append(
            normalized / 12.92 if normalized <= 0.04045 else ((normalized + 0.055) / 1.055) ** 2.4
        )
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: str, second: str) -> float:
    lighter = relative_luminance(parse_color(first))
    darker = relative_luminance(parse_color(second))
    high = max(lighter, darker)
    low = min(lighter, darker)
    return (high + 0.05) / (low + 0.05)


def css_color_with_alpha(value: str, alpha: float) -> str:
    if HEX_PATTERN.match(value):
        red, green, blue = parse_color(value)
        return f"rgba({red}, {green}, {blue}, {alpha:g})"
    match = OKLCH_PATTERN.match(value)
    if match is None:
        raise ValueError("Некорректный цвет")
    lightness = match.group("l")
    chroma = match.group("c")
    hue = match.group("h")
    return f"oklch({lightness} {chroma} {hue} / {alpha:g})"
