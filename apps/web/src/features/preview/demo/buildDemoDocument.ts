import { ru } from "@/shared/config/ru";
import { designSystemSpecSchema, type DesignSystemSpec } from "@/shared/spec/schema";
import { buildBaseStyles } from "./demoBaseStyles";
import { demoCatalogStyles } from "./demoCatalogStyles";
import { buildFeatures, buildBenefits, buildHero, buildNav } from "./demoSections";
import { demoSectionStyles } from "./demoSectionStyles";
import {
  buildComponentCatalog,
  buildFaq,
  buildFooter,
  buildPricing,
  buildShowcase,
  buildTabsAndTable,
} from "./demoShowcase";

export function buildDemoDocument(spec: DesignSystemSpec, fontFaceCss: string): string {
  const parsed = designSystemSpecSchema.safeParse(spec);
  if (!parsed.success) {
    return "";
  }
  const safeSpec = parsed.data;
  const styles = `${buildBaseStyles(safeSpec)}${demoSectionStyles}`;
  return `<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark"><title>${ru.studio.preview.frameTitle}</title><style>${fontFaceCss}${styles}</style></head><body>
${buildNav()}<main>${buildHero()}${buildFeatures()}${buildBenefits()}${buildPricing()}${buildFaq()}${buildTabsAndTable()}${buildShowcase(safeSpec)}</main>${buildFooter()}</body></html>`;
}

export function buildComponentsDocument(spec: DesignSystemSpec, fontFaceCss: string): string {
  const parsed = designSystemSpecSchema.safeParse(spec);
  if (!parsed.success) {
    return "";
  }
  const safeSpec = parsed.data;
  const styles = `${buildBaseStyles(safeSpec)}${demoSectionStyles}${demoCatalogStyles}`;
  return `<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark"><title>${ru.studio.preview.demoFrameTitle}</title><style>${fontFaceCss}${styles}</style></head><body data-theme="${safeSpec.meta.default_theme}" class="min-h-screen overflow-x-hidden bg-background text-foreground">${buildComponentCatalog(safeSpec)}</body></html>`;
}

export function buildUnavailableDocument(): string {
  return `<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head><body style="margin:0;display:grid;place-items:center;min-height:100vh;font-family:system-ui,sans-serif;background:#0b0b12;color:#f5f5fa"><p>${ru.studio.preview.invalidSpec}</p></body></html>`;
}
