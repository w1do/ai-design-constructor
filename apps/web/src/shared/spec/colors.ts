import type { DesignTokens, DesignSystemSpec } from "./schema";

type Rgb = [number, number, number];

export function normalizeHex(value: string): string {
  const hex = value.trim().toLowerCase();
  if (hex.length === 4) {
    return `#${hex[1]}${hex[1]}${hex[2]}${hex[2]}${hex[3]}${hex[3]}`;
  }
  return hex.slice(0, 7);
}

export function hexToRgb(value: string): Rgb | null {
  const hex = normalizeHex(value);
  if (!/^#[0-9a-f]{6}$/.test(hex)) {
    return null;
  }
  return [
    Number.parseInt(hex.slice(1, 3), 16),
    Number.parseInt(hex.slice(3, 5), 16),
    Number.parseInt(hex.slice(5, 7), 16),
  ];
}

function channel(value: number): number {
  const ratio = value / 255;
  return ratio <= 0.03928 ? ratio / 12.92 : ((ratio + 0.055) / 1.055) ** 2.4;
}

export function relativeLuminance(rgb: Rgb): number {
  return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2]);
}

export function contrastRatio(foreground: string, background: string): number {
  const fg = hexToRgb(foreground);
  const bg = hexToRgb(background);
  if (!fg || !bg) {
    return 1;
  }
  const light = Math.max(relativeLuminance(fg), relativeLuminance(bg));
  const dark = Math.min(relativeLuminance(fg), relativeLuminance(bg));
  return Math.round(((light + 0.05) / (dark + 0.05)) * 100) / 100;
}

export type ContrastPair = "textOnBackground" | "mutedOnBackground" | "onPrimaryOnPrimary";

export interface ContrastIssue {
  pair: ContrastPair;
  ratio: number;
  required: number;
  foregroundPath: string;
  backgroundPath: string;
}

export const minimumTextContrast = 4.5;

export interface ContrastCheck {
  pair: ContrastPair;
  ratio: number;
  foregroundPath: string;
  backgroundPath: string;
}

export function contrastChecks(colors: DesignTokens["colors"]): ContrastCheck[] {
  const pairs: Array<[ContrastPair, string, string, string, string]> = [
    [
      "textOnBackground",
      colors.text,
      colors.background,
      "/tokens/colors/text",
      "/tokens/colors/background",
    ],
    [
      "mutedOnBackground",
      colors.textMuted,
      colors.background,
      "/tokens/colors/textMuted",
      "/tokens/colors/background",
    ],
    [
      "onPrimaryOnPrimary",
      colors.onPrimary,
      colors.primary,
      "/tokens/colors/onPrimary",
      "/tokens/colors/primary",
    ],
  ];
  return pairs.map(([pair, foreground, background, foregroundPath, backgroundPath]) => ({
    pair,
    ratio: contrastRatio(foreground, background),
    foregroundPath,
    backgroundPath,
  }));
}

export function contrastIssues(spec: DesignSystemSpec): ContrastIssue[] {
  return contrastChecks(spec.tokens.colors)
    .filter((check) => check.ratio < minimumTextContrast)
    .map((check) => ({
      ...check,
      required: minimumTextContrast,
    }));
}

export function contrastFor(spec: DesignSystemSpec): Record<ContrastPair, number> {
  const checks = contrastChecks(spec.tokens.colors);
  return {
    textOnBackground: checks[0].ratio,
    mutedOnBackground: checks[1].ratio,
    onPrimaryOnPrimary: checks[2].ratio,
  };
}
