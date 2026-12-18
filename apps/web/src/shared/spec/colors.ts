import type { ColorScheme, DesignSystemSpec } from "./schema";

type Rgb = [number, number, number];

export const hexColorPattern = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/;
export const oklchColorPattern =
  /^oklch\(\s*(\d+(?:\.\d+)?%?|\.\d+%?)\s+(\d+(?:\.\d+)?|\.\d+)\s+(-?\d+(?:\.\d+)?|\.\d+)(?:deg)?\s*\)$/;

function clampChannel(value: number): number {
  return Math.min(1, Math.max(0, value));
}

function linearToSrgb(value: number): number {
  const gamma = 0.0031308;
  const encoded = value <= gamma ? 12.92 * value : 1.055 * value ** (1 / 2.4) - 0.055;
  return Math.round(clampChannel(encoded) * 255);
}

function oklchToRgb(lightness: number, chroma: number, hue: number): Rgb {
  const radians = (hue * Math.PI) / 180;
  const a = chroma * Math.cos(radians);
  const b = chroma * Math.sin(radians);
  const lRoot = lightness + 0.3963377774 * a + 0.2158037573 * b;
  const mRoot = lightness - 0.1055613458 * a - 0.0638541728 * b;
  const sRoot = lightness - 0.0894841775 * a - 1.291485548 * b;
  const lCube = lRoot ** 3;
  const mCube = mRoot ** 3;
  const sCube = sRoot ** 3;
  const red = 4.0767416621 * lCube - 3.3077115913 * mCube + 0.2309699292 * sCube;
  const green = -1.2684380046 * lCube + 2.6097574011 * mCube - 0.3413193965 * sCube;
  const blue = -0.0041960863 * lCube - 0.7034186147 * mCube + 1.707614701 * sCube;
  return [
    linearToSrgb(clampChannel(red)),
    linearToSrgb(clampChannel(green)),
    linearToSrgb(clampChannel(blue)),
  ];
}

export function isValidColor(value: string): boolean {
  return parseColor(value) !== null;
}

export function parseColor(value: string): Rgb | null {
  const trimmed = value.trim();
  if (hexColorPattern.test(trimmed)) {
    const digits = trimmed.slice(1);
    const full =
      digits.length === 3
        ? digits
            .split("")
            .map((item) => item + item)
            .join("")
        : digits;
    return [
      Number.parseInt(full.slice(0, 2), 16),
      Number.parseInt(full.slice(2, 4), 16),
      Number.parseInt(full.slice(4, 6), 16),
    ];
  }
  const match = oklchColorPattern.exec(trimmed);
  if (!match) {
    return null;
  }
  const rawLightness = match[1] ?? "";
  const rawChroma = match[2] ?? "";
  const rawHue = match[3] ?? "";
  const lightness = rawLightness.endsWith("%")
    ? Number.parseFloat(rawLightness) / 100
    : Number.parseFloat(rawLightness);
  const chroma = Number.parseFloat(rawChroma);
  const hue = Number.parseFloat(rawHue);
  if (lightness < 0 || lightness > 1 || chroma < 0 || chroma > 0.4 || hue < -360 || hue > 360) {
    return null;
  }
  return oklchToRgb(lightness, chroma, hue);
}

export function relativeLuminance(rgb: Rgb): number {
  const channels = rgb.map((item) => {
    const normalized = item / 255;
    return normalized <= 0.04045 ? normalized / 12.92 : ((normalized + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

export function contrastRatio(foreground: string, background: string): number {
  const fg = parseColor(foreground);
  const bg = parseColor(background);
  if (!fg || !bg) {
    return 1;
  }
  const lighter = Math.max(relativeLuminance(fg), relativeLuminance(bg));
  const darker = Math.min(relativeLuminance(fg), relativeLuminance(bg));
  return (lighter + 0.05) / (darker + 0.05);
}

export type ColorPairKey =
  | "text_primary_background"
  | "text_primary_surface"
  | "text_secondary_background"
  | "text_secondary_surface"
  | "text_muted_background"
  | "primary_foreground_primary"
  | "danger_surface"
  | "success_surface"
  | "warning_surface";

export interface ContrastPair {
  key: ColorPairKey;
  foreground: keyof ColorScheme;
  background: keyof ColorScheme;
}

export const contrastPairs: ContrastPair[] = [
  { key: "text_primary_background", foreground: "text_primary", background: "background" },
  { key: "text_primary_surface", foreground: "text_primary", background: "surface" },
  { key: "text_secondary_background", foreground: "text_secondary", background: "background" },
  { key: "text_secondary_surface", foreground: "text_secondary", background: "surface" },
  { key: "text_muted_background", foreground: "text_muted", background: "background" },
  { key: "primary_foreground_primary", foreground: "primary_foreground", background: "primary" },
  { key: "danger_surface", foreground: "danger", background: "surface" },
  { key: "success_surface", foreground: "success", background: "surface" },
  { key: "warning_surface", foreground: "warning", background: "surface" },
];

export type ColorThemeName = "light" | "dark";

export interface ContrastIssue {
  key: ColorPairKey;
  theme: ColorThemeName;
  ratio: number;
  required: number;
  foregroundPath: string;
  backgroundPath: string;
}

export interface ContrastCheck {
  key: ColorPairKey;
  theme: ColorThemeName;
  ratio: number;
  foregroundPath: string;
  backgroundPath: string;
}

export const minimumTextContrast = 4.5;

export function contrastChecks(
  colors: DesignSystemSpec["tokens"]["colors"],
  theme: ColorThemeName,
): ContrastCheck[] {
  const scheme = colors[theme];
  return contrastPairs.map((pair) => ({
    key: pair.key,
    theme,
    ratio: contrastRatio(scheme[pair.foreground], scheme[pair.background]),
    foregroundPath: `/tokens/colors/${theme}/${pair.foreground}`,
    backgroundPath: `/tokens/colors/${theme}/${pair.background}`,
  }));
}

export function contrastIssues(spec: DesignSystemSpec): ContrastIssue[] {
  const required = spec.accessibility.min_contrast;
  const themes: ColorThemeName[] = ["light", "dark"];
  const issues: ContrastIssue[] = [];
  for (const theme of themes) {
    for (const check of contrastChecks(spec.tokens.colors, theme)) {
      if (check.ratio + 1e-9 < required) {
        issues.push({ ...check, required });
      }
    }
  }
  return issues;
}

export function contrastForTheme(spec: DesignSystemSpec, theme: ColorThemeName): ContrastCheck[] {
  return contrastChecks(spec.tokens.colors, theme);
}
