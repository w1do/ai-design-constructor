import { z } from "zod";

export const hexColorPattern = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/;
export const fontFamilyPattern = /^[A-Za-z0-9 ,"'-]{1,80}$/;
export const easingPattern =
  /^(?:ease|linear|ease-in|ease-out|ease-in-out|cubic-bezier\(\s*-?\d*\.?\d+\s*,\s*-?\d*\.?\d+\s*,\s*-?\d*\.?\d+\s*,\s*-?\d*\.?\d+\s*\))$/;
export const shadowPattern = /^[0-9A-Za-z#(),.%\s-]{1,140}$/;
export const slugPattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

const hexColor = z.string().regex(hexColorPattern, "Некорректный HEX-цвет");
const fontFamily = z.string().regex(fontFamilyPattern, "Недопустимое имя шрифта");
const shadow = z.string().regex(shadowPattern, "Недопустимое значение тени");

export const colorsSchema = z.object({
  background: hexColor,
  surface: hexColor,
  surfaceRaised: hexColor,
  text: hexColor,
  textMuted: hexColor,
  primary: hexColor,
  onPrimary: hexColor,
  secondary: hexColor,
  accent: hexColor,
  border: hexColor,
  success: hexColor,
  warning: hexColor,
  danger: hexColor,
});

export const typographySchema = z.object({
  fontFamily,
  headingFamily: fontFamily,
  baseSize: z.number().min(12).max(24),
  scaleRatio: z.number().min(1.05).max(1.6),
  headingWeight: z.number().int().min(300).max(800),
  bodyWeight: z.number().int().min(300).max(700),
  lineHeight: z.number().min(1.1).max(2),
});

export const spacingSchema = z.object({
  unit: z.number().min(2).max(16),
  section: z.number().min(24).max(160),
});

export const radiiSchema = z.object({
  sm: z.number().min(0).max(32),
  md: z.number().min(0).max(40),
  lg: z.number().min(0).max(48),
  xl: z.number().min(0).max(64),
});

export const shadowsSchema = z.object({
  sm: shadow,
  md: shadow,
  lg: shadow,
  glow: shadow,
});

export const motionSchema = z.object({
  fast: z.number().int().min(60).max(1200),
  base: z.number().int().min(60).max(1200),
  slow: z.number().int().min(60).max(1200),
  easing: z.string().regex(easingPattern, "Недопустимая функция сглаживания"),
});

export const breakpointsSchema = z.object({
  sm: z.number().int().min(320).max(2560),
  md: z.number().int().min(320).max(2560),
  lg: z.number().int().min(320).max(2560),
  xl: z.number().int().min(320).max(2560),
});

export const designTokensSchema = z.object({
  colors: colorsSchema,
  typography: typographySchema,
  spacing: spacingSchema,
  radii: radiiSchema,
  shadows: shadowsSchema,
  motion: motionSchema,
  breakpoints: breakpointsSchema,
});

export const componentStateSchema = z.enum([
  "default",
  "hover",
  "focus",
  "active",
  "disabled",
  "loading",
  "error",
  "success",
]);

export const componentVariantSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, "Укажите название варианта")
    .max(40)
    .regex(/^[\p{L}0-9 -]+$/u, "Только буквы, цифры, пробел и дефис"),
  description: z.string().max(200),
  states: z.array(componentStateSchema).min(1, "Нужно хотя бы одно состояние").max(8),
});

export const componentCategorySchema = z.enum([
  "navigation",
  "hero",
  "content",
  "commerce",
  "feedback",
  "form",
  "layout",
  "data",
]);

export const componentSpecSchema = z
  .object({
    id: z.string().regex(slugPattern, "Некорректный идентификатор компонента"),
    name: z.string().min(1).max(60),
    category: componentCategorySchema,
    description: z.string().max(240),
    variants: z.array(componentVariantSchema).min(1),
  })
  .superRefine((component, ctx) => {
    const seen = new Set<string>();
    component.variants.forEach((variant, index) => {
      const key = variant.name.trim().toLowerCase();
      if (seen.has(key)) {
        ctx.addIssue({
          code: "custom",
          path: ["variants", index, "name"],
          message: "Вариант с таким названием уже существует",
        });
      }
      seen.add(key);
    });
  });

export const pageCompositionSchema = z.object({
  sections: z
    .array(
      z.object({
        id: z.string().regex(slugPattern),
        component: z.string().regex(slugPattern),
        title: z.string().min(1).max(80),
      }),
    )
    .min(1),
});

export const designSystemSpecSchema = z.object({
  meta: z.object({
    name: z.string().min(1).max(80),
    slug: z.string().regex(slugPattern),
    version: z.string().min(1).max(20),
    description: z.string().max(400),
    tags: z.array(z.string().min(1).max(24)).max(16),
    locale: z.enum(["ru", "en"]),
  }),
  tokens: designTokensSchema,
  components: z.array(componentSpecSchema).min(1),
  page_composition: pageCompositionSchema,
});

export type DesignTokens = z.infer<typeof designTokensSchema>;
export type ColorTokens = z.infer<typeof colorsSchema>;
export type TypographyTokens = z.infer<typeof typographySchema>;
export type ComponentState = z.infer<typeof componentStateSchema>;
export type ComponentVariant = z.infer<typeof componentVariantSchema>;
export type ComponentSpec = z.infer<typeof componentSpecSchema>;
export type ComponentCategory = z.infer<typeof componentCategorySchema>;
export type DesignSystemSpec = z.infer<typeof designSystemSpecSchema>;

export function parseDesignSystemSpec(input: unknown): DesignSystemSpec | null {
  const result = designSystemSpecSchema.safeParse(input);
  return result.success ? result.data : null;
}
