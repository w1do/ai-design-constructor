import agencyBold from "./presets/agency-bold.json";
import blogReadable from "./presets/blog-readable.json";
import dashboardDense from "./presets/dashboard-dense.json";
import ecommerceEditorial from "./presets/e-commerce-editorial.json";
import landingLaunch from "./presets/landing-launch.json";
import portfolioStudio from "./presets/portfolio-studio.json";
import realEstatePremium from "./presets/real-estate-premium.json";
import saasLight from "./presets/saas-light.json";
import saasModern from "./presets/saas-modern.json";
import { designSystemSpecSchema, type DesignSystemSpec, type ProjectType } from "./schema";

export interface PresetDefinition {
  id: string;
  slug: string;
  name: string;
  description: string;
  projectType: ProjectType;
  tags: string[];
  defaultTheme: "light" | "dark";
  spec: DesignSystemSpec;
}

interface PresetSource {
  slug: string;
  data: unknown;
}

const orderedSources: PresetSource[] = [
  { slug: "saas-modern", data: saasModern },
  { slug: "e-commerce-editorial", data: ecommerceEditorial },
  { slug: "real-estate-premium", data: realEstatePremium },
  { slug: "portfolio-studio", data: portfolioStudio },
  { slug: "agency-bold", data: agencyBold },
  { slug: "landing-launch", data: landingLaunch },
  { slug: "saas-light", data: saasLight },
  { slug: "blog-readable", data: blogReadable },
  { slug: "dashboard-dense", data: dashboardDense },
];

export const presetOrder = orderedSources.map((source) => `builtin:${source.slug}`);

export const presetDefinitions: PresetDefinition[] = orderedSources.map((source) => {
  const spec = designSystemSpecSchema.parse(source.data);
  return {
    id: `builtin:${source.slug}`,
    slug: source.slug,
    name: spec.meta.name,
    description: spec.meta.description,
    projectType: spec.meta.project_type,
    tags: [...spec.meta.tags],
    defaultTheme: spec.meta.default_theme,
    spec,
  };
});

export function createPresetSpecs(): DesignSystemSpec[] {
  return presetDefinitions.map((definition) => structuredClone(definition.spec));
}

export function presetBySlug(slug: string): PresetDefinition | null {
  return presetDefinitions.find((definition) => definition.slug === slug) ?? null;
}
