import { createBaseSpec } from "./base";
import { hexToRgb, relativeLuminance } from "./colors";
import type { ColorTokens, DesignSystemSpec, DesignTokens, TypographyTokens } from "./schema";

interface PresetDefinition {
  id: string;
  name: string;
  description: string;
  tags: string[];
  tokens: {
    colors?: Partial<ColorTokens>;
    typography?: Partial<TypographyTokens>;
    spacing?: Partial<DesignTokens["spacing"]>;
    radii?: Partial<DesignTokens["radii"]>;
    motion?: Partial<DesignTokens["motion"]>;
  };
}

function buildShadows(primary: string, background: string): DesignTokens["shadows"] {
  const rgb = hexToRgb(primary) ?? [109, 77, 255];
  const glow = `${rgb[0]}, ${rgb[1]}, ${rgb[2]}`;
  const bg = hexToRgb(background);
  const light = bg ? relativeLuminance(bg) > 0.4 : false;
  if (light) {
    return {
      sm: "0 1px 2px rgba(15, 23, 42, 0.06)",
      md: "0 10px 30px rgba(15, 23, 42, 0.08)",
      lg: "0 24px 60px rgba(15, 23, 42, 0.12)",
      glow: `0 0 0 1px rgba(${glow}, 0.25), 0 16px 48px rgba(${glow}, 0.22)`,
    };
  }
  return {
    sm: "0 1px 2px rgba(0, 0, 0, 0.35)",
    md: "0 12px 32px rgba(0, 0, 0, 0.4)",
    lg: "0 28px 72px rgba(0, 0, 0, 0.5)",
    glow: `0 0 0 1px rgba(${glow}, 0.3), 0 18px 60px rgba(${glow}, 0.32)`,
  };
}

function buildPreset(definition: PresetDefinition): DesignSystemSpec {
  const base = createBaseSpec();
  const colors = { ...base.tokens.colors, ...definition.tokens.colors };
  return {
    ...base,
    meta: {
      ...base.meta,
      name: definition.name,
      slug: definition.id,
      description: definition.description,
      tags: definition.tags,
    },
    tokens: {
      ...base.tokens,
      colors,
      typography: { ...base.tokens.typography, ...definition.tokens.typography },
      spacing: { ...base.tokens.spacing, ...definition.tokens.spacing },
      radii: { ...base.tokens.radii, ...definition.tokens.radii },
      motion: { ...base.tokens.motion, ...definition.tokens.motion },
      shadows: buildShadows(colors.primary, colors.background),
    },
  };
}

export const presetDefinitions: PresetDefinition[] = [
  {
    id: "saas-modern",
    name: "SaaS Modern",
    description: "Тёмный минимализм с фиолетовыми акцентами для SaaS-продуктов.",
    tags: ["SaaS", "Dark", "Minimal", "Modern", "Purple"],
    tokens: {},
  },
  {
    id: "e-commerce",
    name: "E-commerce",
    description: "Тёплая светлая витрина с крупными карточками товаров.",
    tags: ["E-commerce", "Light", "Catalog", "Modern"],
    tokens: {
      colors: {
        background: "#fffbf6",
        surface: "#ffffff",
        surfaceRaised: "#fff3e8",
        text: "#1b130d",
        textMuted: "#5f5147",
        primary: "#b83a12",
        onPrimary: "#ffffff",
        secondary: "#1f7a5c",
        accent: "#f2a65a",
        border: "#eadfd3",
        success: "#15803d",
        warning: "#b45309",
        danger: "#b91c1c",
      },
      typography: { baseSize: 16, scaleRatio: 1.3 },
      spacing: { section: 80 },
      radii: { sm: 6, md: 10, lg: 14, xl: 20 },
      motion: { base: 200, easing: "cubic-bezier(0.4, 0, 0.2, 1)" },
    },
  },
  {
    id: "real-estate",
    name: "Real Estate",
    description: "Сдержанная тёмная система с глубоким зелёным и золотом.",
    tags: ["Real Estate", "Dark", "Elegant", "Green"],
    tokens: {
      colors: {
        background: "#0d1411",
        surface: "#121c18",
        surfaceRaised: "#17241e",
        text: "#eff5f1",
        textMuted: "#a3b5ac",
        primary: "#1f7a63",
        onPrimary: "#ffffff",
        secondary: "#7fb8a4",
        accent: "#d9c7a3",
        border: "#24332c",
        success: "#4ade80",
        warning: "#facc15",
        danger: "#f87171",
      },
      typography: {
        headingFamily: "Georgia, 'Times New Roman', serif",
        baseSize: 16,
        scaleRatio: 1.33,
        headingWeight: 500,
        lineHeight: 1.6,
      },
      spacing: { section: 96 },
      radii: { sm: 4, md: 8, lg: 12, xl: 20 },
      motion: { base: 280, slow: 600, easing: "ease-out" },
    },
  },
  {
    id: "portfolio",
    name: "Portfolio",
    description: "Монохромный журнальный стиль без скруглений.",
    tags: ["Portfolio", "Light", "Minimal", "Editorial"],
    tokens: {
      colors: {
        background: "#f7f7f5",
        surface: "#ffffff",
        surfaceRaised: "#efefea",
        text: "#111111",
        textMuted: "#555555",
        primary: "#111111",
        onPrimary: "#ffffff",
        secondary: "#e5e5e0",
        accent: "#ff5c35",
        border: "#ddddd6",
        success: "#15803d",
        warning: "#b45309",
        danger: "#b91c1c",
      },
      typography: {
        headingFamily: "Georgia, 'Times New Roman', serif",
        baseSize: 16,
        scaleRatio: 1.3,
        headingWeight: 500,
        lineHeight: 1.5,
      },
      spacing: { section: 96 },
      radii: { sm: 0, md: 0, lg: 0, xl: 0 },
      motion: { base: 300, easing: "ease-out" },
    },
  },
  {
    id: "agency",
    name: "Agency",
    description: "Контрастная тёмная система с крупной типографикой и градиентами.",
    tags: ["Agency", "Dark", "Bold", "Gradient"],
    tokens: {
      colors: {
        background: "#0a0a14",
        surface: "#111124",
        surfaceRaised: "#16163a",
        text: "#f2f2ff",
        textMuted: "#a5a5cc",
        primary: "#7c3aed",
        onPrimary: "#ffffff",
        secondary: "#38bdf8",
        accent: "#f472b6",
        border: "#262650",
        success: "#34d399",
        warning: "#fbbf24",
        danger: "#fb7185",
      },
      typography: { baseSize: 17, scaleRatio: 1.333, headingWeight: 800, lineHeight: 1.5 },
      spacing: { section: 96 },
      radii: { sm: 12, md: 16, lg: 24, xl: 32 },
      motion: { base: 320, easing: "cubic-bezier(0.34, 1.56, 0.64, 1)" },
    },
  },
  {
    id: "landing-page",
    name: "Landing Page",
    description: "Светлый лиловый лендинг с выразительными кнопками.",
    tags: ["Landing", "SaaS", "Light", "Purple"],
    tokens: {
      colors: {
        background: "#f6f4ff",
        surface: "#ffffff",
        surfaceRaised: "#efeaff",
        text: "#191436",
        textMuted: "#5e567f",
        primary: "#5b3bf0",
        onPrimary: "#ffffff",
        secondary: "#0ea5e9",
        accent: "#f59e0b",
        border: "#e1daf7",
        success: "#16a34a",
        warning: "#b45309",
        danger: "#dc2626",
      },
      typography: { baseSize: 16, scaleRatio: 1.25 },
      spacing: { section: 88 },
      radii: { sm: 10, md: 14, lg: 18, xl: 28 },
      motion: { base: 220 },
    },
  },
  {
    id: "blog",
    name: "Blog",
    description: "Светлая читальная система для статей и лонгридов.",
    tags: ["Blog", "Editorial", "Light", "Reading"],
    tokens: {
      colors: {
        background: "#fffdf8",
        surface: "#ffffff",
        surfaceRaised: "#f7f1e6",
        text: "#1e1b16",
        textMuted: "#6b6257",
        primary: "#1d4ed8",
        onPrimary: "#ffffff",
        secondary: "#0f766e",
        accent: "#d97706",
        border: "#e7dfd1",
        success: "#15803d",
        warning: "#b45309",
        danger: "#b91c1c",
      },
      typography: { baseSize: 17, scaleRatio: 1.2, lineHeight: 1.7 },
      spacing: { section: 72 },
      radii: { sm: 4, md: 8, lg: 12, xl: 16 },
      motion: { base: 240 },
    },
  },
  {
    id: "dashboard",
    name: "Dashboard",
    description: "Плотная тёмно-синяя система для аналитических интерфейсов.",
    tags: ["Dashboard", "Dark", "Data", "Blue"],
    tokens: {
      colors: {
        background: "#0a0f1c",
        surface: "#0f1729",
        surfaceRaised: "#162038",
        text: "#e8eefa",
        textMuted: "#94a3c4",
        primary: "#2563eb",
        onPrimary: "#ffffff",
        secondary: "#22d3ee",
        accent: "#818cf8",
        border: "#1e2a47",
        success: "#34d399",
        warning: "#fbbf24",
        danger: "#f87171",
      },
      typography: { baseSize: 14, scaleRatio: 1.2, headingWeight: 600, lineHeight: 1.45 },
      spacing: { section: 48 },
      radii: { sm: 4, md: 6, lg: 8, xl: 12 },
      motion: { base: 160 },
    },
  },
];

export function createPresetSpecs(): DesignSystemSpec[] {
  return presetDefinitions.map(buildPreset);
}
