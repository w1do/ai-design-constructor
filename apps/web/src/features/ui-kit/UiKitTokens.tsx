import { ru } from "@/shared/config/ru";
import type { DesignSystemSpec } from "@/shared/spec/schema";

export function UiKitTokens({ spec }: { spec: DesignSystemSpec }) {
  const e = ru.studio.editor;
  const u = ru.pages.uiKit;
  const tokens = spec.tokens;
  const colors = tokens.colors[spec.meta.default_theme];
  const colorFields: Array<{ key: keyof typeof colors; label: string }> = [
    { key: "primary", label: e.fieldPrimary },
    { key: "background", label: e.fieldBackground },
    { key: "surface", label: e.fieldSurface },
    { key: "text_primary", label: e.fieldTextPrimary },
    { key: "text_secondary", label: e.fieldTextSecondary },
    { key: "border", label: e.fieldBorder },
  ];
  const radiusKeys = ["sm", "md", "lg", "xl"] as const;
  const spacingKeys = ["xs", "sm", "md", "lg", "xl"] as const;
  return (
    <section className="surface-card p-4 sm:p-5" aria-label={u.tokensTitle}>
      <h2 className="text-sm font-semibold">{u.tokensTitle}</h2>
      <div className="mt-3 grid gap-5 lg:grid-cols-2">
        <div>
          <h3 className="text-muted text-[11px] font-semibold tracking-wide uppercase">
            {e.sectionColorsLight.replace(" · светлая тема", "")}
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
                  style={{ backgroundColor: colors[field.key] }}
                />
                <span className="min-w-0">
                  <span className="block truncate text-xs">{field.label}</span>
                  <span className="text-muted block truncate font-mono text-[10px]">
                    {colors[field.key]}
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
                fontFamily: tokens.typography.families.heading,
                fontWeight: tokens.typography.weights.bold,
                fontSize: tokens.typography.sizes["2xl"],
              }}
            >
              {spec.meta.name}
            </p>
            <p
              className="text-muted mt-1 text-xs"
              style={{ fontFamily: tokens.typography.families.body }}
            >
              {tokens.typography.families.body}
            </p>
            <p className="text-muted mt-2 text-[11px]">
              {e.sizeLabel("base")}: {tokens.typography.sizes.base} · {e.fieldLineHeight}:{" "}
              {tokens.typography.line_heights.normal} · {e.fieldWeightBold}:{" "}
              {tokens.typography.weights.bold}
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
                  style={{ borderRadius: tokens.radii[key] }}
                />
                <span className="text-muted text-[10px]">
                  {key} · {tokens.radii[key]}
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
            {spacingKeys.map((key) => (
              <div key={key} className="border-border bg-surface rounded-xl border px-3 py-2">
                <dt className="text-muted text-[10px]">{key.toUpperCase()}</dt>
                <dd className="mt-0.5">{tokens.spacing[key]}</dd>
              </div>
            ))}
            <div className="border-border bg-surface rounded-xl border px-3 py-2">
              <dt className="text-muted text-[10px]">{e.fieldMotionNormal}</dt>
              <dd className="mt-0.5">{tokens.motion.durations.normal}</dd>
            </div>
            <div className="border-border bg-surface rounded-xl border px-3 py-2">
              <dt className="text-muted text-[10px]">{e.fieldMotionEasingStandard}</dt>
              <dd className="mt-0.5 truncate font-mono text-[10px]">
                {tokens.motion.easings.standard}
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </section>
  );
}
