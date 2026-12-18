"use client";

import { useState } from "react";
import { ru } from "@/shared/config/ru";
import { cn } from "@/shared/lib/cn";
import { Badge } from "@/shared/ui/badge";
import { toast } from "@/shared/ui/toast";
import { useSpecStore } from "./useSpecStore";
import { componentStateLabels, variantsFor } from "./componentLabels";

const c = ru.studio.components;

export function ComponentsPanel() {
  const spec = useSpecStore((state) => state.spec);
  const applyPatch = useSpecStore((state) => state.applyPatch);
  const [selectedName, setSelectedName] = useState(
    () =>
      spec.components.find((item) => item.name === "Button")?.name ??
      spec.components[0]?.name ??
      "",
  );
  const component =
    spec.components.find((item) => item.name === selectedName) ?? spec.components[0];
  if (!component) {
    return null;
  }
  const componentIndex = spec.components.findIndex((item) => item.name === component.name);
  const allowed = variantsFor(component.name);

  const toggleVariant = (variant: string) => {
    const selected = component.variants.includes(variant);
    if (selected && component.variants.length === 1) {
      toast({ title: c.requiresOneVariant, variant: "error" });
      return;
    }
    const nextSet = new Set(component.variants);
    if (selected) {
      nextSet.delete(variant);
    } else {
      nextSet.add(variant);
    }
    const nextVariants = allowed.filter((item) => nextSet.has(item));
    const ok = applyPatch([
      {
        op: "replace",
        path: `/components/${componentIndex}/variants`,
        value: [...nextVariants],
      },
    ]);
    if (!ok) {
      toast({ title: c.addError, variant: "error" });
    }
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
            key={item.name}
            type="button"
            aria-pressed={item.name === component.name}
            onClick={() => setSelectedName(item.name)}
            className={cn(
              "focus-visible:ring-ring rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors focus-visible:ring-2 focus-visible:outline-none",
              item.name === component.name
                ? "border-primary/60 bg-primary/15 text-foreground"
                : "border-border text-muted hover:border-primary/40 hover:text-foreground",
            )}
          >
            {item.name}
          </button>
        ))}
      </div>
      <div className="border-border bg-surface space-y-4 rounded-2xl border p-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-sm font-semibold">{component.name}</h4>
            <Badge>{component.a11y.role}</Badge>
          </div>
          <p className="text-muted mt-1 text-xs leading-relaxed">{component.description}</p>
        </div>
        <div>
          <p className="text-muted text-[11px] font-medium tracking-wide uppercase">
            {c.allowedVariants}
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {allowed.map((variant) => {
              const pressed = component.variants.includes(variant);
              return (
                <button
                  key={variant}
                  type="button"
                  aria-pressed={pressed}
                  onClick={() => toggleVariant(variant)}
                  className={cn(
                    "focus-visible:ring-ring rounded-full border px-2.5 py-1 text-[11px] leading-4 transition-colors focus-visible:ring-2 focus-visible:outline-none",
                    pressed
                      ? "border-primary/50 bg-primary/15 text-foreground"
                      : "border-border text-muted hover:border-primary/40 hover:text-foreground",
                  )}
                >
                  {variant}
                </button>
              );
            })}
          </div>
        </div>
        <div>
          <p className="text-muted text-[11px] font-medium tracking-wide uppercase">
            {c.statesFixed}
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {component.states.map((state) => (
              <span
                key={state}
                className="border-primary/30 bg-primary/10 text-foreground rounded-full border px-2 py-0.5 text-[10px] leading-4"
              >
                {componentStateLabels[state]}
              </span>
            ))}
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <p className="text-muted text-[11px] font-medium tracking-wide uppercase">
              {c.a11yTitle}
            </p>
            <dl className="mt-1.5 space-y-1 text-xs">
              <div className="flex gap-2">
                <dt className="text-muted">{c.roleLabel}:</dt>
                <dd>{component.a11y.role}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="text-muted">{c.ariaLabel}:</dt>
                <dd>{component.a11y.aria.join(", ")}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="text-muted">{c.minContrastLabel}:</dt>
                <dd>{component.a11y.min_contrast}:1</dd>
              </div>
              <div>
                <dt className="text-muted">{c.keyboardLabel}:</dt>
                <dd className="mt-0.5">{component.a11y.keyboard}</dd>
              </div>
            </dl>
          </div>
          <div>
            <p className="text-muted text-[11px] font-medium tracking-wide uppercase">
              {c.responsiveTitle}
            </p>
            <dl className="mt-1.5 space-y-1 text-xs">
              <div>
                <dt className="text-muted">{c.responsiveMobile}</dt>
                <dd>{component.responsive.mobile}</dd>
              </div>
              <div>
                <dt className="text-muted">{c.responsiveTablet}</dt>
                <dd>{component.responsive.tablet}</dd>
              </div>
              <div>
                <dt className="text-muted">{c.responsiveDesktop}</dt>
                <dd>{component.responsive.desktop}</dd>
              </div>
              <div>
                <dt className="text-muted">{c.responsiveWide}</dt>
                <dd>{component.responsive.wide}</dd>
              </div>
            </dl>
          </div>
        </div>
        <div>
          <p className="text-muted text-[11px] font-medium tracking-wide uppercase">
            {c.tokensTitle}
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {component.tokens.map((token) => (
              <span
                key={token}
                className="border-border text-muted rounded-full border px-2 py-0.5 font-mono text-[10px]"
              >
                {token}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
