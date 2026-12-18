import { z } from "zod";
import { contrastRatio, isValidColor, parseColor } from "./colors";

const controlCharacters = /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/;

const plainText = z.string().refine((value) => !controlCharacters.test(value), {
  message: "Значение содержит управляющие символы",
});

const color = z.string().refine((value) => isValidColor(value), {
  message: "Цвет должен быть в формате #RGB, #RRGGBB или oklch(L C H)",
});

const lengthPattern = /^(?:0|(\d+(?:\.\d+)?)(px|rem|em|%))$/;

function parseLength(value: string): { number: number; unit: string } | null {
  if (value === "0") {
    return { number: 0, unit: "px" };
  }
  const match = lengthPattern.exec(value);
  if (!match) {
    return null;
  }
  return { number: Number.parseFloat(match[1] ?? "0"), unit: match[2] ?? "px" };
}

function lengthToPx(value: string): number {
  const parsed = parseLength(value);
  if (!parsed) {
    return Number.NaN;
  }
  if (parsed.unit === "rem" || parsed.unit === "em") {
    return parsed.number * 16;
  }
  return parsed.number;
}

function lengthRule(options: {
  minimum: number;
  maximum: number;
  units: readonly string[];
  message: string;
}) {
  return z.string().refine(
    (value) => {
      const parsed = parseLength(value);
      if (!parsed || !options.units.includes(parsed.unit)) {
        return false;
      }
      const pixels = lengthToPx(value);
      return pixels >= options.minimum && pixels <= options.maximum;
    },
    { message: options.message },
  );
}

const spacingValue = lengthRule({
  minimum: 0,
  maximum: 256,
  units: ["px", "rem", "em"],
  message: "Отступ должен быть от 0 до 256px в px, rem или em",
});

const fontSizeValue = lengthRule({
  minimum: 8,
  maximum: 128,
  units: ["px", "rem"],
  message: "Размер шрифта должен быть от 8 до 128px в px или rem",
});

const radiusValue = lengthRule({
  minimum: 0,
  maximum: 64,
  units: ["px", "rem"],
  message: "Радиус должен быть от 0 до 64px в px или rem",
});

const fullRadiusValue = lengthRule({
  minimum: 64,
  maximum: 10000,
  units: ["px", "rem"],
  message: "Полный радиус должен быть от 64 до 10000px",
});

const shadowLength = lengthRule({
  minimum: 0,
  maximum: 200,
  units: ["px", "rem"],
  message: "Длина тени должна быть от 0 до 200px",
});

const ringLength = lengthRule({
  minimum: 0,
  maximum: 16,
  units: ["px", "rem"],
  message: "Размер кольца фокуса должен быть от 0 до 16px",
});

const touchTargetLength = lengthRule({
  minimum: 32,
  maximum: 96,
  units: ["px", "rem"],
  message: "Область нажатия должна быть от 32 до 96px",
});

const durationPattern = /^(?:0|(\d+(?:\.\d+)?)(ms|s))$/;

function durationRule(value: string): boolean {
  if (value === "0") {
    return false;
  }
  const match = durationPattern.exec(value);
  if (!match) {
    return false;
  }
  const number = Number.parseFloat(match[1] ?? "0");
  const milliseconds = match[2] === "s" ? number * 1000 : number;
  return milliseconds >= 1 && milliseconds <= 5000;
}

const motionDuration = z.string().refine(durationRule, {
  message: "Длительность должна быть от 1 до 5000ms",
});

const easingKeywords = ["linear", "ease", "ease-in", "ease-out", "ease-in-out"];
const cubicBezierPattern =
  /^cubic-bezier\(\s*(-?\d*\.?\d+),\s*(-?\d*\.?\d+),\s*(-?\d*\.?\d+),\s*(-?\d*\.?\d+)\s*\)$/;

function isValidEasing(value: string): boolean {
  const trimmed = value.trim();
  if (easingKeywords.includes(trimmed)) {
    return true;
  }
  const match = cubicBezierPattern.exec(trimmed);
  if (!match) {
    return false;
  }
  const x1 = Number.parseFloat(match[1] ?? "0");
  const y1 = Number.parseFloat(match[2] ?? "0");
  const x2 = Number.parseFloat(match[3] ?? "0");
  const y2 = Number.parseFloat(match[4] ?? "0");
  return x1 >= 0 && x1 <= 1 && x2 >= 0 && x2 <= 1 && y1 >= -2 && y1 <= 3 && y2 >= -2 && y2 <= 3;
}

const easing = z.string().refine(isValidEasing, {
  message: "Кривая должна быть ключевым словом или cubic-bezier",
});

const fontFamilyPattern = /^[A-Za-z0-9][A-Za-z0-9 ,-]*$/;
const fontFamily = z
  .string()
  .trim()
  .refine((value) => value.length <= 120 && fontFamilyPattern.test(value), {
    message: "Семейство шрифтов допускает буквы, цифры, пробелы, запятые и дефис",
  });

const tag = z.string().regex(/^[a-z][a-z0-9-]{0,30}$/, "Некорректный тег");
const variantName = z.string().regex(/^[a-z][a-z0-9-]{0,29}$/, "Некорректный вариант");
const tokenPath = z
  .string()
  .regex(
    /^(?:colors|typography|spacing|radii|shadows|motion|breakpoints)(?:\.[A-Za-z0-9_-]+)+$/,
    "Некорректный путь токена",
  );

export const projectTypes = [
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
] as const;

export const componentNames = [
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
] as const;

export const componentVariants = {
  Button: ["primary", "secondary", "ghost", "danger", "outline"],
  Input: ["default", "filled", "invalid"],
  Select: ["default", "filled", "invalid"],
  Switch: ["default", "compact"],
  Card: ["default", "elevated", "outlined", "interactive"],
  Badge: ["default", "primary", "success", "warning", "danger", "outline"],
  Navbar: ["default", "centered", "transparent"],
  Hero: ["split", "centered", "minimal"],
  FeatureGrid: ["cards", "list", "icons"],
  PricingCards: ["three-tier", "two-tier", "compact"],
  Accordion: ["default", "contained", "separated"],
  Modal: ["dialog", "drawer", "confirm"],
  Tabs: ["underline", "pills", "contained"],
  Table: ["default", "striped", "compact"],
  Toast: ["info", "success", "warning", "danger"],
  Footer: ["simple", "columns", "compact"],
  Form: ["stacked", "inline", "grid"],
  Dropdown: ["default", "mega", "context"],
  Tooltip: ["dark", "light", "accent"],
  Avatar: ["image", "initials", "group"],
} as const;

export const componentStates = [
  "hover",
  "active",
  "focus",
  "disabled",
  "loading",
  "error",
] as const;

const requiredComponentStates = ["hover", "focus", "disabled", "loading", "error"] as const;

export const animationNames = [
  "fade-in",
  "slide-up",
  "scale-in",
  "pulse",
  "shimmer",
  "spin",
] as const;

export const assetSources = ["media-assets", "fallback", "builtin"] as const;
export const assetTypes = ["icon", "illustration", "gradient", "background", "decor"] as const;
export const visualAnimations = [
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
] as const;

export const fontSizeKeys = ["xs", "sm", "base", "lg", "xl", "2xl", "3xl", "4xl"] as const;
export const lineHeightKeys = ["tight", "snug", "normal", "relaxed"] as const;
export const fontWeightKeys = ["regular", "medium", "semibold", "bold"] as const;
export const spacingKeys = ["none", "xs", "sm", "md", "lg", "xl", "xxl", "xxxl"] as const;
export const colorSchemeKeys = [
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
  "focus_ring",
  "overlay",
] as const;
export const shadowKeys = ["sm", "md", "lg", "xl"] as const;

export const metaSchema = z
  .object({
    name: plainText.pipe(z.string().min(1).max(120)),
    project_type: z.enum(projectTypes),
    description: plainText.pipe(z.string().max(1000)).default(""),
    version: z.string().regex(/^\d+\.\d+\.\d+$/, "Версия должна быть вида x.y.z"),
    schema_version: z.literal("1.0").default("1.0"),
    default_theme: z.enum(["light", "dark"]).default("light"),
    tags: z.array(tag).max(20).default([]),
  })
  .strict();

export const colorSchemeSchema = z
  .object({
    background: color,
    surface: color,
    surface_elevated: color,
    text_primary: color,
    text_secondary: color,
    text_muted: color,
    primary: color,
    primary_hover: color,
    primary_foreground: color,
    secondary: color,
    secondary_foreground: color,
    border: color,
    success: color,
    warning: color,
    danger: color,
    focus_ring: color,
    overlay: color,
  })
  .strict();

export const colorTokensSchema = z
  .object({
    light: colorSchemeSchema,
    dark: colorSchemeSchema,
  })
  .strict();

export const typographySchema = z
  .object({
    families: z
      .object({
        heading: fontFamily,
        body: fontFamily,
        mono: fontFamily,
      })
      .strict(),
    sizes: z
      .object({
        xs: fontSizeValue,
        sm: fontSizeValue,
        base: fontSizeValue,
        lg: fontSizeValue,
        xl: fontSizeValue,
        "2xl": fontSizeValue,
        "3xl": fontSizeValue,
        "4xl": fontSizeValue,
      })
      .strict()
      .superRefine((sizes, ctx) => {
        const pixels = fontSizeKeys.map((key) => lengthToPx(sizes[key]));
        pixels.forEach((value, index) => {
          if (index > 0 && pixels[index - 1] >= value) {
            ctx.addIssue({
              code: "custom",
              path: [fontSizeKeys[index]],
              message: "Размеры шрифта должны возрастать от xs к 4xl",
            });
          }
        });
      }),
    line_heights: z
      .object({
        tight: z.number().min(1).max(3),
        snug: z.number().min(1).max(3),
        normal: z.number().min(1).max(3),
        relaxed: z.number().min(1).max(3),
      })
      .strict(),
    weights: z
      .object({
        regular: z.number().int().min(100).max(900).multipleOf(100),
        medium: z.number().int().min(100).max(900).multipleOf(100),
        semibold: z.number().int().min(100).max(900).multipleOf(100),
        bold: z.number().int().min(100).max(900).multipleOf(100),
      })
      .strict(),
  })
  .strict();

export const spacingSchema = z
  .object({
    none: spacingValue,
    xs: spacingValue,
    sm: spacingValue,
    md: spacingValue,
    lg: spacingValue,
    xl: spacingValue,
    xxl: spacingValue,
    xxxl: spacingValue,
  })
  .strict();

export const radiiSchema = z
  .object({
    none: radiusValue,
    sm: radiusValue,
    md: radiusValue,
    lg: radiusValue,
    xl: radiusValue,
    full: fullRadiusValue,
  })
  .strict()
  .superRefine((radii, ctx) => {
    if (lengthToPx(radii.none) !== 0) {
      ctx.addIssue({
        code: "custom",
        path: ["none"],
        message: "Радиус none должен быть нулевым",
      });
    }
  });

export const shadowSpecSchema = z
  .object({
    offset_x: shadowLength,
    offset_y: shadowLength,
    blur: shadowLength,
    spread: shadowLength,
    color,
    opacity: z.number().min(0).max(1),
  })
  .strict();

export const shadowsSchema = z
  .object({
    sm: shadowSpecSchema,
    md: shadowSpecSchema,
    lg: shadowSpecSchema,
    xl: shadowSpecSchema,
    glow: shadowSpecSchema.nullable().default(null),
  })
  .strict();

export const motionSchema = z
  .object({
    durations: z
      .object({
        fast: motionDuration,
        normal: motionDuration,
        slow: motionDuration,
      })
      .strict(),
    easings: z
      .object({
        standard: easing,
        emphasized: easing,
      })
      .strict(),
    animations: z
      .array(z.enum(animationNames))
      .min(1)
      .max(6)
      .superRefine((animations, ctx) => {
        if (new Set(animations).size !== animations.length) {
          ctx.addIssue({ code: "custom", message: "Анимации не должны повторяться" });
        }
      }),
  })
  .strict();

export const breakpointsSchema = z
  .object({
    mobile: z.number().int().min(320).max(3840),
    tablet: z.number().int().min(320).max(3840),
    desktop: z.number().int().min(320).max(3840),
    wide: z.number().int().min(320).max(3840),
  })
  .strict()
  .superRefine((breakpoints, ctx) => {
    if (!(
      breakpoints.mobile < breakpoints.tablet &&
      breakpoints.tablet < breakpoints.desktop &&
      breakpoints.desktop < breakpoints.wide
    )) {
      ctx.addIssue({
        code: "custom",
        message: "Брейкпоинты должны возрастать: mobile < tablet < desktop < wide",
      });
    }
  });

export const designTokensSchema = z
  .object({
    colors: colorTokensSchema,
    typography: typographySchema,
    spacing: spacingSchema,
    radii: radiiSchema,
    shadows: shadowsSchema,
    motion: motionSchema,
    breakpoints: breakpointsSchema,
  })
  .strict();

export const typographyTraitsSchema = z
  .object({
    style: z.enum(["sans", "serif", "mono", "display", "mixed"]),
    heading_scale: z.number().min(1).max(2),
    heading_weight: z.number().int().min(400).max(900).multipleOf(100),
    body_line_height: z.number().min(1.2).max(2),
  })
  .strict();

export const shapeTraitsSchema = z
  .object({
    radius: z.enum(["sharp", "soft", "rounded", "pill"]),
    elevation: z.enum(["flat", "subtle", "elevated"]),
    borders: z.enum(["none", "hairline", "visible"]),
  })
  .strict();

export const referenceAnalysisSchema = z
  .object({
    palette: z
      .array(z.object({ color, share: z.number().min(0).max(1) }).strict())
      .min(1)
      .max(16),
    background: color,
    primary: color,
    text: color,
    typography: typographyTraitsSchema,
    shapes: shapeTraitsSchema,
    density: z.enum(["compact", "comfortable", "spacious"]),
    animations: z.array(z.enum(animationNames)).max(6).default([]),
  })
  .strict();

export const conflictNoteSchema = z
  .object({
    field: plainText.pipe(z.string().min(1).max(80)),
    reference_value: plainText.pipe(z.string().max(400)).default(""),
    prompt_value: plainText.pipe(z.string().max(400)).default(""),
    resolution: z.enum(["reference_wins", "prompt_wins"]),
    note: plainText.pipe(z.string().max(400)).default(""),
  })
  .strict();

export const referencesSummarySchema = z
  .object({
    count: z.number().int().min(0).max(50),
    analysis: referenceAnalysisSchema.nullable().default(null),
    conflicts: z.array(conflictNoteSchema).max(30).default([]),
  })
  .strict();

export const componentA11ySchema = z
  .object({
    role: z.string().regex(/^[a-z][a-z0-9-]{0,39}$/, "Некорректная ARIA-роль"),
    aria: z
      .array(z.string().regex(/^aria-[a-z]+$/, "Атрибут должен начинаться с aria-"))
      .min(1)
      .max(20),
    keyboard: plainText.pipe(z.string().min(1).max(300)),
    min_contrast: z.number().min(4.5).max(21),
  })
  .strict();

export const responsiveRulesSchema = z
  .object({
    mobile: plainText.pipe(z.string().min(1).max(300)),
    tablet: plainText.pipe(z.string().min(1).max(300)),
    desktop: plainText.pipe(z.string().min(1).max(300)),
    wide: plainText.pipe(z.string().min(1).max(300)),
  })
  .strict();

export const assetRefSchema = z
  .object({
    id: plainText.pipe(z.string().min(1).max(200)),
    url: plainText.pipe(z.string().max(2000)).nullable().default(null),
    source: z.enum(assetSources),
    type: z.enum(assetTypes),
    alt: plainText.pipe(z.string().max(500)).nullable().default(null),
    fallback_reason: plainText.pipe(z.string().max(500)).nullable().default(null),
  })
  .strict();

export const componentVisualSchema = z
  .object({
    icon: assetRefSchema.nullable().default(null),
    background: z
      .union([assetRefSchema, plainText.pipe(z.string().min(1).max(1000))])
      .nullable()
      .default(null),
    shadow: plainText.pipe(z.string().min(1).max(500)).nullable().default(null),
    blur: z.boolean().default(false),
    animation: z.enum(visualAnimations).default("none"),
    typography_accent: plainText.pipe(z.string().min(1).max(200)).nullable().default(null),
  })
  .strict();

export const componentSpecSchema = z
  .object({
    name: z.enum(componentNames),
    description: plainText.pipe(z.string().min(1).max(500)),
    variants: z.array(variantName).min(1).max(20),
    states: z.array(z.enum(componentStates)).min(5).max(6),
    a11y: componentA11ySchema,
    responsive: responsiveRulesSchema,
    tokens: z.array(tokenPath).min(1).max(30),
    assets: z.array(assetRefSchema).default([]),
    visual: componentVisualSchema.nullable().default(null),
  })
  .strict()
  .superRefine((component, ctx) => {
    if (new Set(component.variants).size !== component.variants.length) {
      ctx.addIssue({
        code: "custom",
        path: ["variants"],
        message: "Варианты не должны повторяться",
      });
    }
    const allowed = componentVariants[component.name];
    component.variants.forEach((variant, index) => {
      if (!(allowed as readonly string[]).includes(variant)) {
        ctx.addIssue({
          code: "custom",
          path: ["variants", index],
          message: `Недопустимый вариант ${variant} для ${component.name}`,
        });
      }
    });
    const stateSet = new Set(component.states);
    if (stateSet.size !== component.states.length) {
      ctx.addIssue({
        code: "custom",
        path: ["states"],
        message: "Состояния не должны повторяться",
      });
    }
    const missingStates = requiredComponentStates.filter(
      (state) => !component.states.includes(state),
    );
    if (missingStates.length > 0) {
      ctx.addIssue({
        code: "custom",
        path: ["states"],
        message: `Не заданы обязательные состояния: ${missingStates.join(", ")}`,
      });
    }
  });

export const pageSectionSchema = z
  .object({
    id: z.string().regex(/^[a-z][a-z0-9-]{0,39}$/, "Некорректный идентификатор секции"),
    title: plainText.pipe(z.string().min(1).max(120)),
    component: z.enum(componentNames),
    variant: variantName,
    order: z.number().int().min(0).max(200),
    purpose: plainText.pipe(z.string().min(1).max(300)),
  })
  .strict();

export const pageCompositionSchema = z
  .object({
    sections: z.array(pageSectionSchema).min(1).max(40),
    rules: z
      .array(plainText.pipe(z.string().min(1).max(500)))
      .min(1)
      .max(20),
  })
  .strict();

export const accessibilitySchema = z
  .object({
    min_contrast: z.number().min(4.5).max(21),
    focus_visible: z
      .boolean()
      .refine((value) => value, { message: "focus_visible должен быть true" }),
    reduced_motion: z
      .boolean()
      .refine((value) => value, { message: "reduced_motion должен быть true" }),
    focus_ring_width: ringLength,
    focus_ring_offset: ringLength,
    touch_target_min: touchTargetLength,
    skip_link: z.boolean().default(true),
  })
  .strict();

export const designSystemShapeSchema = z
  .object({
    meta: metaSchema,
    tokens: designTokensSchema,
    components: z.array(componentSpecSchema).min(1).max(64),
    page_composition: pageCompositionSchema,
    accessibility: accessibilitySchema,
    references_summary: referencesSummarySchema,
  })
  .strict();

export const designSystemSpecSchema = designSystemShapeSchema.superRefine((spec, ctx) => {
  if (spec.components.length < 12) {
    ctx.addIssue({
      code: "custom",
      path: ["components"],
      message: "Нужно не меньше 12 компонентов",
    });
  }
  const seenComponents = new Set<string>();
  spec.components.forEach((component, index) => {
    if (seenComponents.has(component.name)) {
      ctx.addIssue({
        code: "custom",
        path: ["components", index, "name"],
        message: `Компонент ${component.name} уже описан`,
      });
    }
    seenComponents.add(component.name);
    if (component.a11y.min_contrast + 1e-9 < spec.accessibility.min_contrast) {
      ctx.addIssue({
        code: "custom",
        path: ["components", index, "a11y", "min_contrast"],
        message: `Контраст компонента ${component.name} ниже минимального`,
      });
    }
    component.tokens.forEach((token, tokenIndex) => {
      let current: unknown = spec.tokens;
      for (const part of token.split(".")) {
        if (current === null || typeof current !== "object" || !(part in current)) {
          current = undefined;
          break;
        }
        current = (current as Record<string, unknown>)[part];
      }
      if (current === undefined) {
        ctx.addIssue({
          code: "custom",
          path: ["components", index, "tokens", tokenIndex],
          message: `Токен ${token} не найден`,
        });
      }
    });
  });
  const themes = ["light", "dark"] as const;
  for (const theme of themes) {
    const scheme = spec.tokens.colors[theme];
    for (const pair of [
      ["text_primary", "background"],
      ["text_primary", "surface"],
      ["text_secondary", "background"],
      ["text_secondary", "surface"],
      ["text_muted", "background"],
      ["primary_foreground", "primary"],
      ["danger", "surface"],
      ["success", "surface"],
      ["warning", "surface"],
    ] as const) {
      const ratio = contrastRatio(
        scheme[pair[0] as keyof typeof scheme],
        scheme[pair[1] as keyof typeof scheme],
      );
      if (ratio + 1e-9 < spec.accessibility.min_contrast) {
        ctx.addIssue({
          code: "custom",
          path: ["tokens", "colors", theme, pair[0]],
          message: `Контраст ${pair[0]} к ${pair[1]} равен ${ratio.toFixed(2)}, требуется не меньше ${spec.accessibility.min_contrast}`,
        });
      }
    }
  }
  const componentMap = new Map(spec.components.map((component) => [component.name, component]));
  const sectionIds = new Set<string>();
  const sectionOrders = new Set<number>();
  const usedComponents = new Set<string>();
  spec.page_composition.sections.forEach((section, index) => {
    if (sectionIds.has(section.id)) {
      ctx.addIssue({
        code: "custom",
        path: ["page_composition", "sections", index, "id"],
        message: `Секция ${section.id} уже есть`,
      });
    }
    sectionIds.add(section.id);
    if (sectionOrders.has(section.order)) {
      ctx.addIssue({
        code: "custom",
        path: ["page_composition", "sections", index, "order"],
        message: `Порядковый номер ${section.order} уже занят`,
      });
    }
    sectionOrders.add(section.order);
    const component = componentMap.get(section.component);
    if (!component) {
      ctx.addIssue({
        code: "custom",
        path: ["page_composition", "sections", index, "component"],
        message: `Компонент ${section.component} не описан`,
      });
      return;
    }
    usedComponents.add(section.component);
    if (!component.variants.includes(section.variant)) {
      ctx.addIssue({
        code: "custom",
        path: ["page_composition", "sections", index, "variant"],
        message: `У компонента ${section.component} нет варианта ${section.variant}`,
      });
    }
  });
  if (usedComponents.size < 10) {
    ctx.addIssue({
      code: "custom",
      path: ["page_composition", "sections"],
      message: "Демо-страница должна показать не меньше 10 компонентов",
    });
  }
  const summary = spec.references_summary;
  if (summary.count > 0 && summary.analysis === null) {
    ctx.addIssue({
      code: "custom",
      path: ["references_summary", "analysis"],
      message: "При наличии референсов нужен агрегированный анализ",
    });
  }
  if (summary.count === 0 && summary.analysis !== null) {
    ctx.addIssue({
      code: "custom",
      path: ["references_summary", "analysis"],
      message: "Анализ не может существовать без референсов",
    });
  }
});

export type DesignTokens = z.infer<typeof designTokensSchema>;
export type ColorScheme = z.infer<typeof colorSchemeSchema>;
export type ColorTokens = z.infer<typeof colorTokensSchema>;
export type TypographyTokens = z.infer<typeof typographySchema>;
export type ShadowSpec = z.infer<typeof shadowSpecSchema>;
export type AssetRef = z.infer<typeof assetRefSchema>;
export type ComponentVisual = z.infer<typeof componentVisualSchema>;
export type ComponentName = (typeof componentNames)[number];
export type ComponentState = (typeof componentStates)[number];
export type ComponentSpec = z.infer<typeof componentSpecSchema>;
export type PageSection = z.infer<typeof pageSectionSchema>;
export type AccessibilitySpec = z.infer<typeof accessibilitySchema>;
export type ReferencesSummary = z.infer<typeof referencesSummarySchema>;
export type DesignSystemSpec = z.infer<typeof designSystemShapeSchema>;
export type ProjectType = (typeof projectTypes)[number];
export type AnimationName = (typeof animationNames)[number];

export function parseDesignSystemSpec(input: unknown): DesignSystemSpec | null {
  const result = designSystemSpecSchema.safeParse(input);
  return result.success ? result.data : null;
}

export function colorToRgb(value: string): [number, number, number] | null {
  return parseColor(value);
}
