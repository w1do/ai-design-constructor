import { beforeEach, describe, expect, it } from "vitest";
import { createBaseSpec } from "@/shared/spec/base";
import { contrastIssues, contrastRatio } from "@/shared/spec/colors";
import type { JsonPatch } from "@/shared/spec/patch";
import { buildDemoDocument } from "@/features/preview/demo/buildDemoDocument";
import { useSpecStore } from "./useSpecStore";

function resetStore() {
  useSpecStore.getState().replaceSpec(createBaseSpec());
}

describe("контраст WCAG", () => {
  it("считает контраст чёрного и белого", () => {
    expect(contrastRatio("#000000", "#ffffff")).toBe(21);
    expect(contrastRatio("#ffffff", "#ffffff")).toBe(1);
  });

  it("учитывает oklch-цвета", () => {
    expect(contrastRatio("oklch(0 0 0)", "oklch(1 0 0)")).toBeCloseTo(21, 1);
    expect(contrastRatio("oklch(50% 0.1 250)", "#ffffff")).toBeGreaterThan(1);
  });

  it("базовая спека проходит проверку контраста", () => {
    expect(contrastIssues(createBaseSpec())).toEqual([]);
  });
});

describe("редактор токенов", () => {
  beforeEach(resetStore);

  it("применяет корректное изменение токена", () => {
    const ok = useSpecStore.getState().changeToken("/tokens/radii/md", "20px");
    expect(ok).toBe(true);
    expect(useSpecStore.getState().spec.tokens.radii.md).toBe("20px");
    expect(useSpecStore.getState().error).toBeNull();
  });

  it("принимает hex и oklch, но отклоняет некорректный цвет", () => {
    expect(useSpecStore.getState().changeToken("/tokens/colors/dark/overlay", "#5b3df5")).toBe(
      true,
    );
    expect(
      useSpecStore.getState().changeToken("/tokens/colors/dark/overlay", "oklch(0.6 0.2 280)"),
    ).toBe(true);
    const before = useSpecStore.getState().spec.tokens.colors.dark.overlay;
    const ok = useSpecStore.getState().changeToken("/tokens/colors/dark/overlay", "not-a-color");
    expect(ok).toBe(false);
    expect(useSpecStore.getState().spec.tokens.colors.dark.overlay).toBe(before);
    expect(useSpecStore.getState().error?.kind).toBe("schema");
  });

  it("отклоняет значение вне диапазона", () => {
    const ok = useSpecStore.getState().changeToken("/tokens/radii/md", "500px");
    expect(ok).toBe(false);
    expect(useSpecStore.getState().spec.tokens.radii.md).toBe("12px");
  });

  it("отклоняет цвет, ломающий контраст текста на основном цвете", () => {
    const ok = useSpecStore.getState().changeToken("/tokens/colors/dark/primary", "#00ff00");
    expect(ok).toBe(false);
    expect(useSpecStore.getState().spec.tokens.colors.dark.primary).toBe("#6d4dff");
    expect(useSpecStore.getState().error?.kind).toBe("contrast");
    expect(useSpecStore.getState().error?.issue?.key).toBe("primary_foreground_primary");
    expect(useSpecStore.getState().error?.issue?.theme).toBe("dark");
  });

  it("отклонённое изменение не попадает в историю", () => {
    useSpecStore.getState().changeToken("/tokens/colors/dark/primary", "#00ff00");
    expect(useSpecStore.getState().past).toHaveLength(0);
  });

  it("поддерживает undo и redo", () => {
    const store = useSpecStore.getState();
    store.changeToken("/tokens/colors/dark/primary", "#000000");
    expect(useSpecStore.getState().spec.tokens.colors.dark.primary).toBe("#000000");
    useSpecStore.getState().undo();
    expect(useSpecStore.getState().spec.tokens.colors.dark.primary).toBe("#6d4dff");
    useSpecStore.getState().redo();
    expect(useSpecStore.getState().spec.tokens.colors.dark.primary).toBe("#000000");
    expect(useSpecStore.getState().future).toHaveLength(0);
  });

  it("после новой правки очищает ветку redo", () => {
    useSpecStore.getState().changeToken("/tokens/radii/lg", "20px");
    useSpecStore.getState().undo();
    expect(useSpecStore.getState().future).toHaveLength(1);
    useSpecStore.getState().changeToken("/tokens/radii/sm", "4px");
    expect(useSpecStore.getState().future).toHaveLength(0);
  });
});

describe("редактор компонентов", () => {
  beforeEach(resetStore);

  it("убирает допустимый вариант Button и отражает это в превью", () => {
    const spec = useSpecStore.getState().spec;
    const index = spec.components.findIndex((component) => component.name === "Button");
    const patch: JsonPatch = [
      { op: "replace", path: `/components/${index}/variants`, value: ["primary"] },
    ];
    expect(useSpecStore.getState().applyPatch(patch)).toBe(true);
    const button = useSpecStore.getState().spec.components[index];
    expect(button?.variants).toEqual(["primary"]);
    const html = buildDemoDocument(useSpecStore.getState().spec, "");
    expect(html).toContain("primary");
    expect(html).not.toContain(">danger<");
    useSpecStore.getState().undo();
    expect(useSpecStore.getState().spec.components[index]?.variants.length ?? 0).toBeGreaterThan(1);
  });

  it("отклоняет вариант, которого нет в схеме", () => {
    const spec = useSpecStore.getState().spec;
    const index = spec.components.findIndex((component) => component.name === "Button");
    const ok = useSpecStore
      .getState()
      .applyPatch([{ op: "add", path: `/components/${index}/variants/-`, value: "critical" }]);
    expect(ok).toBe(false);
    expect(useSpecStore.getState().error?.kind).toBe("schema");
  });

  it("отклоняет неполный набор состояний", () => {
    const spec = useSpecStore.getState().spec;
    const index = spec.components.findIndex((component) => component.name === "Button");
    const ok = useSpecStore.getState().applyPatch([
      {
        op: "replace",
        path: `/components/${index}/states`,
        value: ["hover", "focus", "disabled", "loading"],
      },
    ]);
    expect(ok).toBe(false);
    expect(useSpecStore.getState().error?.kind).toBe("schema");
  });
});

describe("превью на токенах", () => {
  beforeEach(resetStore);

  it("подставляет изменённый цвет в CSS превью", () => {
    useSpecStore.getState().changeToken("/tokens/colors/dark/primary", "#000000");
    const html = buildDemoDocument(useSpecStore.getState().spec, "");
    expect(html).toContain("--dm-primary:#000000");
    expect(html).toContain("Создайте будущее с AI");
  });
});
