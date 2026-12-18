import { ru } from "@/shared/config/ru";
import type { DesignSystemSpec } from "@/shared/spec/schema";
import { Badge } from "@/shared/ui/badge";
import { componentCategoryLabels } from "@/features/spec-editor/componentLabels";

export function UiKitComponents({ spec }: { spec: DesignSystemSpec }) {
  const u = ru.pages.uiKit;
  return (
    <section aria-label={u.componentsTitle}>
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-sm font-semibold">{u.componentsTitle}</h2>
        <Badge>{ru.studio.components.countLabel(spec.components.length)}</Badge>
      </div>
      <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {spec.components.map((component) => (
          <article key={component.id} className="surface-card flex flex-col gap-2 p-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">{component.name}</h3>
              <Badge>{componentCategoryLabels[component.category]}</Badge>
            </div>
            <p className="text-muted text-xs leading-relaxed">{component.description}</p>
            <div className="mt-auto flex flex-wrap gap-1.5 pt-1">
              {component.variants.map((variant) => (
                <span
                  key={variant.name}
                  className="border-border text-muted rounded-full border px-2 py-0.5 text-[10px]"
                >
                  {variant.name} · {variant.states.length}
                </span>
              ))}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
