import re
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
    model_validator,
)

from .colors import Color
from .units import (
    Easing,
    FontFamily,
    FontSizeValue,
    FullRadiusValue,
    MotionDuration,
    RadiusValue,
    RingLength,
    ShadowLength,
    SpacingValue,
    TouchTargetLength,
    parse_length,
)

CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _validate_plain_text(value: str) -> str:
    if CONTROL_CHARACTERS.search(value):
        raise ValueError("Значение содержит управляющие символы")
    return value


PlainText = Annotated[str, AfterValidator(_validate_plain_text)]

ProjectType = Literal[
    "saas",
    "ecommerce",
    "portfolio",
    "agency",
    "landing",
    "real_estate",
    "blog",
    "dashboard",
    "services",
    "other",
]

PROJECT_TYPES: tuple[ProjectType, ...] = (
    "saas",
    "ecommerce",
    "portfolio",
    "agency",
    "landing",
    "real_estate",
    "blog",
    "dashboard",
    "services",
    "other",
)

Tag = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,30}$")]

ComponentName = Literal[
    "Button",
    "Input",
    "Select",
    "Switch",
    "Card",
    "Badge",
    "Navbar",
    "Hero",
    "FeatureGrid",
    "PricingCards",
    "Accordion",
    "Modal",
    "Tabs",
    "Table",
    "Toast",
    "Footer",
    "Form",
    "Dropdown",
    "Tooltip",
    "Avatar",
]

StateName = Literal["hover", "active", "focus", "disabled", "loading", "error"]
REQUIRED_STATES: tuple[StateName, ...] = ("hover", "focus", "disabled", "loading", "error")
ALL_STATES: tuple[StateName, ...] = (
    "hover",
    "active",
    "focus",
    "disabled",
    "loading",
    "error",
)

AnimationName = Literal["fade-in", "slide-up", "scale-in", "pulse", "shimmer", "spin"]
ANIMATION_NAMES: tuple[AnimationName, ...] = (
    "fade-in",
    "slide-up",
    "scale-in",
    "pulse",
    "shimmer",
    "spin",
)

AssetSource = Literal["media-assets", "fallback", "builtin"]
ASSET_SOURCES: tuple[AssetSource, ...] = ("media-assets", "fallback", "builtin")
AssetType = Literal["icon", "illustration", "gradient", "background", "decor"]
ASSET_TYPES: tuple[AssetType, ...] = ("icon", "illustration", "gradient", "background", "decor")
VisualAnimation = Literal[
    "none",
    "hover-lift",
    "hover-glow",
    "border-sweep",
    "fade-in",
    "scale-pop",
    "3d-press",
    "slide-up",
    "scale-in",
    "pulse",
    "shimmer",
    "spin",
]
VISUAL_ANIMATIONS: tuple[VisualAnimation, ...] = (
    "none",
    "hover-lift",
    "hover-glow",
    "border-sweep",
    "fade-in",
    "scale-pop",
    "3d-press",
    "slide-up",
    "scale-in",
    "pulse",
    "shimmer",
    "spin",
)

Density = Literal["compact", "comfortable", "spacious"]
TypographyStyle = Literal["sans", "serif", "mono", "display", "mixed"]
ConflictResolution = Literal["reference_wins", "prompt_wins"]

VariantName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,29}$")]
AriaAttribute = Annotated[str, StringConstraints(pattern=r"^aria-[a-z]+$")]
TokenPath = Annotated[
    str,
    StringConstraints(
        pattern=(
            r"^(?:colors|typography|spacing|radii|shadows|motion|breakpoints)"
            r"(?:\.[A-Za-z0-9_-]+)+$"
        )
    ),
]

COMPONENT_VARIANTS: dict[ComponentName, tuple[str, ...]] = {
    "Button": ("primary", "secondary", "ghost", "danger", "outline"),
    "Input": ("default", "filled", "invalid"),
    "Select": ("default", "filled", "invalid"),
    "Switch": ("default", "compact"),
    "Card": ("default", "elevated", "outlined", "interactive"),
    "Badge": ("default", "primary", "success", "warning", "danger", "outline"),
    "Navbar": ("default", "centered", "transparent"),
    "Hero": ("split", "centered", "minimal"),
    "FeatureGrid": ("cards", "list", "icons"),
    "PricingCards": ("three-tier", "two-tier", "compact"),
    "Accordion": ("default", "contained", "separated"),
    "Modal": ("dialog", "drawer", "confirm"),
    "Tabs": ("underline", "pills", "contained"),
    "Table": ("default", "striped", "compact"),
    "Toast": ("info", "success", "warning", "danger"),
    "Footer": ("simple", "columns", "compact"),
    "Form": ("stacked", "inline", "grid"),
    "Dropdown": ("default", "mega", "context"),
    "Tooltip": ("dark", "light", "accent"),
    "Avatar": ("image", "initials", "group"),
}

MIN_COMPONENTS = 12
MIN_DEMO_COMPONENTS = 10
MAX_REFERENCES = 50


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Meta(StrictModel):
    name: Annotated[PlainText, Field(min_length=1, max_length=120)]
    project_type: ProjectType
    description: Annotated[PlainText, Field(max_length=1000)] = ""
    version: Annotated[str, StringConstraints(pattern=r"^\d+\.\d+\.\d+$")]
    schema_version: Literal["1.0"] = "1.0"
    default_theme: Literal["light", "dark"] = "light"
    tags: Annotated[list[Tag], Field(max_length=20)] = Field(default_factory=list)


class ColorScheme(StrictModel):
    background: Color
    surface: Color
    surface_elevated: Color
    text_primary: Color
    text_secondary: Color
    text_muted: Color
    primary: Color
    primary_hover: Color
    primary_foreground: Color
    secondary: Color
    secondary_foreground: Color
    border: Color
    success: Color
    warning: Color
    danger: Color
    focus_ring: Color
    overlay: Color


class ColorTokens(StrictModel):
    light: ColorScheme
    dark: ColorScheme


class FontFamilies(StrictModel):
    heading: FontFamily
    body: FontFamily
    mono: FontFamily


FontSizeKey = Literal["xs", "sm", "base", "lg", "xl", "2xl", "3xl", "4xl"]
LineHeightKey = Literal["tight", "snug", "normal", "relaxed"]
FontWeightKey = Literal["regular", "medium", "semibold", "bold"]
LineHeight = Annotated[float, Field(ge=1.0, le=3.0)]
FontWeight = Annotated[int, Field(ge=100, le=900, multiple_of=100)]
FONT_SIZE_KEYS: tuple[FontSizeKey, ...] = ("xs", "sm", "base", "lg", "xl", "2xl", "3xl", "4xl")
LINE_HEIGHT_KEYS: tuple[LineHeightKey, ...] = ("tight", "snug", "normal", "relaxed")
FONT_WEIGHT_KEYS: tuple[FontWeightKey, ...] = ("regular", "medium", "semibold", "bold")


def _font_size_px(value: str) -> float:
    number, unit = parse_length(value)
    return number * 16 if unit in {"rem", "em"} else number


class TypographyTokens(StrictModel):
    families: FontFamilies
    sizes: dict[FontSizeKey, FontSizeValue]
    line_heights: dict[LineHeightKey, LineHeight]
    weights: dict[FontWeightKey, FontWeight]

    @field_validator("sizes")
    @classmethod
    def _check_sizes(cls, value: dict[FontSizeKey, str]) -> dict[FontSizeKey, str]:
        missing = [key for key in FONT_SIZE_KEYS if key not in value]
        if missing:
            raise ValueError("Не заданы размеры шрифта: " + ", ".join(missing))
        pixels = [_font_size_px(value[key]) for key in FONT_SIZE_KEYS]
        if any(left >= right for left, right in zip(pixels, pixels[1:], strict=False)):
            raise ValueError("Размеры шрифта должны возрастать от xs к 4xl")
        return value

    @field_validator("line_heights")
    @classmethod
    def _check_line_heights(cls, value: dict[LineHeightKey, float]) -> dict[LineHeightKey, float]:
        missing = [key for key in LINE_HEIGHT_KEYS if key not in value]
        if missing:
            raise ValueError("Не заданы межстрочные интервалы: " + ", ".join(missing))
        return value

    @field_validator("weights")
    @classmethod
    def _check_weights(cls, value: dict[FontWeightKey, int]) -> dict[FontWeightKey, int]:
        missing = [key for key in FONT_WEIGHT_KEYS if key not in value]
        if missing:
            raise ValueError("Не заданы насыщенности шрифта: " + ", ".join(missing))
        return value


class SpacingTokens(StrictModel):
    none: SpacingValue
    xs: SpacingValue
    sm: SpacingValue
    md: SpacingValue
    lg: SpacingValue
    xl: SpacingValue
    xxl: SpacingValue
    xxxl: SpacingValue


class Radii(StrictModel):
    none: RadiusValue
    sm: RadiusValue
    md: RadiusValue
    lg: RadiusValue
    xl: RadiusValue
    full: FullRadiusValue

    @field_validator("none")
    @classmethod
    def _check_none(cls, value: str) -> str:
        if parse_length(value)[0] != 0:
            raise ValueError("Радиус none должен быть нулевым")
        return value


class ShadowSpec(StrictModel):
    offset_x: ShadowLength
    offset_y: ShadowLength
    blur: ShadowLength
    spread: ShadowLength
    color: Color
    opacity: Annotated[float, Field(ge=0, le=1)]


class Shadows(StrictModel):
    sm: ShadowSpec
    md: ShadowSpec
    lg: ShadowSpec
    xl: ShadowSpec
    glow: ShadowSpec | None = None


class MotionDurations(StrictModel):
    fast: MotionDuration
    normal: MotionDuration
    slow: MotionDuration


class MotionEasings(StrictModel):
    standard: Easing
    emphasized: Easing


class MotionTokens(StrictModel):
    durations: MotionDurations
    easings: MotionEasings
    animations: Annotated[list[AnimationName], Field(min_length=1, max_length=6)]

    @field_validator("animations")
    @classmethod
    def _check_animations(cls, value: list[AnimationName]) -> list[AnimationName]:
        if len(set(value)) != len(value):
            raise ValueError("Анимации не должны повторяться")
        return value


class Breakpoints(StrictModel):
    mobile: Annotated[int, Field(ge=320, le=3840)]
    tablet: Annotated[int, Field(ge=320, le=3840)]
    desktop: Annotated[int, Field(ge=320, le=3840)]
    wide: Annotated[int, Field(ge=320, le=3840)]

    @model_validator(mode="after")
    def _ascending(self) -> Self:
        if not self.mobile < self.tablet < self.desktop < self.wide:
            raise ValueError("Брейкпоинты должны возрастать: mobile < tablet < desktop < wide")
        return self


class TokenSet(StrictModel):
    colors: ColorTokens
    typography: TypographyTokens
    spacing: SpacingTokens
    radii: Radii
    shadows: Shadows
    motion: MotionTokens
    breakpoints: Breakpoints


class TypographyTraits(StrictModel):
    style: TypographyStyle
    heading_scale: Annotated[float, Field(ge=1.0, le=2.0)]
    heading_weight: Annotated[int, Field(ge=400, le=900, multiple_of=100)]
    body_line_height: Annotated[float, Field(ge=1.2, le=2.0)]


class ShapeTraits(StrictModel):
    radius: Literal["sharp", "soft", "rounded", "pill"]
    elevation: Literal["flat", "subtle", "elevated"]
    borders: Literal["none", "hairline", "visible"]


class PaletteColor(StrictModel):
    color: Color
    share: Annotated[float, Field(ge=0, le=1)]


class ReferenceAnalysis(StrictModel):
    palette: Annotated[list[PaletteColor], Field(min_length=1, max_length=16)]
    background: Color
    primary: Color
    text: Color
    typography: TypographyTraits
    shapes: ShapeTraits
    density: Density
    animations: Annotated[list[AnimationName], Field(max_length=6)] = Field(default_factory=list)


class ConflictNote(StrictModel):
    field: Annotated[PlainText, Field(min_length=1, max_length=80)]
    reference_value: Annotated[PlainText, Field(max_length=400)] = ""
    prompt_value: Annotated[PlainText, Field(max_length=400)] = ""
    resolution: ConflictResolution
    note: Annotated[PlainText, Field(max_length=400)] = ""


class ReferencesSummary(StrictModel):
    count: Annotated[int, Field(ge=0, le=MAX_REFERENCES)]
    analysis: ReferenceAnalysis | None = None
    conflicts: Annotated[list[ConflictNote], Field(max_length=30)] = Field(default_factory=list)


class ComponentA11y(StrictModel):
    role: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
    aria: Annotated[list[AriaAttribute], Field(min_length=1, max_length=20)]
    keyboard: Annotated[PlainText, Field(min_length=1, max_length=300)]
    min_contrast: Annotated[float, Field(ge=4.5, le=21.0)]


class ResponsiveRules(StrictModel):
    mobile: Annotated[PlainText, Field(min_length=1, max_length=300)]
    tablet: Annotated[PlainText, Field(min_length=1, max_length=300)]
    desktop: Annotated[PlainText, Field(min_length=1, max_length=300)]
    wide: Annotated[PlainText, Field(min_length=1, max_length=300)]


class AssetRef(StrictModel):
    id: Annotated[PlainText, Field(min_length=1, max_length=200)]
    url: Annotated[PlainText, Field(max_length=2000)] | None = None
    source: AssetSource
    type: AssetType
    alt: Annotated[PlainText, Field(max_length=500)] | None = None
    fallback_reason: Annotated[PlainText, Field(max_length=500)] | None = None


BackgroundValue = AssetRef | Annotated[PlainText, Field(min_length=1, max_length=1000)]


class ComponentVisual(StrictModel):
    icon: AssetRef | None = None
    background: BackgroundValue | None = None
    shadow: Annotated[PlainText, Field(min_length=1, max_length=500)] | None = None
    blur: bool = False
    animation: VisualAnimation = "none"
    typography_accent: Annotated[PlainText, Field(min_length=1, max_length=200)] | None = None


class ComponentSpec(StrictModel):
    name: ComponentName
    description: Annotated[PlainText, Field(min_length=1, max_length=500)]
    variants: Annotated[list[VariantName], Field(min_length=1, max_length=20)]
    states: Annotated[list[StateName], Field(min_length=5, max_length=6)]
    a11y: ComponentA11y
    responsive: ResponsiveRules
    tokens: Annotated[list[TokenPath], Field(min_length=1, max_length=30)]
    assets: list[AssetRef] = Field(default_factory=list)
    visual: ComponentVisual | None = None

    @field_validator("variants")
    @classmethod
    def _check_variants(cls, value: list[str], info: ValidationInfo) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("Варианты не должны повторяться")
        name = info.data.get("name")
        if name is None:
            return value
        allowed = COMPONENT_VARIANTS[name]
        unknown = [variant for variant in value if variant not in allowed]
        if unknown:
            raise ValueError(
                f"Недопустимые варианты для {name}: {', '.join(unknown)}. "
                f"Допустимо: {', '.join(allowed)}"
            )
        return value

    @field_validator("states")
    @classmethod
    def _check_states(cls, value: list[StateName]) -> list[StateName]:
        if len(set(value)) != len(value):
            raise ValueError("Состояния не должны повторяться")
        missing = [state for state in REQUIRED_STATES if state not in value]
        if missing:
            raise ValueError("Не заданы обязательные состояния: " + ", ".join(missing))
        return value


class PageSection(StrictModel):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
    title: Annotated[PlainText, Field(min_length=1, max_length=120)]
    component: ComponentName
    variant: VariantName
    order: Annotated[int, Field(ge=0, le=200)]
    purpose: Annotated[PlainText, Field(min_length=1, max_length=300)]


CompositionRule = Annotated[PlainText, Field(min_length=1, max_length=500)]


class PageComposition(StrictModel):
    sections: Annotated[list[PageSection], Field(min_length=1, max_length=40)]
    rules: Annotated[list[CompositionRule], Field(min_length=1, max_length=20)]


class AccessibilitySpec(StrictModel):
    min_contrast: Annotated[float, Field(ge=4.5, le=21.0)]
    focus_visible: bool
    reduced_motion: bool
    focus_ring_width: RingLength
    focus_ring_offset: RingLength
    touch_target_min: TouchTargetLength
    skip_link: bool = True

    @field_validator("focus_visible", "reduced_motion")
    @classmethod
    def _must_be_enabled(cls, value: bool, info: ValidationInfo) -> bool:
        if not value:
            raise ValueError(f"{info.field_name} должен быть true")
        return value


class DesignSystemSpec(StrictModel):
    meta: Meta
    tokens: TokenSet
    components: Annotated[list[ComponentSpec], Field(min_length=1, max_length=64)]
    page_composition: PageComposition
    accessibility: AccessibilitySpec
    references_summary: ReferencesSummary
