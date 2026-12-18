import { ru } from "@/shared/config/ru";
import type { ColorTokens, DesignSystemSpec } from "@/shared/spec/schema";

const colorFields: Array<{ key: keyof ColorTokens; label: string }> = [
  { key: "primary", label: ru.studio.editor.fieldPrimary },
  { key: "background", label: ru.studio.editor.fieldBackground },
  { key: "surface", label: ru.studio.editor.fieldSurface },
  { key: "text", label: ru.studio.editor.fieldText },
  { key: "accent", label: ru.studio.editor.fieldAccent },
  { key: "border", label: ru.studio.editor.fieldBorder },
];

export function UiKitTokens({ spec }: { spec: DesignSystemSpec }) {
  const e = ru.studio.editor;
  const u = ru.pages.uiKit;
  const tokens = spec.tokens;
  const radiusKeys = ["sm", "md", "lg", "xl"] as const;
  return (
    <section className="surface-card p-4 sm:p-5" aria-label={u.tokensTitle}>
      <h2 className="text-sm font-semibold">{u.tokensTitle}</h2>
      <div className="mt-3 grid gap-5 lg:grid-cols-2">
        <div>
          <h3 className="text-muted text-[11px] font-semibold tracking-wide uppercase">
            {e.sectionColors}
          </h3>
          <ul className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
            {colorFields.map((field) => (
              <li
                key={field.key}
                className="border-border bg-surface flex items-center gap-2 rounded-xl border p-2"
              >
                <span
                  aria-hidden="true"
                  className="border-border size-8 shrink-0 rounded-lg border"
                  style={{ backgroundColor: tokens.colors[field.key] }}
                />
                <span className="min-w-0">
                  <span className="block truncate text-xs">{field.label}</span>
                  <span className="text-muted block truncate font-mono text-[10px]">
                    {tokens.colors[field.key]}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="text-muted text-[11px] font-semibold tracking-wide uppercase">
            {e.sectionTypography}
          </h3>
          <div className="border-border bg-surface mt-2 rounded-xl border p-3">
            <p
              className="leading-tight"
              style={{
                fontFamily: tokens.typography.headingFamily,
                fontWeight: tokens.typography.headingWeight,
                fontSize: `${tokens.typography.baseSize * 1.6}px`,
              }}
            >
              {spec.meta.name}
            </p>
            <p
              className="text-muted mt-1 text-xs"
              style={{ fontFamily: tokens.typography.fontFamily }}
            >
              {tokens.typography.fontFamily}
            </p>
            <p className="text-muted mt-2 text-[11px]">
              {e.fieldBaseSize}: {tokens.typography.baseSize}px · {e.fieldScaleRatio}:{" "}
              {tokens.typography.scaleRatio} · {e.fieldHeadingWeight}:{" "}
              {tokens.typography.headingWeight}
            </p>
          </div>
        </div>
        <div>
          <h3 className="text-muted text-[11px] font-semibold tracking-wide uppercase">
            {e.sectionRadii}
          </h3>
          <div className="mt-2 flex flex-wrap gap-3">
            {radiusKeys.map((key) => (
              <div key={key} className="flex flex-col items-center gap-1">
                <span
                  className="border-border bg-surface-raised size-10 border"
                  style={{ borderRadius: `${tokens.radii[key]}px` }}
                />
                <span className="text-muted text-[10px]">
                  {key} · {tokens.radii[key]}px
                </span>
              </div>
            ))}
          </div>
        </div>
        <div>
          <h3 className="text-muted text-[11px] font-semibold tracking-wide uppercase">
            {e.sectionSpacing}
          </h3>
          <dl className="mt-2 grid grid-cols-2 gap-2 text-xs">
            <div className="border-border bg-surface rounded-xl border px-3 py-2">
              <dt className="text-muted text-[10px]">{e.fieldSpacingUnit}</dt>
              <dd className="mt-0.5">{tokens.spacing.unit}px</dd>
            </div>
            <div className="border-border bg-surface rounded-xl border px-3 py-2">
              <dt className="text-muted text-[10px]">{e.fieldSpacingSection}</dt>
              <dd className="mt-0.5">{tokens.spacing.section}px</dd>
            </div>
            <div className="border-border bg-surface rounded-xl border px-3 py-2">
              <dt className="text-muted text-[10px]">{e.fieldMotionBase}</dt>
              <dd className="mt-0.5">
                {tokens.motion.base} {e.ms}
              </dd>
            </div>
            <div className="border-border bg-surface rounded-xl border px-3 py-2">
              <dt className="text-muted text-[10px]">{e.fieldMotionEasing}</dt>
              <dd className="mt-0.5 truncate font-mono text-[10px]">{tokens.motion.easing}</dd>
            </div>
          </dl>
        </div>
      </div>
    </section>
  );
}
