import { ru } from "@/shared/config/ru";
import {
  colorSchemeKeys,
  fontSizeKeys,
  spacingKeys,
  type DesignTokens,
} from "@/shared/spec/schema";

export interface TokenFieldConfig {
  id: string;
  label: string;
  path: string;
  kind: "color" | "text" | "number";
  unit?: string;
  value: (tokens: DesignTokens) => string | number;
}

export interface TokenGroup {
  id: string;
  title: string;
  fields: TokenFieldConfig[];
}

const e = ru.studio.editor;

const colorLabels: Record<string, string> = {
  background: e.fieldBackground,
  surface: e.fieldSurface,
  surface_elevated: e.fieldSurfaceElevated,
  text_primary: e.fieldTextPrimary,
  text_secondary: e.fieldTextSecondary,
  text_muted: e.fieldTextMuted,
  primary: e.fieldPrimary,
  primary_hover: e.fieldPrimaryHover,
  primary_foreground: e.fieldPrimaryForeground,
  secondary: e.fieldSecondary,
  secondary_foreground: e.fieldSecondary,
  border: e.fieldBorder,
  success: e.fieldSuccess,
  warning: e.fieldWarning,
  danger: e.fieldDanger,
  focus_ring: e.fieldPrimary,
  overlay: e.fieldBackground,
};

const colorGroupKeys: Array<(typeof colorSchemeKeys)[number]> = [
  "background",
  "surface",
  "surface_elevated",
  "text_primary",
  "text_secondary",
  "text_muted",
  "primary",
  "primary_hover",
  "primary_foreground",
  "secondary",
  "secondary_foreground",
  "border",
  "success",
  "warning",
  "danger",
];

function colorGroup(theme: "light" | "dark"): TokenGroup {
  return {
    id: `colors-${theme}`,
    title: theme === "light" ? e.sectionColorsLight : e.sectionColorsDark,
    fields: colorGroupKeys.map((key) => ({
      id: `token-${theme}-${key}`,
      label: colorLabels[key] ?? key,
      path: `/tokens/colors/${theme}/${key}`,
      kind: "color" as const,
      value: (tokens) => tokens.colors[theme][key],
    })),
  };
}

const sizeLabels: Record<string, string> = {
  xs: e.sizeLabel("xs"),
  sm: e.sizeLabel("sm"),
  base: e.sizeLabel("base"),
  lg: e.sizeLabel("lg"),
  xl: e.sizeLabel("xl"),
  "2xl": e.sizeLabel("2xl"),
  "3xl": e.sizeLabel("3xl"),
  "4xl": e.sizeLabel("4xl"),
};

const spacingLabels: Record<string, string> = {
  none: e.fieldSpacingNone,
  xs: e.fieldSpacingXs,
  sm: e.fieldSpacingSm,
  md: e.fieldSpacingMd,
  lg: e.fieldSpacingLg,
  xl: e.fieldSpacingXl,
  xxl: e.fieldSpacingXxl,
  xxxl: e.fieldSpacingXxxl,
};

const radiusLabels: Record<string, string> = {
  none: e.fieldRadiusNone,
  sm: e.fieldRadiusSm,
  md: e.fieldRadiusMd,
  lg: e.fieldRadiusLg,
  xl: e.fieldRadiusXl,
  full: e.fieldRadiusFull,
};

const shadowKeys = ["sm", "md", "lg", "xl"] as const;

export const tokenGroups: TokenGroup[] = [
  colorGroup("light"),
  colorGroup("dark"),
  {
    id: "typography",
    title: e.sectionTypography,
    fields: [
      {
        id: "token-font-body",
        label: e.fieldFontBody,
        path: "/tokens/typography/families/body",
        kind: "text",
        value: (t) => t.typography.families.body,
      },
      {
        id: "token-font-heading",
        label: e.fieldFontHeading,
        path: "/tokens/typography/families/heading",
        kind: "text",
        value: (t) => t.typography.families.heading,
      },
      {
        id: "token-font-mono",
        label: e.fieldFontMono,
        path: "/tokens/typography/families/mono",
        kind: "text",
        value: (t) => t.typography.families.mono,
      },
      ...fontSizeKeys.map((key) => ({
        id: `token-size-${key}`,
        label: sizeLabels[key] ?? key,
        path: `/tokens/typography/sizes/${key}`,
        kind: "text" as const,
        value: (t: DesignTokens) => t.typography.sizes[key],
      })),
      {
        id: "token-line-height",
        label: e.fieldLineHeight,
        path: "/tokens/typography/line_heights/normal",
        kind: "number",
        value: (t) => t.typography.line_heights.normal,
      },
      {
        id: "token-weight-bold",
        label: e.fieldWeightBold,
        path: "/tokens/typography/weights/bold",
        kind: "number",
        value: (t) => t.typography.weights.bold,
      },
    ],
  },
  {
    id: "spacing",
    title: e.sectionSpacing,
    fields: spacingKeys.map((key) => ({
      id: `token-spacing-${key}`,
      label: spacingLabels[key] ?? key,
      path: `/tokens/spacing/${key}`,
      kind: "text" as const,
      value: (t: DesignTokens) => t.spacing[key],
    })),
  },
  {
    id: "radii",
    title: e.sectionRadii,
    fields: (["none", "sm", "md", "lg", "xl", "full"] as const).map((key) => ({
      id: `token-radius-${key}`,
      label: radiusLabels[key] ?? key,
      path: `/tokens/radii/${key}`,
      kind: "text" as const,
      value: (t: DesignTokens) => t.radii[key],
    })),
  },
  {
    id: "shadows",
    title: e.sectionShadows,
    fields: shadowKeys.flatMap((key) => [
      {
        id: `token-shadow-${key}-y`,
        label: `${key} · ${e.fieldShadowOffsetY}`,
        path: `/tokens/shadows/${key}/offset_y`,
        kind: "text" as const,
        value: (t: DesignTokens) => t.shadows[key].offset_y,
      },
      {
        id: `token-shadow-${key}-blur`,
        label: `${key} · ${e.fieldShadowBlur}`,
        path: `/tokens/shadows/${key}/blur`,
        kind: "text" as const,
        value: (t: DesignTokens) => t.shadows[key].blur,
      },
      {
        id: `token-shadow-${key}-spread`,
        label: `${key} · ${e.fieldShadowSpread}`,
        path: `/tokens/shadows/${key}/spread`,
        kind: "text" as const,
        value: (t: DesignTokens) => t.shadows[key].spread,
      },
      {
        id: `token-shadow-${key}-opacity`,
        label: `${key} · ${e.fieldShadowOpacity}`,
        path: `/tokens/shadows/${key}/opacity`,
        kind: "number" as const,
        value: (t: DesignTokens) => t.shadows[key].opacity,
      },
      {
        id: `token-shadow-${key}-color`,
        label: `${key} · ${e.fieldShadowColor}`,
        path: `/tokens/shadows/${key}/color`,
        kind: "color" as const,
        value: (t: DesignTokens) => t.shadows[key].color,
      },
    ]),
  },
  {
    id: "motion",
    title: e.sectionMotion,
    fields: [
      {
        id: "token-motion-fast",
        label: e.fieldMotionFast,
        path: "/tokens/motion/durations/fast",
        kind: "text",
        value: (t) => t.motion.durations.fast,
      },
      {
        id: "token-motion-normal",
        label: e.fieldMotionNormal,
        path: "/tokens/motion/durations/normal",
        kind: "text",
        value: (t) => t.motion.durations.normal,
      },
      {
        id: "token-motion-slow",
        label: e.fieldMotionSlow,
        path: "/tokens/motion/durations/slow",
        kind: "text",
        value: (t) => t.motion.durations.slow,
      },
      {
        id: "token-motion-easing-standard",
        label: e.fieldMotionEasingStandard,
        path: "/tokens/motion/easings/standard",
        kind: "text",
        value: (t) => t.motion.easings.standard,
      },
      {
        id: "token-motion-easing-emphasized",
        label: e.fieldMotionEasingEmphasized,
        path: "/tokens/motion/easings/emphasized",
        kind: "text",
        value: (t) => t.motion.easings.emphasized,
      },
    ],
  },
  {
    id: "breakpoints",
    title: e.sectionBreakpoints,
    fields: [
      {
        id: "token-breakpoint-mobile",
        label: e.fieldBreakpointMobile,
        path: "/tokens/breakpoints/mobile",
        kind: "number",
        unit: e.px,
        value: (t) => t.breakpoints.mobile,
      },
      {
        id: "token-breakpoint-tablet",
        label: e.fieldBreakpointTablet,
        path: "/tokens/breakpoints/tablet",
        kind: "number",
        unit: e.px,
        value: (t) => t.breakpoints.tablet,
      },
      {
        id: "token-breakpoint-desktop",
        label: e.fieldBreakpointDesktop,
        path: "/tokens/breakpoints/desktop",
        kind: "number",
        unit: e.px,
        value: (t) => t.breakpoints.desktop,
      },
      {
        id: "token-breakpoint-wide",
        label: e.fieldBreakpointWide,
        path: "/tokens/breakpoints/wide",
        kind: "number",
        unit: e.px,
        value: (t) => t.breakpoints.wide,
      },
    ],
  },
];
