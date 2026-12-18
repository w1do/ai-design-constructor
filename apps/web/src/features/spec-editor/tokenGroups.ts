import { ru } from "@/shared/config/ru";
import type { DesignTokens } from "@/shared/spec/schema";
import { tokenFieldPaths } from "@/shared/spec/tokenPaths";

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

export const tokenGroups: TokenGroup[] = [
  {
    id: "colors",
    title: e.sectionColors,
    fields: [
      {
        id: "token-primary",
        label: e.fieldPrimary,
        path: tokenFieldPaths.primary,
        kind: "color",
        value: (t) => t.colors.primary,
      },
      {
        id: "token-background",
        label: e.fieldBackground,
        path: tokenFieldPaths.background,
        kind: "color",
        value: (t) => t.colors.background,
      },
      {
        id: "token-surface",
        label: e.fieldSurface,
        path: tokenFieldPaths.surface,
        kind: "color",
        value: (t) => t.colors.surface,
      },
      {
        id: "token-text",
        label: e.fieldText,
        path: tokenFieldPaths.text,
        kind: "color",
        value: (t) => t.colors.text,
      },
      {
        id: "token-text-muted",
        label: e.fieldTextMuted,
        path: tokenFieldPaths.textMuted,
        kind: "color",
        value: (t) => t.colors.textMuted,
      },
      {
        id: "token-accent",
        label: e.fieldAccent,
        path: tokenFieldPaths.accent,
        kind: "color",
        value: (t) => t.colors.accent,
      },
      {
        id: "token-on-primary",
        label: e.fieldOnPrimary,
        path: tokenFieldPaths.onPrimary,
        kind: "color",
        value: (t) => t.colors.onPrimary,
      },
      {
        id: "token-border",
        label: e.fieldBorder,
        path: tokenFieldPaths.border,
        kind: "color",
        value: (t) => t.colors.border,
      },
    ],
  },
  {
    id: "typography",
    title: e.sectionTypography,
    fields: [
      {
        id: "token-font-family",
        label: e.fieldFontFamily,
        path: tokenFieldPaths.fontFamily,
        kind: "text",
        value: (t) => t.typography.fontFamily,
      },
      {
        id: "token-heading-family",
        label: e.fieldHeadingFamily,
        path: tokenFieldPaths.headingFamily,
        kind: "text",
        value: (t) => t.typography.headingFamily,
      },
      {
        id: "token-base-size",
        label: e.fieldBaseSize,
        path: tokenFieldPaths.baseSize,
        kind: "number",
        unit: e.px,
        value: (t) => t.typography.baseSize,
      },
      {
        id: "token-scale-ratio",
        label: e.fieldScaleRatio,
        path: tokenFieldPaths.scaleRatio,
        kind: "number",
        value: (t) => t.typography.scaleRatio,
      },
      {
        id: "token-heading-weight",
        label: e.fieldHeadingWeight,
        path: tokenFieldPaths.headingWeight,
        kind: "number",
        value: (t) => t.typography.headingWeight,
      },
      {
        id: "token-line-height",
        label: e.fieldLineHeight,
        path: tokenFieldPaths.lineHeight,
        kind: "number",
        value: (t) => t.typography.lineHeight,
      },
    ],
  },
  {
    id: "radii",
    title: e.sectionRadii,
    fields: [
      {
        id: "token-radius-sm",
        label: e.fieldRadiusSm,
        path: tokenFieldPaths.radiusSm,
        kind: "number",
        unit: e.px,
        value: (t) => t.radii.sm,
      },
      {
        id: "token-radius-md",
        label: e.fieldRadiusMd,
        path: tokenFieldPaths.radiusMd,
        kind: "number",
        unit: e.px,
        value: (t) => t.radii.md,
      },
      {
        id: "token-radius-lg",
        label: e.fieldRadiusLg,
        path: tokenFieldPaths.radiusLg,
        kind: "number",
        unit: e.px,
        value: (t) => t.radii.lg,
      },
      {
        id: "token-radius-xl",
        label: e.fieldRadiusXl,
        path: tokenFieldPaths.radiusXl,
        kind: "number",
        unit: e.px,
        value: (t) => t.radii.xl,
      },
    ],
  },
  {
    id: "spacing",
    title: e.sectionSpacing,
    fields: [
      {
        id: "token-spacing-unit",
        label: e.fieldSpacingUnit,
        path: tokenFieldPaths.spacingUnit,
        kind: "number",
        unit: e.px,
        value: (t) => t.spacing.unit,
      },
      {
        id: "token-spacing-section",
        label: e.fieldSpacingSection,
        path: tokenFieldPaths.spacingSection,
        kind: "number",
        unit: e.px,
        value: (t) => t.spacing.section,
      },
    ],
  },
  {
    id: "shadows",
    title: e.sectionShadows,
    fields: [
      {
        id: "token-shadow-sm",
        label: e.fieldShadowSm,
        path: tokenFieldPaths.shadowSm,
        kind: "text",
        value: (t) => t.shadows.sm,
      },
      {
        id: "token-shadow-md",
        label: e.fieldShadowMd,
        path: tokenFieldPaths.shadowMd,
        kind: "text",
        value: (t) => t.shadows.md,
      },
      {
        id: "token-shadow-lg",
        label: e.fieldShadowLg,
        path: tokenFieldPaths.shadowLg,
        kind: "text",
        value: (t) => t.shadows.lg,
      },
      {
        id: "token-shadow-glow",
        label: e.fieldShadowGlow,
        path: tokenFieldPaths.shadowGlow,
        kind: "text",
        value: (t) => t.shadows.glow,
      },
    ],
  },
  {
    id: "motion",
    title: e.sectionMotion,
    fields: [
      {
        id: "token-motion-fast",
        label: e.fieldMotionFast,
        path: tokenFieldPaths.motionFast,
        kind: "number",
        unit: e.ms,
        value: (t) => t.motion.fast,
      },
      {
        id: "token-motion-base",
        label: e.fieldMotionBase,
        path: tokenFieldPaths.motionBase,
        kind: "number",
        unit: e.ms,
        value: (t) => t.motion.base,
      },
      {
        id: "token-motion-slow",
        label: e.fieldMotionSlow,
        path: tokenFieldPaths.motionSlow,
        kind: "number",
        unit: e.ms,
        value: (t) => t.motion.slow,
      },
      {
        id: "token-motion-easing",
        label: e.fieldMotionEasing,
        path: tokenFieldPaths.motionEasing,
        kind: "text",
        value: (t) => t.motion.easing,
      },
    ],
  },
];
