import { createPresetSpecs } from "./presets";
import type { DesignSystemSpec } from "./schema";

let cachedBase: DesignSystemSpec | null = null;

function baseSpec(): DesignSystemSpec {
  if (!cachedBase) {
    const preset = createPresetSpecs().find((spec) => spec.meta.name === "SaaS Modern");
    if (!preset) {
      throw new Error("Пресет SaaS Modern не найден");
    }
    cachedBase = preset;
  }
  return cachedBase;
}

export function createBaseSpec(): DesignSystemSpec {
  return structuredClone(baseSpec());
}
