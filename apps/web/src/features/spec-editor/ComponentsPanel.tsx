"use client";

import { Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import type { ComponentCategory, ComponentState } from "@/shared/spec/schema";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { toast } from "@/shared/ui/toast";
import { useSpecStore } from "./useSpecStore";

const categoryLabels: Record<ComponentCategory, string> = {
  navigation: ru.studio.components.categoryNavigation,
  hero: ru.studio.components.categoryHero,
  content: ru.studio.components.categoryContent,
  commerce: ru.studio.components.categoryCommerce,
  feedback: ru.studio.components.categoryFeedback,
  form: ru.studio.components.categoryForm,
  layout: ru.studio.components.categoryLayout,
  data: ru.studio.components.categoryData,
};

const allStates: ComponentState[] = [
  "default",
  "hover",
  "focus",
  "active",
  "disabled",
  "loading",
  "error",
  "success",
];

const stateLabels: Record<ComponentState, string> = {
  default: ru.studio.components.stateDefault,
  hover: ru.studio.components.stateHover,
  focus: ru.studio.components.stateFocus,
  active: ru.studio.components.stateActive,
  disabled: ru.studio.components.stateDisabled,
  loading: ru.studio.components.stateLoading,
  error: ru.studio.components.stateError,
  success: ru.studio.components.stateSuccess,
};

export function ComponentsPanel() {
  const spec = useSpecStore((state) => state.spec);
  const applyPatch = useSpecStore((state) => state.applyPatch);
  const [selectedId, setSelectedId] = useState(
    () => spec.components.find((item) => item.id === "button")?.id ?? spec.components[0]?.id ?? "",
  );
  const [variantName, setVariantName] = useState("");
  const [addError, setAddError] = useState<string | null>(null);
  const component = spec.components.find((item) => item.id === selectedId) ?? spec.components[0];
  if (!component) {
    return null;
  }
  const componentIndex = spec.components.findIndex((item) => item.id === component.id);
  const c = ru.studio.components;

  const toggleState = (variantIndex: number, state: ComponentState) => {
    const variant = component.variants[variantIndex];
    if (!variant) {
      return;
    }
    const hasState = variant.states.includes(state);
    if (hasState && variant.states.length === 1) {
      return;
    }
    const baseStates = hasState
      ? variant.states.filter((item) => item !== state)
      : [...variant.states, state];
    const nextStates = allStates.filter((item) => baseStates.includes(item));
    const ok = applyPatch([
      {
        op: "replace",
        path: `/components/${componentIndex}/variants/${variantIndex}/states`,
        value: nextStates,
      },
    ]);
    if (!ok) {
      toast({ title: c.addError, variant: "error" });
    }
  };

  const handleAddVariant = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = variantName.trim();
    if (!name) {
      setAddError(c.addError);
      return;
    }
    if (component.variants.some((item) => item.name.trim().toLowerCase() === name.toLowerCase())) {
      setAddError(c.duplicate);
      return;
    }
    const ok = applyPatch([
      {
        op: "add",
        path: `/components/${componentIndex}/variants/-`,
        value: { name, description: "", states: ["default"] },
      },
    ]);
    if (!ok) {
      setAddError(c.addError);
      return;
    }
    setVariantName("");
    setAddError(null);
    toast({ title: c.variantAdded, description: name, variant: "success", durationMs: 2500 });
  };

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-sm font-semibold">{c.title}</h3>
        <p className="text-muted mt-1 max-w-prose text-xs leading-relaxed">{c.description}</p>
      </div>
      <div role="group" aria-label={c.listLabel} className="flex flex-wrap gap-1.5">
        {spec.components.map((item) => (
          <button
            key={item.id}
            type="button"
            aria-pressed={item.id === component.id}
            onClick={() => {
              setSelectedId(item.id);
              setVariantName("");
              setAddError(null);
            }}
            className={cn(
              "focus-visible:ring-ring rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none",
              item.id === component.id
                ? "border-primary/60 bg-primary/15 text-foreground"
                : "border-border text-muted hover:border-primary/40 hover:text-foreground",
            )}
          >
            {item.name}
          </button>
        ))}
      </div>
      <div className="border-border bg-surface rounded-2xl border p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h4 className="text-sm font-semibold">{component.name}</h4>
          <Badge>{categoryLabels[component.category]}</Badge>
        </div>
        <p className="text-muted mt-1 text-xs leading-relaxed">{component.description}</p>
        <ul className="mt-3 space-y-2">
          {component.variants.map((variant, variantIndex) => (
            <li key={variant.name} className="border-border bg-card rounded-xl border px-3 py-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-medium">{variant.name}</span>
                {variant.description ? (
                  <span className="text-muted text-[11px]">{variant.description}</span>
                ) : null}
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <span className="text-muted text-[11px]">{c.states}:</span>
                {allStates.map((state) => {
                  const pressed = variant.states.includes(state);
                  return (
                    <button
                      key={state}
                      type="button"
                      aria-pressed={pressed}
                      disabled={pressed && variant.states.length === 1}
                      onClick={() => toggleState(variantIndex, state)}
                      className={cn(
                        "focus-visible:ring-ring rounded-full border px-2 py-0.5 text-[10px] leading-4 transition-colors focus-visible:ring-2 focus-visible:outline-none disabled:cursor-not-allowed",
                        pressed
                          ? "border-primary/50 bg-primary/15 text-foreground"
                          : "border-border text-muted hover:border-primary/40 hover:text-foreground",
                      )}
                    >
                      {stateLabels[state]}
                    </button>
                  );
                })}
              </div>
            </li>
          ))}
        </ul>
        <form className="mt-3 flex flex-col gap-2" onSubmit={handleAddVariant}>
          <label htmlFor={`add-variant-${component.id}`} className="text-muted text-[11px]">
            {c.variantName}
          </label>
          <div className="flex gap-2">
            <Input
              id={`add-variant-${component.id}`}
              value={variantName}
              onChange={(event) => {
                setVariantName(event.target.value);
                if (addError) {
                  setAddError(null);
                }
              }}
              placeholder={c.variantNamePlaceholder}
              aria-invalid={Boolean(addError)}
              className="h-9 sm:text-xs"
            />
            <Button type="submit" size="md" className="shrink-0">
              <Plus className="size-4" />
              {c.addVariant}
            </Button>
          </div>
          {addError ? (
            <p role="alert" className="text-danger text-[11px]">
              {addError}
            </p>
          ) : null}
        </form>
      </div>
    </div>
  );
}
