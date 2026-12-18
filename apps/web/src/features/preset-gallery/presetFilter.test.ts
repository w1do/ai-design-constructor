import { describe, expect, it } from "vitest";
import { presetDefinitions } from "@/shared/spec/presets";
import { filterPresets } from "./presetFilter";

const presets = presetDefinitions.map((preset) => ({
  id: preset.id,
  name: preset.name,
  description: preset.description,
  tags: preset.tags,
}));

describe("filterPresets", () => {
  it("возвращает все 9 реальных пресетов без фильтров", () => {
    expect(presets).toHaveLength(9);
    expect(filterPresets(presets)).toHaveLength(9);
  });

  it("находит пресеты по тегу ecommerce", () => {
    const result = filterPresets(presets, { tags: ["ecommerce"] });
    expect(result.map((preset) => preset.id)).toEqual(["builtin:e-commerce-editorial"]);
  });

  it("находит пресет с несколькими тегами по любому из них", () => {
    const bySaas = filterPresets(presets, { tags: ["saas"] }).map((preset) => preset.id);
    const byLanding = filterPresets(presets, { tags: ["landing"] }).map((preset) => preset.id);
    expect(bySaas).toContain("builtin:saas-modern");
    expect(bySaas).toContain("builtin:saas-light");
    expect(byLanding).toContain("builtin:landing-launch");
  });

  it("ищет по имени без учёта регистра", () => {
    const result = filterPresets(presets, { query: "dashboard" });
    expect(result.map((preset) => preset.name)).toEqual(["Dashboard Dense"]);
  });

  it("объединяет теги по ИЛИ и возвращает пусто при несовпадении", () => {
    const result = filterPresets(presets, { tags: ["blog", "portfolio"] });
    expect(result.map((preset) => preset.id).sort()).toEqual([
      "builtin:blog-readable",
      "builtin:portfolio-studio",
    ]);
    expect(filterPresets(presets, { tags: ["несуществующий"] })).toEqual([]);
  });
});
