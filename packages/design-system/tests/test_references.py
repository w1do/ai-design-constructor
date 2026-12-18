import io
import struct
import zlib

import pytest
from PIL import Image

from uiforge_design_system import (
    MAX_REFERENCE_BYTES,
    ReferenceValidationError,
    aggregate_reference_analyses,
    analyze_reference_image,
    validate_reference_batch,
)
from uiforge_design_system.models import (
    PaletteColor,
    ReferenceAnalysis,
    ShapeTraits,
    TypographyTraits,
)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def split_image_bytes(image_format: str = "PNG") -> bytes:
    image = Image.new("RGB", (64, 64), (11, 11, 18))
    for x in range(32, 64):
        for y in range(64):
            image.putpixel((x, y), (109, 77, 255))
    buffer = io.BytesIO()
    image.save(buffer, format=image_format)
    return buffer.getvalue()


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    checksum = zlib.crc32(kind + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", checksum)


def bomb_png(width: int, height: int) -> bytes:
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return PNG_SIGNATURE + png_chunk(b"IHDR", header) + png_chunk(b"IEND", b"")


def make_analysis(
    background: str = "#000000",
    primary: str = "#ffffff",
    density: str = "comfortable",
    animations: tuple[str, ...] = (),
) -> ReferenceAnalysis:
    return ReferenceAnalysis(
        palette=[
            PaletteColor(color=background, share=0.6),
            PaletteColor(color=primary, share=0.4),
        ],
        background=background,
        primary=primary,
        text="#ffffff",
        typography=TypographyTraits(
            style="sans",
            heading_scale=1.25,
            heading_weight=700,
            body_line_height=1.5,
        ),
        shapes=ShapeTraits(radius="rounded", elevation="subtle", borders="hairline"),
        density=density,
        animations=list(animations),
    )


def test_analyze_png_extracts_palette() -> None:
    analysis = analyze_reference_image(split_image_bytes())
    colors = {entry.color for entry in analysis.palette}
    assert {"#0b0b12", "#6d4dff"} <= colors
    assert analysis.background == "#0b0b12"
    assert analysis.primary == "#6d4dff"
    assert analysis.text == "#6d4dff"
    assert sum(entry.share for entry in analysis.palette) == pytest.approx(1.0, abs=0.01)
    assert analysis.animations == []


def test_analyze_is_deterministic() -> None:
    data = split_image_bytes()
    assert analyze_reference_image(data) == analyze_reference_image(data)


@pytest.mark.parametrize("image_format", ["JPEG", "WEBP"])
def test_analyze_other_supported_formats(image_format: str) -> None:
    analysis = analyze_reference_image(split_image_bytes(image_format))
    assert analysis.palette
    assert analysis.background in {entry.color for entry in analysis.palette}


def test_validate_batch_accepts_fifty() -> None:
    data = split_image_bytes()
    files = [data] * 50
    assert validate_reference_batch(files) == files


def test_validate_batch_rejects_fifty_one() -> None:
    data = split_image_bytes()
    with pytest.raises(ReferenceValidationError) as caught:
        validate_reference_batch([data] * 51)
    assert caught.value.code == "too_many_references"


def test_validate_batch_rejects_bad_member() -> None:
    data = split_image_bytes()
    with pytest.raises(ReferenceValidationError) as caught:
        validate_reference_batch([data, b"GIF89a" + b"\x00" * 32])
    assert caught.value.code == "unsupported_format"


def test_unsupported_format_rejected() -> None:
    with pytest.raises(ReferenceValidationError) as caught:
        analyze_reference_image(b"GIF89a" + b"\x00" * 64)
    assert caught.value.code == "unsupported_format"


def test_empty_file_rejected() -> None:
    with pytest.raises(ReferenceValidationError) as caught:
        analyze_reference_image(b"")
    assert caught.value.code == "empty_file"


def test_oversized_file_rejected() -> None:
    data = PNG_SIGNATURE + b"\x00" * (MAX_REFERENCE_BYTES + 1)
    with pytest.raises(ReferenceValidationError) as caught:
        analyze_reference_image(data)
    assert caught.value.code == "file_too_large"


@pytest.mark.parametrize("size", [(30000, 30000), (5000, 5000)])
def test_decompression_bomb_rejected(size: tuple[int, int]) -> None:
    with pytest.raises(ReferenceValidationError) as caught:
        analyze_reference_image(bomb_png(*size))
    assert caught.value.code == "decompression_bomb"


def test_corrupt_png_rejected() -> None:
    with pytest.raises(ReferenceValidationError) as caught:
        analyze_reference_image(PNG_SIGNATURE + b"broken" * 32)
    assert caught.value.code == "invalid_image"


def test_aggregate_empty_batch_rejected() -> None:
    with pytest.raises(ReferenceValidationError) as caught:
        aggregate_reference_analyses([])
    assert caught.value.code == "empty_batch"


def test_aggregate_too_many_rejected() -> None:
    analyses = [make_analysis()] * 51
    with pytest.raises(ReferenceValidationError) as caught:
        aggregate_reference_analyses(analyses)
    assert caught.value.code == "too_many_references"


def test_aggregate_combines_analyses() -> None:
    first = make_analysis(
        background="#000000",
        primary="#111111",
        density="compact",
        animations=("pulse", "fade-in"),
    )
    second = make_analysis(
        background="#000000",
        primary="#222222",
        density="compact",
        animations=("fade-in",),
    )
    third = make_analysis(
        background="#ffffff",
        primary="#333333",
        density="spacious",
        animations=("slide-up",),
    )
    aggregated = aggregate_reference_analyses([first, second, third])
    assert aggregated.background == "#000000"
    assert aggregated.primary == "#111111"
    assert aggregated.density == "compact"
    assert aggregated.animations == ["fade-in", "slide-up", "pulse"]
    assert aggregated.palette[0].color == "#000000"
    assert sum(entry.share for entry in aggregated.palette) == pytest.approx(1.0, abs=0.01)
