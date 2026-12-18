import { describe, expect, it } from "vitest";
import { createBaseSpec } from "@/shared/spec/base";
import { buildExportBundle, buildExportReadme } from "./exportBundle";

describe("экспортный пакет", () => {
  const spec = createBaseSpec();

  it("собирает README для кодового агента со списком компонентов", () => {
    const readme = buildExportReadme(spec, "react");
    expect(readme).toContain(spec.meta.name);
    expect(readme).toContain("Button");
    expect(readme).toContain("primary");
    expect(readme).toContain("Формат экспорта: react");
  });

  it("включает спеку и выбранные опции в пакет", () => {
    const bundle = buildExportBundle({
      spec,
      format: "astro",
      includeProject: true,
      connectAgent: false,
      includeExamples: true,
    });
    expect(bundle.format).toBe("astro");
    expect(bundle.options.connectAgent).toBe(false);
    expect(bundle.designSystem.components).toHaveLength(spec.components.length);
    expect(bundle.readme).toContain("# SaaS Modern");
  });
});
