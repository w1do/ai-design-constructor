import pytest

from uiforge_design_system.colors import (
    contrast_ratio,
    css_color_with_alpha,
    parse_color,
    validate_color,
)


def test_black_white_contrast_is_maximum() -> None:
    assert contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0, abs=0.01)
    assert contrast_ratio("#ffffff", "#000000") == pytest.approx(21.0, abs=0.01)


def test_gray_on_white_below_aa() -> None:
    assert contrast_ratio("#777777", "#ffffff") == pytest.approx(4.48, abs=0.02)


def test_short_hex_and_normalization() -> None:
    assert parse_color("#FFF") == (255, 255, 255)
    assert validate_color(" #AaBbCc ") == "#aabbcc"


def test_oklch_extremes_reach_maximum_contrast() -> None:
    ratio = contrast_ratio("oklch(1 0 0)", "oklch(0 0 0)")
    assert ratio == pytest.approx(21.0, abs=0.5)


@pytest.mark.parametrize(
    "value",
    [
        "red",
        "#12",
        "#gggggg",
        "#12345",
        "rgb(0, 0, 0)",
        "oklch(1.5 0 0)",
        "oklch(0.5 0.9 100)",
        "oklch(0.5 0.2 400)",
    ],
)
def test_invalid_colors_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        parse_color(value)


def test_css_alpha_hex() -> None:
    assert css_color_with_alpha("#0b0b12", 0.65) == "rgba(11, 11, 18, 0.65)"


def test_css_alpha_oklch() -> None:
    assert css_color_with_alpha("oklch(0.5 0.2 240)", 0.5) == "oklch(0.5 0.2 240 / 0.5)"
