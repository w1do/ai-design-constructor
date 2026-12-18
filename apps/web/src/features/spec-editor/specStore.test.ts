import { beforeEach, describe, expect, it } from "vitest";
import { createBaseSpec } from "@/shared/spec/base";
import { contrastRatio, contrastIssues } from "@/shared/spec/colors";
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

  it("базовая спека проходит проверку контраста", () => {
    expect(contrastIssues(createBaseSpec())).toEqual([]);
  });
});

describe("редактор токенов", () => {
  beforeEach(resetStore);

  it("применяет корректное изменение токена", () => {
    const ok = useSpecStore.getState().changeToken("/tokens/radii/md", 20);
    expect(ok).toBe(true);
    expect(useSpecStore.getState().spec.tokens.radii.md).toBe(20);
    expect(useSpecStore.getState().error).toBeNull();
  });

  it("отклоняет некорректный hex и не меняет спеку", () => {
    const ok = useSpecStore.getState().changeToken("/tokens/colors/primary", "not-a-color");
    expect(ok).toBe(false);
    expect(useSpecStore.getState().spec.tokens.colors.primary).toBe("#6d4dff");
    expect(useSpecStore.getState().error?.kind).toBe("schema");
  });

  it("отклоняет значение вне диапазона", () => {
    const ok = useSpecStore.getState().changeToken("/tokens/radii/md", 500);
    expect(ok).toBe(false);
    expect(useSpecStore.getState().spec.tokens.radii.md).toBe(12);
  });

  it("отклоняет цвет, ломающий контраст текста на основном цвете", () => {
    const ok = useSpecStore.getState().changeToken("/tokens/colors/primary", "#00ff00");
    expect(ok).toBe(false);
    expect(useSpecStore.getState().spec.tokens.colors.primary).toBe("#6d4dff");
    expect(useSpecStore.getState().error?.kind).toBe("contrast");
    expect(useSpecStore.getState().error?.issue?.pair).toBe("onPrimaryOnPrimary");
  });

  it("отклонённое изменение не попадает в историю", () => {
    useSpecStore.getState().changeToken("/tokens/colors/primary", "#00ff00");
    expect(useSpecStore.getState().past).toHaveLength(0);
  });

  it("поддерживает undo и redo", () => {
    const store = useSpecStore.getState();
    store.changeToken("/tokens/colors/primary", "#000000");
    expect(useSpecStore.getState().spec.tokens.colors.primary).toBe("#000000");
    useSpecStore.getState().undo();
    expect(useSpecStore.getState().spec.tokens.colors.primary).toBe("#6d4dff");
    useSpecStore.getState().redo();
    expect(useSpecStore.getState().spec.tokens.colors.primary).toBe("#000000");
    expect(useSpecStore.getState().future).toHaveLength(0);
  });

  it("после новой правки очищает ветку redo", () => {
    useSpecStore.getState().changeToken("/tokens/radii/lg", 20);
    useSpecStore.getState().undo();
    expect(useSpecStore.getState().future).toHaveLength(1);
    useSpecStore.getState().changeToken("/tokens/radii/sm", 4);
    expect(useSpecStore.getState().future).toHaveLength(0);
  });
});

describe("редактор компонентов", () => {
  beforeEach(resetStore);

  it("добавляет вариант Button и сразу отражает его в превью", () => {
    const spec = useSpecStore.getState().spec;
    const index = spec.components.findIndex((component) => component.id === "button");
    const patch: JsonPatch = [
      {
        op: "add",
        path: `/components/${index}/variants/-`,
        value: { name: "Critical", description: "", states: ["default"] },
      },
    ];
    expect(useSpecStore.getState().applyPatch(patch)).toBe(true);
    const button = useSpecStore.getState().spec.components[index];
    expect(button.variants.some((variant) => variant.name === "Critical")).toBe(true);
    const html = buildDemoDocument(useSpecStore.getState().spec, "");
    expect(html).toContain("Critical");
    useSpecStore.getState().undo();
    expect(
      useSpecStore
        .getState()
        .spec.components[index].variants.some((variant) => variant.name === "Critical"),
    ).toBe(false);
  });

  it("отклоняет вариант с уже существующим названием", () => {
    const spec = useSpecStore.getState().spec;
    const index = spec.components.findIndex((component) => component.id === "button");
    const ok = useSpecStore.getState().applyPatch([
      {
        op: "add",
        path: `/components/${index}/variants/-`,
        value: { name: "primary", description: "", states: ["default"] },
      },
    ]);
    expect(ok).toBe(false);
    expect(useSpecStore.getState().error?.kind).toBe("schema");
  });

  it("меняет состояния варианта и обновляет превью", () => {
    const spec = useSpecStore.getState().spec;
    const index = spec.components.findIndex((component) => component.id === "button");
    const variant = spec.components[index].variants[0];
    const nextStates = [...variant.states, "error" as const];
    expect(
      useSpecStore.getState().applyPatch([
        {
          op: "replace",
          path: `/components/${index}/variants/0/states`,
          value: nextStates,
        },
      ]),
    ).toBe(true);
    expect(buildDemoDocument(useSpecStore.getState().spec, "")).toContain("Ошибка");
  });
});

describe("превью на токенах", () => {
  beforeEach(resetStore);

  it("подставляет изменённый цвет в CSS превью", () => {
    useSpecStore.getState().changeToken("/tokens/colors/primary", "#000000");
    const html = buildDemoDocument(useSpecStore.getState().spec, "");
    expect(html).toContain("--dm-primary:#000000");
    expect(html).toContain("Создайте будущее с AI");
  });
});
