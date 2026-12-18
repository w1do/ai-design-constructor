import { describe, expect, it } from "vitest";
import { createPresetSpecs } from "@/shared/spec/presets";
import { filterPresets } from "./presetFilter";

const presets = createPresetSpecs().map((spec) => ({
  id: spec.meta.slug,
  name: spec.meta.name,
  description: spec.meta.description,
  tags: spec.meta.tags,
}));

describe("filterPresets", () => {
  it("возвращает все пресеты без фильтров", () => {
    expect(presets).toHaveLength(8);
    expect(filterPresets(presets)).toHaveLength(8);
  });

  it("находит пресеты по тегу E-commerce", () => {
    const result = filterPresets(presets, { tags: ["E-commerce"] });
    expect(result.map((preset) => preset.id)).toEqual(["e-commerce"]);
  });

  it("находит пресет с несколькими тегами по любому из них", () => {
    const bySaas = filterPresets(presets, { tags: ["SaaS"] }).map((preset) => preset.id);
    const byLanding = filterPresets(presets, { tags: ["Landing"] }).map((preset) => preset.id);
    expect(bySaas).toContain("saas-modern");
    expect(bySaas).toContain("landing-page");
    expect(byLanding).toContain("landing-page");
  });

  it("ищет по имени без учёта регистра", () => {
    const result = filterPresets(presets, { query: "dashboard" });
    expect(result.map((preset) => preset.name)).toEqual(["Dashboard"]);
  });

  it("объединяет теги по ИЛИ и возвращает пусто при несовпадении", () => {
    const result = filterPresets(presets, { tags: ["Blog", "Portfolio"] });
    expect(result.map((preset) => preset.id).sort()).toEqual(["blog", "portfolio"]);
    expect(filterPresets(presets, { tags: ["Несуществующий тег"] })).toEqual([]);
  });
});
