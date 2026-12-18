import re
from typing import Annotated

from pydantic import AfterValidator

LENGTH_PATTERN = re.compile(r"^(?:0|(?P<number>\d+(?:\.\d+)?)(?P<unit>px|rem|em|%))$")
DURATION_PATTERN = re.compile(r"^(?:0|(?P<number>\d+(?:\.\d+)?)(?P<unit>ms|s))$")
FONT_FAMILY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ,-]*$")
CUBIC_BEZIER_PATTERN = re.compile(
    r"^cubic-bezier\(\s*(?P<x1>-?\d*\.?\d+),\s*(?P<y1>-?\d*\.?\d+),\s*"
    r"(?P<x2>-?\d*\.?\d+),\s*(?P<y2>-?\d*\.?\d+)\s*\)$"
)
EASING_KEYWORDS = frozenset({"linear", "ease", "ease-in", "ease-out", "ease-in-out"})


def parse_length(value: str) -> tuple[float, str]:
    match = LENGTH_PATTERN.match(value)
    if match is None:
        raise ValueError("Длина должна быть числом с единицей px, rem, em или %")
    if value == "0":
        return 0.0, "px"
    return float(match.group("number")), match.group("unit")


def validate_length(value: str) -> str:
    parse_length(value)
    return value


def parse_duration(value: str) -> tuple[float, str]:
    match = DURATION_PATTERN.match(value)
    if match is None:
        raise ValueError("Длительность должна быть числом с единицей ms или s")
    if value == "0":
        return 0.0, "ms"
    return float(match.group("number")), match.group("unit")


def validate_duration(value: str) -> str:
    parse_duration(value)
    return value


def _to_px(value: str) -> float:
    number, unit = parse_length(value)
    if unit == "rem" or unit == "em":
        return number * 16
    if unit == "%":
        return number
    return number


def _length_validator(
    minimum: float,
    maximum: float,
    units: tuple[str, ...] = ("px", "rem", "em"),
) -> AfterValidator:
    def check(value: str) -> str:
        parse_length(value)
        _, unit = parse_length(value)
        if unit not in units:
            raise ValueError(f"Единица {unit} недопустима для этого токена")
        pixels = _to_px(value)
        if not minimum <= pixels <= maximum:
            raise ValueError(f"Значение должно быть в диапазоне {minimum:g}..{maximum:g}px")
        return value

    return AfterValidator(check)


def _duration_validator(minimum_ms: float, maximum_ms: float) -> AfterValidator:
    def check(value: str) -> str:
        number, unit = parse_duration(value)
        milliseconds = number * 1000 if unit == "s" else number
        if not minimum_ms <= milliseconds <= maximum_ms:
            raise ValueError(
                f"Длительность должна быть в диапазоне {minimum_ms:g}..{maximum_ms:g}ms"
            )
        return value

    return AfterValidator(check)


def validate_easing(value: str) -> str:
    stripped = value.strip()
    if stripped in EASING_KEYWORDS:
        return stripped
    match = CUBIC_BEZIER_PATTERN.match(stripped)
    if match is None:
        raise ValueError("Кривая должна быть ключевым словом или cubic-bezier")
    x1 = float(match.group("x1"))
    y1 = float(match.group("y1"))
    x2 = float(match.group("x2"))
    y2 = float(match.group("y2"))
    if not 0 <= x1 <= 1 or not 0 <= x2 <= 1:
        raise ValueError("X-координаты cubic-bezier должны быть в диапазоне 0..1")
    if not -2 <= y1 <= 3 or not -2 <= y2 <= 3:
        raise ValueError("Y-координаты cubic-bezier должны быть в диапазоне -2..3")
    return f"cubic-bezier({x1:g}, {y1:g}, {x2:g}, {y2:g})"


Easing = Annotated[str, AfterValidator(validate_easing)]


def validate_font_family(value: str) -> str:
    stripped = value.strip()
    if not FONT_FAMILY_PATTERN.match(stripped):
        raise ValueError(
            "Семейство шрифтов допускает только буквы, цифры, пробелы, запятые и дефис"
        )
    if len(stripped) > 120:
        raise ValueError("Семейство шрифтов длиннее 120 символов")
    return stripped


FontFamily = Annotated[str, AfterValidator(validate_font_family)]

SpacingValue = Annotated[str, _length_validator(0, 256)]
FontSizeValue = Annotated[str, _length_validator(8, 128, ("px", "rem"))]
RadiusValue = Annotated[str, _length_validator(0, 64, ("px", "rem"))]
FullRadiusValue = Annotated[str, _length_validator(64, 10000, ("px", "rem"))]
ShadowLength = Annotated[str, _length_validator(0, 200, ("px", "rem"))]
RingLength = Annotated[str, _length_validator(0, 16, ("px", "rem"))]
TouchTargetLength = Annotated[str, _length_validator(32, 96, ("px", "rem"))]
MotionDuration = Annotated[str, _duration_validator(1, 5000)]
