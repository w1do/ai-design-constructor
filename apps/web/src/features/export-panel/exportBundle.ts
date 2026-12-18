import type { ExportFormat } from "@/shared/api/types";
import { ru } from "@/shared/config/ru";
import type { DesignSystemSpec } from "@/shared/spec/schema";

export interface ExportBundleInput {
  spec: DesignSystemSpec;
  format: ExportFormat;
  includeProject: boolean;
  connectAgent: boolean;
  includeExamples: boolean;
}

export function buildExportReadme(spec: DesignSystemSpec, format: ExportFormat): string {
  const r = ru.studio.side.exportReadme;
  const componentList = spec.components
    .map(
      (component) =>
        `- ${component.name} (${component.id}): ${component.variants.map((variant) => variant.name).join(", ")}`,
    )
    .join("\n");
  return [
    r.heading(spec.meta.name),
    "",
    r.intro,
    "",
    r.tokensTitle,
    r.tokensText,
    "",
    r.componentsTitle,
    r.componentsText,
    componentList,
    "",
    r.stepsTitle,
    ...r.steps,
    "",
    `${r.formatLabel}: ${format}`,
  ].join("\n");
}

export function buildExportBundle(input: ExportBundleInput) {
  return {
    generator: "UI Forge",
    exportedAt: new Date().toISOString(),
    format: input.format,
    options: {
      includeProject: input.includeProject,
      connectAgent: input.connectAgent,
      includeExamples: input.includeExamples,
    },
    designSystem: input.spec,
    readme: buildExportReadme(input.spec, input.format),
  };
}
