import io
import statistics
import warnings
from collections import Counter
from collections.abc import Sequence
from typing import cast

from PIL import Image, ImageFilter, ImageStat, UnidentifiedImageError

from .colors import contrast_ratio, parse_color, relative_luminance
from .models import (
    ANIMATION_NAMES,
    MAX_REFERENCES,
    AnimationName,
    Density,
    PaletteColor,
    ReferenceAnalysis,
    ShapeTraits,
    TypographyTraits,
)

MAX_REFERENCE_BYTES = 10 * 1024 * 1024
MAX_REFERENCE_PIXELS = 24_000_000
PALETTE_SIZE = 6
PREVIEW_SIZE = (128, 128)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"

Image.MAX_IMAGE_PIXELS = MAX_REFERENCE_PIXELS


class ReferenceValidationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


def _detect_format(data: bytes) -> str:
    if data.startswith(PNG_MAGIC):
        return "png"
    if data.startswith(JPEG_MAGIC):
        return "jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    raise ReferenceValidationError(
        "unsupported_format",
        "Поддерживаются только изображения PNG, JPEG и WebP",
    )


def validate_reference_bytes(data: bytes) -> str:
    if not data:
        raise ReferenceValidationError("empty_file", "Файл пустой")
    if len(data) > MAX_REFERENCE_BYTES:
        raise ReferenceValidationError(
            "file_too_large",
            f"Размер файла больше {MAX_REFERENCE_BYTES // (1024 * 1024)} МБ",
        )
    return _detect_format(data)


def validate_reference_batch(files: Sequence[bytes]) -> list[bytes]:
    if len(files) > MAX_REFERENCES:
        raise ReferenceValidationError(
            "too_many_references",
            f"Принять можно не больше {MAX_REFERENCES} референсов",
        )
    for data in files:
        validate_reference_bytes(data)
    return list(files)


def _to_rgb(image: Image.Image) -> Image.Image:
    has_alpha = image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info)
    if has_alpha:
        rgba = image.convert("RGBA")
        canvas = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(canvas, rgba).convert("RGB")
    return image.convert("RGB")


def _hex_from_rgb(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def _chroma(rgb: tuple[int, int, int]) -> float:
    return (max(rgb) - min(rgb)) / 255


def _load_preview(data: bytes, expected_format: str) -> Image.Image:
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            with Image.open(io.BytesIO(data)) as image:
                detected = (image.format or "").lower()
                if detected != expected_format:
                    raise ReferenceValidationError(
                        "format_mismatch",
                        "Содержимое изображения не совпадает с его сигнатурой",
                    )
                width, height = image.size
                if width <= 0 or height <= 0:
                    raise ReferenceValidationError(
                        "invalid_image",
                        "Некорректный размер изображения",
                    )
                if width * height > MAX_REFERENCE_PIXELS:
                    raise ReferenceValidationError(
                        "decompression_bomb",
                        "Изображение слишком большое по числу пикселей",
                    )
                image.load()
                rgb = _to_rgb(image)
        except ReferenceValidationError:
            raise
        except Image.DecompressionBombError as error:
            raise ReferenceValidationError(
                "decompression_bomb",
                "Изображение слишком большое по числу пикселей",
            ) from error
        except Image.DecompressionBombWarning as error:
            raise ReferenceValidationError(
                "decompression_bomb",
                "Изображение слишком большое по числу пикселей",
            ) from error
        except (UnidentifiedImageError, OSError, SyntaxError) as error:
            raise ReferenceValidationError(
                "invalid_image",
                "Изображение повреждено или не читается",
            ) from error
    preview = rgb.copy()
    preview.thumbnail(PREVIEW_SIZE)
    return preview


def _palette(preview: Image.Image) -> list[PaletteColor]:
    total = preview.width * preview.height
    quantized = preview.quantize(
        colors=PALETTE_SIZE,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    colors = quantized.convert("RGB").getcolors(maxcolors=PALETTE_SIZE * 64)
    if not colors:
        raise ReferenceValidationError("invalid_image", "Не удалось получить палитру")
    typed_colors = cast(list[tuple[int, tuple[int, int, int]]], colors)
    entries = sorted(typed_colors, key=lambda item: (-item[0], item[1]))
    return [
        PaletteColor(color=_hex_from_rgb(rgb), share=round(count / total, 6))
        for count, rgb in entries[:16]
    ]


def _background_and_text(
    palette: list[PaletteColor],
) -> tuple[str, str]:
    background = palette[0].color
    if len(palette) == 1:
        luminance = relative_luminance(parse_color(background))
        text = "#000000" if luminance > 0.4 else "#ffffff"
        return background, text
    candidates = palette[1:]
    best = max(
        candidates,
        key=lambda item: (contrast_ratio(item.color, background), item.share),
    )
    if contrast_ratio(best.color, background) < 1.5:
        luminance = relative_luminance(parse_color(background))
        return background, "#000000" if luminance > 0.4 else "#ffffff"
    return background, best.color


def _primary_color(palette: list[PaletteColor], background: str, text: str) -> str:
    candidates = [
        item for item in palette if item.color not in {background, text} and item.share >= 0.005
    ]
    if not candidates:
        return text
    best = max(
        candidates,
        key=lambda item: (_chroma(parse_color(item.color)), item.share),
    )
    if _chroma(parse_color(best.color)) < 0.08:
        return text
    return best.color


def _edge_mean(preview: Image.Image) -> float:
    edges = preview.convert("L").filter(ImageFilter.FIND_EDGES)
    return ImageStat.Stat(edges).mean[0]


def _density(edge_mean: float) -> Density:
    if edge_mean >= 12:
        return "compact"
    if edge_mean <= 4:
        return "spacious"
    return "comfortable"


def analyze_reference_image(data: bytes) -> ReferenceAnalysis:
    expected_format = validate_reference_bytes(data)
    preview = _load_preview(data, expected_format)
    palette = _palette(preview)
    background, text = _background_and_text(palette)
    primary = _primary_color(palette, background, text)
    edge_mean = _edge_mean(preview)
    luminance = relative_luminance(parse_color(background))
    return ReferenceAnalysis(
        palette=palette,
        background=background,
        primary=primary,
        text=text,
        typography=TypographyTraits(
            style="sans",
            heading_scale=1.25,
            heading_weight=700 if edge_mean >= 8 else 600,
            body_line_height=1.5,
        ),
        shapes=ShapeTraits(
            radius="rounded",
            elevation="elevated" if luminance < 0.15 else "subtle",
            borders="hairline",
        ),
        density=_density(edge_mean),
        animations=[],
    )


def _most_common[StrValue: str](values: Sequence[StrValue]) -> StrValue:
    return Counter(values).most_common(1)[0][0]


def aggregate_reference_analyses(analyses: Sequence[ReferenceAnalysis]) -> ReferenceAnalysis:
    if not analyses:
        raise ReferenceValidationError("empty_batch", "Нет референсов для агрегации")
    if len(analyses) > MAX_REFERENCES:
        raise ReferenceValidationError(
            "too_many_references",
            f"Принять можно не больше {MAX_REFERENCES} референсов",
        )
    weights: dict[str, float] = {}
    for analysis in analyses:
        for entry in analysis.palette:
            weights[entry.color] = weights.get(entry.color, 0.0) + entry.share
    total_weight = sum(weights.values()) or 1.0
    palette = [
        PaletteColor(color=color, share=round(weight / total_weight, 6))
        for color, weight in sorted(weights.items(), key=lambda item: (-item[1], item[0]))[:16]
    ]
    animation_counts: Counter[AnimationName] = Counter()
    for analysis in analyses:
        animation_counts.update(analysis.animations)
    animations = sorted(
        animation_counts,
        key=lambda name: (-animation_counts[name], ANIMATION_NAMES.index(name)),
    )[:3]
    traits = [analysis.typography for analysis in analyses]
    shapes = [analysis.shapes for analysis in analyses]
    return ReferenceAnalysis(
        palette=palette,
        background=_most_common([analysis.background for analysis in analyses]),
        primary=_most_common([analysis.primary for analysis in analyses]),
        text=_most_common([analysis.text for analysis in analyses]),
        typography=TypographyTraits(
            style=_most_common([trait.style for trait in traits]),
            heading_scale=statistics.median([trait.heading_scale for trait in traits]),
            heading_weight=round(statistics.median([trait.heading_weight for trait in traits])),
            body_line_height=statistics.median([trait.body_line_height for trait in traits]),
        ),
        shapes=ShapeTraits(
            radius=_most_common([shape.radius for shape in shapes]),
            elevation=_most_common([shape.elevation for shape in shapes]),
            borders=_most_common([shape.borders for shape in shapes]),
        ),
        density=_most_common([analysis.density for analysis in analyses]),
        animations=animations,
    )
